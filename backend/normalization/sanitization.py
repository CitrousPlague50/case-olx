import re
from typing import Optional

BARCODE_REDACTED_LABEL = "[CÓDIGO DE BARRAS OMITIDO]"


def sanitize_destination_account(
    raw_account: Optional[str],
    raw_barcode: Optional[str] = None,
    payment_method: Optional[str] = None,
) -> str:
    """
    Regra 4 — Proteção estrita de informações financeiras:
    - Código de barras de boleto NUNCA é exposto (nem parcialmente).
    - Conta bancária NUNCA é exposta completa (apenas os 4 últimos dígitos da conta).
    """
    if raw_barcode and str(raw_barcode).strip():
        return BARCODE_REDACTED_LABEL

    if not raw_account:
        if payment_method and "BOL" in payment_method.upper():
            return BARCODE_REDACTED_LABEL
        return "Não informado"

    s = str(raw_account).strip()
    if not s or s.lower() in ("nan", "none", "null", "-"):
        return "Não informado"

    # Se for boleto (prefixo BOL: ou sequência longa de dígitos >= 30)
    digits_only = re.sub(r"\D", "", s)
    if s.upper().startswith("BOL") or len(digits_only) >= 30 or (
        payment_method and "BOL" in payment_method.upper() and "/" not in s
    ):
        return BARCODE_REDACTED_LABEL

    # Se vier já mascarado (ex: ****1234)
    if s.startswith("****") and len(digits_only) <= 4:
        return f"Final ****{digits_only}" if digits_only else "Não informado"

    # Extrai somente a parte da conta quando no formato banco/agencia/conta (ex: 341/0684/16510-5)
    account_part = s.split("/")[-1] if "/" in s else s
    acc_digits = re.sub(r"\D", "", account_part)
    if not acc_digits:
        acc_digits = digits_only

    if len(acc_digits) >= 4:
        last4 = acc_digits[-4:]
        return f"Conta final ****{last4}"
    elif acc_digits:
        return f"Conta final ****{acc_digits}"
    return "Não informado"


def scrub_sensitive_financial_text(text: str) -> str:
    """
    Filtro determinístico de defesa em profundidade aplicado a respostas, logs e exportações.
    Remove qualquer código de barras ou padrão de banco/agência/conta que eventualmente apareça.
    """
    if not text:
        return ""
    out = str(text)
    # Remove BOL:<digitos>
    out = re.sub(r"\bBOL\s*:\s*\d{10,60}\b", BARCODE_REDACTED_LABEL, out, flags=re.IGNORECASE)
    # Remove sequências numéricas de código de barras / linha digitável (35 a 55 dígitos contínuos ou separados)
    out = re.sub(r"\b\d{35,60}\b", BARCODE_REDACTED_LABEL, out)
    out = re.sub(
        r"\b\d{5}\.?\d{5}\s+\d{5}\.?\d{6}\s+\d{5}\.?\d{6}\s+\d\s+\d{14}\b",
        BARCODE_REDACTED_LABEL,
        out,
    )
    # Mascara padrões banco/agência/conta (ex: 341/0684/16510-5) deixando apenas 4 últimos dígitos
    def _mask_triplet(match: re.Match) -> str:
        acc_part = match.group(3)
        digits = re.sub(r"\D", "", acc_part)
        last4 = digits[-4:] if len(digits) >= 4 else digits
        return f"Conta final ****{last4}"

    out = re.sub(r"\b(\d{3})/(\d{3,5})/(\d{3,12}(?:-\d)?)\b", _mask_triplet, out)
    # Mascara tags XML ou texto de agencia/conta explícitos
    out = re.sub(
        r'banco="\d+"[^>]*conta="([^"]+)"',
        lambda m: f'conta="****{re.sub(r"\\D", "", m.group(1))[-4:]}"',
        out,
    )
    return out
