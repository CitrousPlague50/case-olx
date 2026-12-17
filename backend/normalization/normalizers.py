import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Optional, Tuple

PT_MONTHS = {
    "jan": 1, "janeiro": 1,
    "fev": 2, "feb": 2, "fevereiro": 2,
    "mar": 3, "marco": 3, "março": 3,
    "abr": 4, "apr": 4, "abril": 4,
    "mai": 5, "may": 5, "maio": 5,
    "jun": 6, "junho": 6,
    "jul": 7, "julho": 7,
    "ago": 8, "aug": 8, "agosto": 8,
    "set": 9, "sep": 9, "setembro": 9,
    "out": 10, "oct": 10, "outubro": 10,
    "nov": 11, "novembro": 11,
    "dez": 12, "dec": 12, "dezembro": 12,
}


def strip_accents(text: str) -> str:
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def normalize_supplier_key(name: Optional[str]) -> str:
    """Normaliza razão social para comparação sem apagar a grafia original."""
    if not name:
        return ""
    s = strip_accents(str(name)).upper()
    s = s.replace("&AMP;", "&")
    # Padroniza sufixos societários comuns
    s = re.sub(r"\bS\s*/?\s*A\.?\b", "SA", s)
    s = re.sub(r"\bLTDA\.?\b", "LTDA", s)
    s = re.sub(r"\bE\.?P\.?P\.?\b", "EPP", s)
    s = re.sub(r"\bM\.?E\.?\b", "ME", s)
    s = re.sub(r"[^A-Z0-9& ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def normalize_cnpj(raw: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """Retorna (cnpj_formatado, erro_se_houver)."""
    if raw is None:
        return None, "cnpj_ausente"
    s = str(raw).strip()
    if not s or s.lower() in ("nan", "none", "null"):
        return None, "cnpj_ausente"
    digits = re.sub(r"\D", "", s)
    if len(digits) == 14:
        formatted = f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:14]}"
        return formatted, None
    return None, f"cnpj_invalido:{len(digits)}_digitos"


def normalize_protocol(raw: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """Normaliza protocolos PAG-2026-NNNNNN ou PAG2026NNNNNN."""
    if raw is None:
        return None, "protocolo_ausente"
    s = str(raw).strip().upper()
    if not s or s in ("NAN", "NONE", "NULL", "-"):
        return None, "protocolo_ausente"
    m = re.match(r"^PAG-(\d{4})-(\d{6})$", s)
    if m:
        return f"PAG-{m.group(1)}-{m.group(2)}", None
    m2 = re.match(r"^PAG(\d{4})(\d{6})$", s)
    if m2:
        return f"PAG-{m2.group(1)}-{m2.group(2)}", None
    m3 = re.search(r"PAG-?(\d{4})-?(\d{5,7})", s)
    if m3:
        return f"PAG-{m3.group(1)}-{m3.group(2).zfill(6)}", "protocolo_formato_ajustado"
    return None, f"protocolo_invalido:{s[:20]}"


def normalize_cost_center(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    s = str(raw).strip().upper()
    if not s or s in ("NAN", "NONE", "NULL", "-"):
        return None
    m = re.match(r"^CC-[A-Z]{2,4}-\d{2}$", s)
    if m:
        return s
    return s if s.startswith("CC-") and len(s) >= 7 else None


def normalize_via(raw: Optional[object], has_segunda_via_tag: bool = False) -> int:
    if has_segunda_via_tag:
        return 2
    if raw is None:
        return 1
    s = str(raw).strip().lower()
    if "2" in s or "segunda" in s:
        return 2
    return 1


def normalize_payment_method(raw: Optional[str]) -> str:
    if not raw:
        return "OUTRO"
    s = strip_accents(str(raw)).upper().strip()
    if "PIX" in s:
        return "PIX"
    if "TED" in s:
        return "TED"
    if "BOL" in s:
        return "BOLETO"
    if "DOC" in s:
        return "DOC"
    return s[:20] if s else "OUTRO"


def normalize_date(raw: Optional[object], fixed_yyyymmdd: bool = False) -> Tuple[Optional[str], Optional[str]]:
    """
    Normaliza datas variadas para ISO 'YYYY-MM-DD'.
    Retorna (iso_date, anomalia_detectada).
    Datas impossíveis retornam (None, 'data_invalida').
    Datas válidas mas fora do ano-base 2026 retornam (iso_date, 'data_fora_periodo_2026').
    """
    if raw is None:
        return None, "data_ausente"

    if isinstance(raw, datetime):
        d = raw.date()
        anom = "data_fora_periodo_2026" if d.year != 2026 else None
        return d.isoformat(), anom
    if isinstance(raw, date):
        anom = "data_fora_periodo_2026" if raw.year != 2026 else None
        return raw.isoformat(), anom

    s = str(raw).strip()
    if not s or s.lower() in ("nan", "none", "null", "-"):
        return None, "data_ausente"

    # Serial Excel numérico (ex: 46050 ou "46050" ou "46050.0")
    if not fixed_yyyymmdd and re.match(r"^\d{5}(?:\.0+)?$", s):
        serial = int(float(s))
        if 40000 <= serial <= 55000:
            d = date(1899, 12, 30) + timedelta(days=serial)
            anom = "data_fora_periodo_2026" if d.year != 2026 else None
            return d.isoformat(), anom

    # YYYYMMDD (largura fixa)
    if fixed_yyyymmdd or re.match(r"^\d{8}$", s):
        if len(s) == 8 and s.isdigit():
            y, m, day = int(s[:4]), int(s[4:6]), int(s[6:8])
            try:
                d = date(y, m, day)
                anom = "data_fora_periodo_2026" if d.year != 2026 else None
                return d.isoformat(), anom
            except ValueError:
                return None, f"data_invalida:{s}"

    # Remove parte de hora se houver (ex: '2026-07-01 00:00:00')
    s_clean = re.sub(r"\s+\d{2}:\d{2}(:\d{2})?.*$", "", s).strip()

    # ISO YYYY-MM-DD ou YYYY/MM/DD
    m_iso = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$", s_clean)
    if m_iso:
        y, mo, day = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
        try:
            d = date(y, mo, day)
            anom = "data_fora_periodo_2026" if d.year != 2026 else None
            return d.isoformat(), anom
        except ValueError:
            return None, f"data_invalida:{s}"

    # DD/MM/YYYY ou DD/MM/YY ou DD-MM-YYYY
    m_br = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$", s_clean)
    if m_br:
        d1, d2, yr = int(m_br.group(1)), int(m_br.group(2)), int(m_br.group(3))
        if yr < 100:
            yr += 2000
        # Tenta DD/MM/YYYY primeiro; se mês > 12 e d1 <= 12, formato americano MM/DD/YYYY
        try:
            d = date(yr, d2, d1)
            anom = "data_fora_periodo_2026" if d.year != 2026 else None
            return d.isoformat(), anom
        except ValueError:
            if d2 > 12 and d1 <= 12:
                try:
                    d = date(yr, d1, d2)
                    anom = "data_fora_periodo_2026" if d.year != 2026 else "data_formato_mmddyyyy"
                    return d.isoformat(), anom
                except ValueError:
                    pass
            return None, f"data_invalida:{s}"

    # DD-mmm-YYYY ou DD de mês de YYYY (ex: 07-jan-2026, 22-jun-2026)
    m_mon = re.match(r"^(\d{1,2})[\s\-/de]+([a-zA-ZçÇ]+)[\s\-/de]+(\d{2,4})$", s_clean)
    if m_mon:
        day = int(m_mon.group(1))
        m_name = strip_accents(m_mon.group(2)).lower()
        yr = int(m_mon.group(3))
        if yr < 100:
            yr += 2000
        mo = PT_MONTHS.get(m_name) or PT_MONTHS.get(m_name[:3])
        if mo:
            try:
                d = date(yr, mo, day)
                anom = "data_fora_periodo_2026" if d.year != 2026 else None
                return d.isoformat(), anom
            except ValueError:
                return None, f"data_invalida:{s}"

    return None, f"data_invalida:{s[:25]}"


def normalize_amount(raw: Optional[object], in_cents: bool = False) -> Tuple[Optional[float], Optional[str]]:
    """
    Normaliza valores monetários em BRL.
    Retorna (valor_float_2_casas, anomalia_se_houver).
    """
    if raw is None:
        return None, "valor_ausente"

    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        val = float(raw) / 100.0 if in_cents else float(raw)
        if val <= 0 or val != val:  # <= 0 ou NaN
            return None, f"valor_invalido:{raw}"
        return round(val, 2), None

    s = str(raw).strip()
    if not s or s.lower() in ("nan", "none", "null", "-"):
        return None, "valor_ausente"

    if in_cents:
        if re.match(r"^\d+$", s):
            val = int(s) / 100.0
            if val <= 0:
                return None, f"valor_invalido:{s}"
            return round(val, 2), None
        return None, f"valor_invalido:{s[:20]}"

    # Remove 'R$', espaços e código de moeda sem remover letras isoladas de palavras inválidas
    cleaned = re.sub(r"(?i)R\$|BRL|\s+", "", s)
    if not cleaned:
        return None, f"valor_invalido:{s}"

    # Detecta sinal negativo
    if cleaned.startswith("-"):
        return None, f"valor_negativo:{s}"

    # Caso 1: formato brasileiro com vírgula decimal (ex: 12.836,60 ou 970,21)
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            # formato US 12,836.60
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")

    try:
        val = float(cleaned)
        if val <= 0 or val != val:
            return None, f"valor_invalido:{s}"
        return round(val, 2), None
    except ValueError:
        return None, f"valor_invalido:{s[:20]}"


def format_brl(value: Optional[float]) -> str:
    if value is None:
        return "N/D"
    formatted = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def format_date_br(iso_date: Optional[str]) -> str:
    if not iso_date or len(iso_date) < 10:
        return "N/D"
    return f"{iso_date[8:10]}/{iso_date[5:7]}/{iso_date[0:4]}"
