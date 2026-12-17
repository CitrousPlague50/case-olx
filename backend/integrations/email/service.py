import email
import hashlib
from email import policy
from email.utils import getaddresses
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.audit.service import append_audit_event
from backend.config import settings
from backend.ingestion.pedidos_parser import _clean_email_body
from backend.ingestion.reference_loader import RequesterRef
from backend.models import RegisteredRequester, TicketRequest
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
    "em 28/01/2026, no valor de R$ 4.550,56, via PIX. Esta solicitação faz parte de um teste controlado "
    "do OTTO AI, utilizando os dados fictícios do case. Obrigado, Gabriel Fregolente.\r\n"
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


def process_inbound_rfc822_email(
    raw_rfc822: str,
    db: Session,
    engine: DeterministicPolicyEngine,
) -> Dict[str, Any]:
    """
    Executa os 10 passos do fluxo seguro de e-mail (Seção 8.1):
    1. Recebe a mensagem RFC-5322.
    2. Valida cabeçalhos reais de destinatário (To / Delivered-To / X-Original-To) e remetente (From).
    3. Registra o recebimento / rejeição em auditoria.
    4. Interpreta o conteúdo sem confiar na assinatura textual para autorização.
    5. Cria solicitação idempotente no sistema.
    6. Executa o motor determinístico central.
    7. Registra a decisão.
    8. Prepara resposta rascunho em modo sandbox (sem disparo externo automático).
    9. Libera referência à ficha sanitizada somente após validação completa de permissão e aprovação (se aplicável).
    10. Registra o resultado final na auditoria append-only.
    """
    msg = email.message_from_string(raw_rfc822, policy=policy.default)

    from_addrs = _extract_header_emails(msg.get_all("From", []))
    recipient_headers = (
        msg.get_all("Delivered-To", [])
        + msg.get_all("X-Original-To", [])
        + msg.get_all("To", [])
    )
    to_addrs = _extract_header_emails(recipient_headers)
    subject = str(msg.get("Subject", "(Sem assunto)")).strip()
    message_id = str(msg.get("Message-ID", "")).strip()

    sender_email = from_addrs[0] if from_addrs else ""
    allowed_recipients = {r.lower() for r in settings.email_allowed_recipients}
    allowed_senders = {s.lower() for s in settings.email_allowed_test_senders}

    matched_recipients = [addr for addr in to_addrs if addr in allowed_recipients]

    # Observação técnica sobre alias +1 documentada no resultado
    used_plus_alias = any("+1@" in addr for addr in matched_recipients)

    # Passo 2a: Validação estrita de destinatário pelos cabeçalhos reais
    if not matched_recipients:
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
            "outbound_mode": "sandbox_draft",
        }

    # Passo 2b: Validação estrita de remetente permitido no ambiente de teste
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

    # Extração do corpo da mensagem
    body_part = msg.get_body(preferencelist=("plain", "html"))
    body_raw = body_part.get_content().strip() if body_part else ""

    # Idempotência por Message-ID ou hash canônico do e-mail (Teste #22)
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

    # Consulta solicitante demonstrativo autorizado no banco (sem confiar no texto da mensagem!)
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
        )

    cleaned_body = _clean_email_body(body_raw, demo_override.nome if demo_override else None)
    outcome = engine.evaluate(
        texto_pedido=cleaned_body,
        solicitante_nome=demo_override.nome if demo_override else sender_email,
        solicitante_email=sender_email,
        solicitante_area=demo_override.area if demo_override else None,
        reference_date_iso="2026-12-16",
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

    import json
    ticket = TicketRequest(
        id_pedido=id_pedido,
        protocolo_atendimento=att_proto,
        canal="email_live",
        data_solicitacao="2026-12-16 14:00:00",
        solicitante_nome=demo_override.nome if demo_override else sender_email,
        solicitante_email=sender_email,
        solicitante_area=demo_override.area if demo_override else "Desconhecida",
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
        responsavel_analise="Fila Financeiro" if outcome.acao == "escalar" else "OTTO AI (E-mail Sandbox)",
        risco_flag=outcome.risco_flag,
        risco_severidade=outcome.risco_severidade,
        processing_ms=1.0,
    )
    db.add(ticket)
    db.commit()

    doc_released = bool(
        outcome.acao == "enviar"
        and outcome.autorizacao_valida
        and op_status in ("concluido", "aprovado")
    )

    append_audit_event(
        db=db,
        protocolo_atendimento=att_proto,
        id_pedido=id_pedido,
        solicitante=f"{ticket.solicitante_nome} <{sender_email}>",
        ator_responsavel="OTTO AI Email Pipeline",
        canal_entrada="email_live",
        evento_tipo="EMAIL_PROCESSADO_SANDBOX",
        decisao_ia_original=outcome.acao,
        regras_acionadas=outcome.regras_acionadas,
        autorizacao_status="AUTORIZADO_DEMO_TECH" if outcome.autorizacao_valida else "NAO_LIBERADO",
        justificativa=outcome.justificativa,
        resultado_final=f"{op_status}|outbound=rascunho_sandbox",
        arquivo_referencia=outcome.arquivo if doc_released else None,
    )

    return {
        "accepted": True,
        "deduplicated": False,
        "id_pedido": id_pedido,
        "protocolo_atendimento": att_proto,
        "matched_recipient": matched_recipients[0],
        "plus_alias_detected": used_plus_alias,
        "plus_alias_note": (
            "Alias '+1' roteado na mesma caixa subjacente; validado via cabeçalhos Delivered-To/To com filtro estrito."
            if used_plus_alias
            else "Destinatário principal validado via cabeçalhos reais."
        ),
        "acao": outcome.acao,
        "protocolo_pagamento": outcome.protocolo,
        "arquivo": outcome.arquivo,
        "justificativa": outcome.justificativa,
        "resposta_rascunho": outcome.resposta_rascunho,
        "autorizacao_valida": outcome.autorizacao_valida,
        "documento_liberado": doc_released,
        "outbound_mode": "sandbox_draft" if settings.email_sandbox_outbound else "smtp_enabled",
    }
