from typing import List, Optional

from backend.matching.payment_matcher import CandidatePayment
from backend.normalization.normalizers import format_brl, format_date_br
from backend.normalization.sanitization import scrub_sensitive_financial_text


def _enforce_max_5_lines(text: str) -> str:
    clean = scrub_sensitive_financial_text(text.strip())
    lines = [ln.strip() for ln in clean.splitlines() if ln.strip()]
    if len(lines) <= 5:
        return "\n".join(lines)
    return "\n".join(lines[:5])


def build_send_response(
    requester_name: str,
    payment: CandidatePayment,
    requires_human_approval: bool = False,
) -> str:
    first_name = requester_name.split()[0] if requester_name else "Colaborador(a)"
    forn = payment.fornecedor_canonico or payment.favorecido_original or "fornecedor"
    dt_br = format_date_br(payment.data_pagamento)
    val_br = format_brl(payment.valor)
    via_info = " (2ª via mais recente)" if payment.via == 2 else ""

    if requires_human_approval:
        msg = (
            f"Olá, {first_name}!\n"
            f"Identificamos o pagamento elegível para {forn}, realizado em {dt_br}, no valor de {val_br} (protocolo {payment.protocolo}).\n"
            f"Sua solicitação aguarda a validação operacional final do Financeiro antes da liberação do registro."
        )
        return _enforce_max_5_lines(msg)

    conta_txt = (
        f" Destino: {payment.conta_mascarada}."
        if payment.conta_mascarada and "OMITIDO" not in payment.conta_mascarada and payment.conta_mascarada != "Não informado"
        else ""
    )
    msg = (
        f"Olá, {first_name}! Segue a confirmação do comprovante solicitado{via_info}:\n"
        f"Fornecedor: {forn} | Data: {dt_br} | Valor: {val_br}.\n"
        f"Protocolo: {payment.protocolo} ({payment.forma_pagamento or 'Pagamento'}).{conta_txt}\n"
        f"Qualquer dúvida adicional, o time Financeiro permanece à disposição."
    )
    return _enforce_max_5_lines(msg)


def build_ask_info_response(
    requester_name: str,
    missing_fields: List[str],
    supplier_name: Optional[str] = None,
    candidate_count: int = 0,
) -> str:
    first_name = requester_name.split()[0] if requester_name else "Colaborador(a)"
    missing_str = " ou ".join(missing_fields) if missing_fields else "a data ou o valor do pagamento"

    if supplier_name and candidate_count > 1:
        msg = (
            f"Olá, {first_name}!\n"
            f"Encontramos mais de um pagamento registrado para {supplier_name} no período informado.\n"
            f"Para localizarmos o comprovante exato com segurança, poderia informar {missing_str}?"
        )
    elif supplier_name:
        msg = (
            f"Olá, {first_name}!\n"
            f"O fornecedor {supplier_name} possui múltiplos pagamentos registrados.\n"
            f"Por favor, informe {missing_str} para identificarmos o comprovante correto."
        )
    else:
        msg = (
            f"Olá, {first_name}!\n"
            f"Ainda não temos dados suficientes para identificar o pagamento solicitado.\n"
            f"Poderia informar {missing_str} para prosseguirmos com a busca?"
        )
    return _enforce_max_5_lines(msg)


def build_escalate_response(requester_name: str, reason_type: str = "geral") -> str:
    first_name = requester_name.split()[0] if requester_name else "Colaborador(a)"
    if reason_type in ("cc_rh_02", "area_sem_permissao", "solicitante_desconhecido"):
        msg = (
            f"Olá, {first_name}!\n"
            f"Por política de governança e controle de acesso por centro de custo, esta solicitação requer análise direta do time Financeiro.\n"
            f"Encaminhamos o seu pedido para o time Financeiro, que fará a análise e retornará para você por e-mail."
        )
    else:
        msg = (
            f"Olá, {first_name}!\n"
            f"Não foi possível localizar um comprovante único correspondente de forma automática na base.\n"
            f"Encaminhamos sua solicitação ao time Financeiro, que fará a verificação e retornará para você por e-mail."
        )
    return _enforce_max_5_lines(msg)
