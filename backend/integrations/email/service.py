import email
import hashlib
import imaplib
import json
import smtplib
import threading
import time
from datetime import datetime, timedelta, timezone
from email import policy
from email.message import EmailMessage
from email.utils import getaddresses, parsedate_to_datetime
from typing import Any, Callable, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.analytics.exporter import generate_sanitized_demo_record_pdf
from backend.audit.service import append_audit_event
from backend.config import settings
from backend.database import SessionLocal
from backend.ingestion.pedidos_parser import _clean_email_body
from backend.ingestion.reference_loader import RequesterRef
from backend.models import CostCenter, PaymentRecord, RegisteredRequester, TicketRequest
from backend.normalization.normalizers import strip_accents
from backend.normalization.sanitization import scrub_sensitive_financial_text
from backend.policy_engine.rules import DeterministicPolicyEngine

SAMPLE_EMAIL_8_2_IDENTIFIED = (
    "From: Gabriel Fregolente <gabrielfregolente2013@gmail.com>\r\n"
    "To: gabriel.fregolente+1@kolab.com.br\r\n"
    "Delivered-To: gabriel.fregolente+1@kolab.com.br\r\n"
    "Subject: Solicitação de comprovante — Estrela Telecom\r\n"
    "Message-ID: <otto-test-8-2@demo.local>\r\n"
    "Date: Wed, 16 Dec 2026 14:00:00 -0300\r\n"
    "Content-Type: text/plain; charset=utf-8\r\n"
    "\r\n"
    "Olá, OTTO! Gostaria de solicitar o comprovante do pagamento realizado para Estrela Telecom Ltda, "
    "em 28/01/2026, no valor de R$ 4.550,56, via PIX. Obrigado, Gabriel Fregolente.\r\n"
)

SAMPLE_EMAIL_8_3_INSUFFICIENT = (
    "From: Gabriel Fregolente <gabrielfregolente2013@gmail.com>\r\n"
    "To: gabriel.fregolente@kolab.com.br\r\n"
    "Delivered-To: gabriel.fregolente@kolab.com.br\r\n"
    "Subject: Outro teste OTTO — comprovante\r\n"
    "Message-ID: <otto-test-8-3@demo.local>\r\n"
    "Date: Wed, 16 Dec 2026 14:05:00 -0300\r\n"
    "Content-Type: text/plain; charset=utf-8\r\n"
    "\r\n"
    "Olá, OTTO! Poderia me enviar o comprovante do pagamento realizado para a Estrela Telecom Ltda? "
    "Obrigado, Gabriel Fregolente.\r\n"
)


def _extract_header_emails(values: List[str]) -> List[str]:
    parsed = getaddresses(values)
    return [addr.strip().lower() for _, addr in parsed if addr and "@" in addr]


def _extract_sender_name_and_email(values: List[str]) -> tuple[str, str]:
    parsed = getaddresses(values)
    for disp_name, addr in parsed:
        if addr and "@" in addr:
            return (disp_name.strip() or "Gabriel Fregolente", addr.strip().lower())
    return ("Colaborador", "")


def send_otto_smtp_email(
    *,
    to_email: str,
    subject: str,
    body_text: str,
    attachment_name: Optional[str] = None,
    attachment_bytes: Optional[bytes] = None,
    attachment_mime: str = "application/pdf",
    in_reply_to: Optional[str] = None,
) -> Dict[str, Any]:
    """Envia resposta real via SMTP SSL (Google Workspace / Gmail) com proteção anti-loop e suporte a PDF."""
    if not settings.email_enabled or settings.email_sandbox_outbound or not settings.email_app_password:
        return {"sent": False, "mode": "sandbox_draft"}

    out_msg = EmailMessage()
    sender_from = settings.email_target_plus_alias or settings.email_account_user
    out_msg["From"] = f"OTTO AI Financeiro <{sender_from}>"
    out_msg["To"] = to_email
    out_msg["Subject"] = subject
    out_msg["X-OTTO-AI-AutoReply"] = "true"
    out_msg["Auto-Submitted"] = "auto-replied"
    if in_reply_to:
        out_msg["In-Reply-To"] = in_reply_to
        out_msg["References"] = in_reply_to

    safe_body = scrub_sensitive_financial_text(body_text)
    out_msg.set_content(safe_body)

    if attachment_bytes and attachment_name:
        maintype, subtype = (
            attachment_mime.split("/", 1) if "/" in attachment_mime else ("application", "octet-stream")
        )
        out_msg.add_attachment(
            attachment_bytes,
            maintype=maintype,
            subtype=subtype,
            filename=attachment_name,
        )

    with smtplib.SMTP_SSL(settings.email_smtp_host, settings.email_smtp_port, timeout=20) as smtp:
        smtp.login(settings.email_account_user, settings.email_app_password)
        smtp.send_message(out_msg)

    return {"sent": True, "mode": "smtp_sent", "to": to_email, "attachment": attachment_name}


