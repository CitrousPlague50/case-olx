from typing import List, Optional
from sqlalchemy.orm import Session

from backend.models import AuditEvent
from backend.normalization.sanitization import scrub_sensitive_financial_text


def append_audit_event(
    db: Session,
    protocolo_atendimento: str,
    solicitante: str,
    ator_responsavel: str,
    canal_entrada: str,
    evento_tipo: str,
    autorizacao_status: str,
    justificativa: str,
    resultado_final: str,
    id_pedido: Optional[str] = None,
    decisao_ia_original: Optional[str] = None,
    regras_acionadas: Optional[List[str]] = None,
    decisao_humana: Optional[str] = None,
    arquivo_referencia: Optional[str] = None,
    commit: bool = True,
) -> AuditEvent:
    ev = AuditEvent(
        protocolo_atendimento=protocolo_atendimento,
        id_pedido=id_pedido,
        solicitante=scrub_sensitive_financial_text(solicitante)[:255],
        ator_responsavel=scrub_sensitive_financial_text(ator_responsavel)[:255],
        canal_entrada=canal_entrada[:32],
        evento_tipo=evento_tipo[:64],
        decisao_ia_original=decisao_ia_original,
        regras_acionadas=" -> ".join(regras_acionadas) if regras_acionadas else None,
        autorizacao_status=autorizacao_status[:64],
        decisao_humana=decisao_humana,
        justificativa=scrub_sensitive_financial_text(justificativa),
        resultado_final=resultado_final[:64],
        arquivo_referencia=arquivo_referencia,
    )
    db.add(ev)
    if commit:
        db.commit()
        db.refresh(ev)
    return ev
