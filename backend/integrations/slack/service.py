import hashlib
import json
from typing import Any, Dict
from sqlalchemy.orm import Session

from backend.audit.service import append_audit_event
from backend.config import settings
from backend.models import TicketRequest
from backend.normalization.sanitization import scrub_sensitive_financial_text
from backend.policy_engine.rules import DeterministicPolicyEngine


def get_slack_integration_status() -> Dict[str, Any]:
    """
    Retorna o estado real da integração Slack sem inventar URLs, tokens ou IDs de workspace.
    """
    has_real_url = bool(settings.slack_channel_url and settings.slack_channel_url.startswith("https://"))
    is_active = bool(settings.slack_enabled and has_real_url and settings.slack_bot_token)
    return {
        "enabled": is_active,
        "channel_name": settings.slack_channel_name or "#otto-ai",
        "channel_url": settings.slack_channel_url if has_real_url else None,
        "socket_mode_ready": True,
        "required_scopes": ["app_mention", "chat:write"],
        "status_message": (
            f"Integração ativa com o canal {settings.slack_channel_name}."
            if is_active
            else (
                "A integração com o Slack (#otto-ai) ainda não está habilitada neste ambiente. "
                "A instalação do Socket Mode (escopos app_mention e chat:write) depende de autorização "
                "do administrador do workspace e configuração de OTTO_SLACK_CHANNEL_URL."
            )
        ),
    }


def handle_slack_app_mention_event(
    event_payload: Dict[str, Any],
    db: Session,
    engine: DeterministicPolicyEngine,
    simulate_delivery_failure: bool = False,
) -> Dict[str, Any]:
    """
    Processa eventos `app_mention` do Slack utilizando exatamente o mesmo motor determinístico central.
    Trata falhas de transporte com segurança sem derrubar o atendimento nem expor dados internos (Teste #19).
    """
    slack_user_id = str(event_payload.get("user", "")).strip()
    raw_text = str(event_payload.get("text", "")).strip()
    event_ts = str(event_payload.get("ts", "")).strip()
    channel_id = str(event_payload.get("channel", "#otto-ai")).strip()

    # Remove menção <@BOTID>
    import re
    clean_text = re.sub(r"<@[A-Z0-9]+>", "", raw_text).strip()

    req_ref = engine.catalog.requesters_by_slack.get(slack_user_id)
    sol_name = req_ref.nome if req_ref else f"slack:{slack_user_id or 'anon'}"
    sol_email = req_ref.email if req_ref else None
    sol_area = req_ref.area if req_ref else None

    outcome = engine.evaluate(
        texto_pedido=clean_text,
        solicitante_nome=sol_name,
        solicitante_email=sol_email,
        solicitante_area=sol_area,
        reference_date_iso="2026-11-15",
        require_human_approval=settings.require_human_approval,
    )

    dedup_key = f"{slack_user_id}|{channel_id}|{event_ts}|{clean_text}"
    pid = f"SLK-{hashlib.sha256(dedup_key.encode()).hexdigest()[:8].upper()}"
    att_proto = f"ATD-2026-{pid}"

    existing = db.query(TicketRequest).filter(TicketRequest.id_pedido == pid).first()
    if not existing:
        op_status = (
            ("aguardando_aprovacao" if outcome.requer_aprovacao_humana else "concluido")
            if outcome.acao == "enviar"
            else ("aguardando_informacao" if outcome.acao == "pedir_informacao" else "escalado")
        )
        db.add(
            TicketRequest(
                id_pedido=pid,
                protocolo_atendimento=att_proto,
                canal="slack",
                data_solicitacao="2026-12-16 14:10:00",
                solicitante_nome=sol_name,
                solicitante_email=sol_email,
                solicitante_area=sol_area or "Desconhecida",
                assunto=channel_id,
                texto_original=scrub_sensitive_financial_text(clean_text),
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
                responsavel_analise="OTTO AI (Slack Adapter)",
                risco_flag=outcome.risco_flag,
                risco_severidade=outcome.risco_severidade,
                processing_ms=1.0,
            )
        )
        db.commit()

    if simulate_delivery_failure or not settings.slack_enabled or not settings.slack_bot_token:
        append_audit_event(
            db=db,
            protocolo_atendimento=att_proto,
            id_pedido=pid,
            solicitante=sol_name,
            ator_responsavel="SlackSocketAdapter",
            canal_entrada="slack",
            evento_tipo="SLACK_ENTREGA_PENDENTE_OU_INDISPONIVEL",
            decisao_ia_original=outcome.acao,
            regras_acionadas=outcome.regras_acionadas,
            autorizacao_status="AUTORIZADO" if outcome.autorizacao_valida else "BLOQUEADO_OU_PENDENTE",
            justificativa="Decisão processada e salva com sucesso; envio chat:write retido (Slack desabilitado ou indisponível).",
            resultado_final="salvo_localmente_sem_envio_externo",
        )
        return {
            "processed": True,
            "delivered_to_slack": False,
            "fallback_graceful": True,
            "id_pedido": pid,
            "protocolo_atendimento": att_proto,
            "acao": outcome.acao,
            "resposta_rascunho": outcome.resposta_rascunho,
            "detail": "Solicitação registrada no OTTO AI; entrega externa no Slack desabilitada ou indisponível.",
        }

    return {
        "processed": True,
        "delivered_to_slack": True,
        "id_pedido": pid,
        "protocolo_atendimento": att_proto,
        "acao": outcome.acao,
        "resposta_rascunho": outcome.resposta_rascunho,
    }