def process_inbound_rfc822_email(
    raw_rfc822: str,
    db: Session,
    engine: DeterministicPolicyEngine,
    live_imap_mode: bool = False,
) -> Dict[str, Any]:
    """
    Processa mensagem RFC-5322 com validação estrita de destinatário (+1 alias),
    idempotência por Message-ID e envio opcional de resposta SMTP com comprovante PDF sanitizado.
    """
    msg = email.message_from_string(raw_rfc822, policy=policy.default)

    # Ignora respostas automáticas do próprio OTTO AI para evitar loops
    if str(msg.get("X-OTTO-AI-AutoReply", "")).lower() == "true":
        return {"accepted": False, "reason": "auto_reply_ignorado"}

    sender_name_hdr, sender_email = _extract_sender_name_and_email(msg.get_all("From", []))
    recipient_headers = (
        msg.get_all("Delivered-To", [])
        + msg.get_all("X-Original-To", [])
        + msg.get_all("To", [])
        + msg.get_all("Cc", [])
    )
    to_addrs = _extract_header_emails(recipient_headers)
    subject = str(msg.get("Subject", "(Sem assunto)")).strip()
    message_id = str(msg.get("Message-ID", "")).strip()

    if live_imap_mode:
        # No modo IMAP real, monitora EXCLUSIVAMENTE gabriel.fregolente+1@kolab.com.br
        target_alias = settings.email_target_plus_alias.lower()
        matched_recipients = [addr for addr in to_addrs if addr == target_alias]
    else:
        allowed_recipients = {r.lower() for r in settings.email_allowed_recipients}
        matched_recipients = [addr for addr in to_addrs if addr in allowed_recipients]

    used_plus_alias = any("+1@" in addr for addr in matched_recipients)

    if not matched_recipients:
        if not live_imap_mode:
            proto_rej = f"ATD-EML-REJ-{hashlib.sha256((raw_rfc822[:200]).encode()).hexdigest()[:8].upper()}"
            append_audit_event(
                db=db,
                protocolo_atendimento=proto_rej,
                solicitante=sender_email or "remetente_desconhecido",
                ator_responsavel="EmailGatewayGuard",
                canal_entrada="email_live",
                evento_tipo="EMAIL_DESTINATARIO_BLOQUEADO",
                autorizacao_status="BLOQUEADO_DESTINATARIO_NAO_PERMITIDO",
                justificativa=f"Destinatários nos cabeçalhos ({to_addrs}) fora da lista permitida.",
                resultado_final="rejeitado_gateway",
            )
        return {
            "accepted": False,
            "reason": "destinatario_nao_permitido",
            "detail": "O e-mail não foi endereçado às caixas monitoradas permitidas.",
            "outbound_mode": "sandbox_draft" if settings.email_sandbox_outbound else "smtp_enabled",
        }

    # No modo sandbox de testes unitários, aplica allowlist estrita de remetente;
    # no modo IMAP ao vivo endereçado ao alias +1, aceita o e-mail de teste enviado pelo usuário.
    if not live_imap_mode:
        allowed_senders = {s.lower() for s in settings.email_allowed_test_senders}
        if sender_email not in allowed_senders:
            proto_rej = f"ATD-EML-REJ-{hashlib.sha256((sender_email + subject).encode()).hexdigest()[:8].upper()}"
            append_audit_event(
                db=db,
                protocolo_atendimento=proto_rej,
                solicitante=sender_email or "remetente_desconhecido",
                ator_responsavel="EmailGatewayGuard",
                canal_entrada="email_live",
                evento_tipo="EMAIL_REMETENTE_BLOQUEADO",
                autorizacao_status="BLOQUEADO_REMETENTE_NAO_PERMITIDO",
                justificativa=f"Remetente {sender_email} fora da lista de teste autorizada.",
                resultado_final="rejeitado_gateway",
            )
            return {
                "accepted": False,
                "reason": "remetente_nao_permitido",
                "detail": f"Remetente '{sender_email}' não autorizado na caixa de testes controlada.",
                "outbound_mode": "sandbox_draft",
            }

    body_part = msg.get_body(preferencelist=("plain", "html"))
    body_raw = body_part.get_content().strip() if body_part else ""
    if "<html" in body_raw.lower() or "<div" in body_raw.lower() or "<p" in body_raw.lower():
        import re
        body_raw = re.sub(r"<[^>]+>", " ", body_raw)
        body_raw = re.sub(r"\s+", " ", body_raw).strip()

    dedup_seed = message_id if message_id else f"{sender_email}|{matched_recipients[0]}|{subject}|{body_raw}"
    short_hash = hashlib.sha256(dedup_seed.encode("utf-8")).hexdigest()[:8].upper()
    id_pedido = f"EML-{short_hash}"

    existing_ticket = db.query(TicketRequest).filter(TicketRequest.id_pedido == id_pedido).first()
    if existing_ticket:
        return {
            "accepted": True,
            "deduplicated": True,
            "id_pedido": existing_ticket.id_pedido,
            "protocolo_atendimento": existing_ticket.protocolo_atendimento,
            "acao": existing_ticket.decisao_ia,
            "protocolo_pagamento": existing_ticket.protocolo_pagamento,
            "arquivo": existing_ticket.arquivo_comprovante,
            "justificativa": existing_ticket.justificativa,
            "resposta_rascunho": existing_ticket.resposta_rascunho,
            "autorizacao_valida": existing_ticket.autorizacao_valida,
            "documento_liberado": bool(
                existing_ticket.decisao_ia == "enviar"
                and existing_ticket.autorizacao_valida
                and existing_ticket.status_operacional in ("concluido", "aprovado")
            ),
            "outbound_mode": "sandbox_draft" if settings.email_sandbox_outbound else "smtp_enabled",
            "plus_alias_detected": used_plus_alias,
        }

    # Resolve solicitante: se estiver entre os solicitantes cadastrados usa a área dele;
    # caso contrário (em testes ao vivo por e-mail), vincula à área Tech (com as 6 regras ativas!)
    demo_req_row = db.query(RegisteredRequester).filter(RegisteredRequester.email == sender_email).first()
    demo_override: Optional[RequesterRef] = None
    if demo_req_row:
        demo_override = RequesterRef(
            nome=demo_req_row.nome,
            nome_normalizado=demo_req_row.nome_normalizado,
            email=demo_req_row.email,
            area=demo_req_row.area,
            id_slack=demo_req_row.id_slack,
            is_demo_only=demo_req_row.is_demo_only,
            full_access=False,
        )
    elif live_imap_mode and sender_email:
        clean_disp = sender_name_hdr if "@" not in sender_name_hdr else "Gabriel Fregolente"
        demo_override = RequesterRef(
            nome=clean_disp,
            nome_normalizado=strip_accents(clean_disp).upper(),
            email=sender_email,
            area="Tech",
            id_slack=None,
            is_demo_only=True,
            full_access=False,
        )

    cleaned_body = _clean_email_body(body_raw, demo_override.nome if demo_override else None)
    outcome = engine.evaluate(
        texto_pedido=cleaned_body,
        solicitante_nome=demo_override.nome if demo_override else sender_email,
        solicitante_email=sender_email,
        solicitante_area=demo_override.area if demo_override else None,
        reference_date_iso="2026-11-15",
        require_human_approval=settings.require_human_approval,
        demo_requester_override=demo_override,
    )

    att_proto = f"ATD-2026-{id_pedido}"
    if outcome.acao == "enviar":
        op_status = "aguardando_aprovacao" if outcome.requer_aprovacao_humana else "concluido"
    elif outcome.acao == "pedir_informacao":
        op_status = "aguardando_informacao"
    else:
        op_status = "escalado"

    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    ticket = TicketRequest(
        id_pedido=id_pedido,
        protocolo_atendimento=att_proto,
        canal="email_live",
        data_solicitacao=now_str,
        solicitante_nome=demo_override.nome if demo_override else sender_email,
        solicitante_email=sender_email,
        solicitante_area=demo_override.area if demo_override else "Tech",
        assunto=subject,
        texto_original=scrub_sensitive_financial_text(body_raw),
        is_gabarito=False,
        is_demo_live=True,
        fornecedor_identificado=outcome.fornecedor_identificado,
        data_extraida=str(outcome.dados_extraidos.get("data_exata") or outcome.dados_extraidos.get("ano_mes") or "") or None,
        valor_extraido=outcome.dados_extraidos.get("valor_exato") or outcome.dados_extraidos.get("valor_aproximado"),
        centro_custo_identificado=outcome.centro_custo_avaliado,
        dados_extraidos_json=json.dumps(outcome.dados_extraidos, ensure_ascii=False),
        candidatos_json=json.dumps(outcome.candidatos_internos, ensure_ascii=False),
        decisao_ia=outcome.acao,
        protocolo_pagamento=outcome.protocolo or None,
        arquivo_comprovante=outcome.arquivo or None,
        regras_acionadas_json=json.dumps(outcome.regras_acionadas, ensure_ascii=False),
        autorizacao_valida=outcome.autorizacao_valida,
        justificativa=outcome.justificativa,
        resposta_rascunho=outcome.resposta_rascunho,
        requer_aprovacao_humana=outcome.requer_aprovacao_humana,
        status_operacional=op_status,
        responsavel_analise="Fila Financeiro" if outcome.acao == "escalar" else "OTTO AI",
        risco_flag=outcome.risco_flag,
        risco_severidade=outcome.risco_severidade,
        processing_ms=1.5,
    )
    db.add(ticket)
    db.commit()

    doc_released = bool(
        outcome.acao == "enviar"
        and outcome.autorizacao_valida
        and op_status in ("concluido", "aprovado")
    )

    # Disparo real por SMTP quando habilitado
    smtp_result: Dict[str, Any] = {"sent": False, "mode": "sandbox_draft"}
    if live_imap_mode and settings.email_enabled and not settings.email_sandbox_outbound and settings.email_app_password:
        pdf_bytes: Optional[bytes] = None
        pdf_name: Optional[str] = None
        if doc_released and outcome.protocolo and "|" not in outcome.protocolo:
            rec = (
                db.query(PaymentRecord)
                .filter(PaymentRecord.protocolo == outcome.protocolo, PaymentRecord.is_canonical_version == True)  # noqa: E712
                .first()
            )
            if rec:
                cc_row = db.query(CostCenter).filter(CostCenter.codigo == rec.centro_custo_efetivo).first()
                owner_area = cc_row.area_dona if cc_row else "Tech"
                pdf_bytes = generate_sanitized_demo_record_pdf(rec, owner_area)
                pdf_name = f"comprovante_{rec.protocolo}.pdf"

        reply_subj = subject if subject.lower().startswith("re:") else f"Re: {subject}"
        reply_subj = f"{reply_subj} [{att_proto}]"
        try:
            smtp_result = send_otto_smtp_email(
                to_email=sender_email,
                subject=reply_subj,
                body_text=outcome.resposta_rascunho,
                attachment_name=pdf_name,
                attachment_bytes=pdf_bytes,
                in_reply_to=message_id or None,
            )
        except Exception as exc:
            smtp_result = {"sent": False, "error": str(exc)[:160]}

    append_audit_event(
        db=db,
        protocolo_atendimento=att_proto,
        id_pedido=id_pedido,
        solicitante=f"{ticket.solicitante_nome} <{sender_email}>",
        ator_responsavel="OTTO AI Email",
        canal_entrada="email_live",
        evento_tipo="EMAIL_RECEBIDO",
        decisao_ia_original=outcome.acao,
        regras_acionadas=outcome.regras_acionadas,
        autorizacao_status="AUTORIZADO" if outcome.autorizacao_valida else "BLOQUEADO_OU_PENDENTE",
        justificativa=outcome.justificativa,
        resultado_final=op_status,
        arquivo_referencia=outcome.arquivo if doc_released else None,
    )

    return {
        "accepted": True,
        "deduplicated": False,
        "id_pedido": id_pedido,
        "protocolo_atendimento": att_proto,
        "matched_recipient": matched_recipients[0],
        "plus_alias_detected": used_plus_alias,
        "acao": outcome.acao,
        "protocolo_pagamento": outcome.protocolo,
        "arquivo": outcome.arquivo,
        "justificativa": outcome.justificativa,
        "resposta_rascunho": outcome.resposta_rascunho,
        "autorizacao_valida": outcome.autorizacao_valida,
        "documento_liberado": doc_released,
        "smtp_delivery": smtp_result,
        "outbound_mode": "sandbox_draft" if settings.email_sandbox_outbound else "smtp_enabled",
    }


class EmailImapPoller:
    """
    Monitora em background (somente leitura) novas mensagens enviadas para gabriel.fregolente+1@kolab.com.br
    e responde automaticamente via SMTP sem alterar nenhum e-mail pessoal da caixa principal.
    """

    def __init__(self, get_engine_fn: Callable[[], Optional[DeterministicPolicyEngine]]) -> None:
        self._get_engine = get_engine_fn
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._baseline_uid: Optional[int] = None
        self.last_check_at: Optional[str] = None
        self.last_error: Optional[str] = None
        self.processed_count: int = 0

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        if not settings.email_enabled or not settings.email_app_password:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="otto-imap-poller", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def check_once(self) -> List[Dict[str, Any]]:
        if not settings.email_enabled or not settings.email_app_password:
            return []
        engine = self._get_engine()
        if engine is None:
            return []

        results: List[Dict[str, Any]] = []
        with imaplib.IMAP4_SSL(settings.email_imap_host, settings.email_imap_port) as mail:
            mail.login(settings.email_account_user, settings.email_app_password)
            # readonly=True garante que o OTTO AI nunca marque como lido ou altere e-mails normais de trabalho
            mail.select(settings.email_imap_folder or "INBOX", readonly=True)

            typ_alias, data_alias = mail.uid("search", None, "TO", settings.email_target_plus_alias)
            matching_uids = sorted(
                int(x)
                for x in (data_alias[0].split() if (typ_alias == "OK" and data_alias and data_alias[0]) else [])
            )

            if self._baseline_uid is None:
                # Na primeira conexão, ignora e-mails antigos (>5 min) e processa apenas novos envios
                self._baseline_uid = max(matching_uids) if matching_uids else 0
                candidate_uids = matching_uids[-5:]
                recent_cutoff = datetime.now(timezone.utc) - timedelta(minutes=5)
            else:
                candidate_uids = [u for u in matching_uids if u > self._baseline_uid]
                recent_cutoff = None

            for uid in sorted(candidate_uids):
                if self._baseline_uid is not None and uid > self._baseline_uid:
                    self._baseline_uid = uid

                typ_f, msg_data = mail.uid("fetch", str(uid), "(RFC822)")
                if typ_f != "OK" or not msg_data or not msg_data[0]:
                    continue
                raw_bytes = msg_data[0][1]
                if not isinstance(raw_bytes, (bytes, bytearray)):
                    continue
                raw_str = raw_bytes.decode("utf-8", errors="replace")

                if recent_cutoff is not None:
                    try:
                        parsed_hdr = email.message_from_string(raw_str[:4096], policy=policy.default)
                        dt_hdr = parsedate_to_datetime(str(parsed_hdr.get("Date", "")))
                        if dt_hdr.tzinfo is None:
                            dt_hdr = dt_hdr.replace(tzinfo=timezone.utc)
                        if dt_hdr < recent_cutoff:
                            continue
                    except Exception:
                        continue

                with SessionLocal() as db:
                    res = process_inbound_rfc822_email(
                        raw_rfc822=raw_str,
                        db=db,
                        engine=engine,
                        live_imap_mode=True,
                    )
                    if res.get("accepted") and not res.get("deduplicated"):
                        self.processed_count += 1
                        results.append(res)

        self.last_check_at = time.strftime("%Y-%m-%d %H:%M:%S")
        self.last_error = None
        return results

    def _run_loop(self) -> None:
        interval = max(5, int(settings.email_poll_interval_seconds or 10))
        while not self._stop_event.is_set():
            try:
                self.check_once()
            except Exception as exc:
                self.last_error = str(exc)[:200]
            self._stop_event.wait(interval)
