import email
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email import policy
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Dict, List, Optional
import pandas as pd

from backend.ingestion.reference_loader import ReferenceCatalog
from backend.normalization.normalizers import strip_accents

TZ_BRT = timezone(timedelta(hours=-3))


@dataclass
class ParsedRequest:
    id_pedido: str
    canal: str
    data_solicitacao: str  # YYYY-MM-DD HH:MM:SS
    data_referencia: str   # YYYY-MM-DD (para datas relativas como 'ontem')
    solicitante_nome: str
    solicitante_email: str
    solicitante_area: str
    solicitante_reconhecido: bool
    assunto: Optional[str]
    texto_original: str
    texto_util: str


def _clean_email_body(body_text: str, requester_name: Optional[str] = None) -> str:
    """Isola o parágrafo útil do e-mail preservando o texto original separadamente."""
    lines = [ln.strip() for ln in body_text.splitlines() if ln.strip()]
    if not lines:
        return ""
    if lines and re.match(r"^(ol[aá]|oi|bom dia|boa tarde|boa noite)\s*,?\s*(time|equipe|pessoal|otto)", lines[0], re.I):
        lines = lines[1:]
    # Remove assinatura final típica de 2-3 linhas ("Obrigado, Nome, Área")
    while lines and re.match(r"^(obrigad[oa]|att\.?|atenciosamente|abs|abra[cç]os|grato|valeu)[,!.]?$", lines[-1], re.I):
        lines.pop()
    if len(lines) >= 2:
        # Se última linha é nome de área curta e penúltima é nome do solicitante
        if len(lines[-1]) <= 20 and requester_name and strip_accents(lines[-2]).upper() == strip_accents(requester_name).upper():
            lines = lines[:-2]
            while lines and re.match(r"^(obrigad[oa]|att\.?|atenciosamente|abs|abra[cç]os|grato|valeu)[,!.]?$", lines[-1], re.I):
                lines.pop()
    return " ".join(lines).strip() or body_text.strip()


def load_all_pedidos(base_dir: Path, catalog: ReferenceCatalog) -> Dict[str, ParsedRequest]:
    pedidos_dir = base_dir / "pedidos"
    result: Dict[str, ParsedRequest] = {}

    # 1. CSV (3.000 pedidos)
    csv_path = pedidos_dir / "pedidos.csv"
    df_csv = pd.read_csv(csv_path)
    for _, row in df_csv.iterrows():
        pid = str(row["id_pedido"]).strip()
        dt_str = str(row["data_hora"]).strip()
        dt_ref = dt_str[:10]
        email_raw = str(row["email"]).strip().lower()
        nome_raw = str(row["solicitante"]).strip()
        area_raw = str(row["area"]).strip()

        req_ref = catalog.requesters_by_email.get(email_raw) or catalog.requesters_by_name.get(
            strip_accents(nome_raw).upper()
        )
        area_trusted = req_ref.area if req_ref else area_raw
        nome_trusted = req_ref.nome if req_ref else nome_raw
        email_trusted = req_ref.email if req_ref else email_raw
        texto = str(row["texto"]).strip()

        result[pid] = ParsedRequest(
            id_pedido=pid,
            canal="csv",
            data_solicitacao=dt_str,
            data_referencia=dt_ref,
            solicitante_nome=nome_trusted,
            solicitante_email=email_trusted,
            solicitante_area=area_trusted,
            solicitante_reconhecido=req_ref is not None,
            assunto=None,
            texto_original=texto,
            texto_util=texto,
        )

    # 2. Slack JSON (3.000 pedidos)
    slack_path = pedidos_dir / "slack_export.json"
    slack_data = json.loads(slack_path.read_text(encoding="utf-8"))
    for msg in slack_data.get("messages", []):
        pid = str(msg["pedido_id"]).strip()
        ts_val = float(msg["ts"])
        dt_obj = datetime.fromtimestamp(ts_val, tz=TZ_BRT)
        dt_str = dt_obj.strftime("%Y-%m-%d %H:%M:%S")
        dt_ref = dt_obj.strftime("%Y-%m-%d")

        slack_uid = str(msg.get("user", "")).strip()
        uname = str(msg.get("user_name", "")).strip()
        req_ref = catalog.requesters_by_slack.get(slack_uid) or catalog.requesters_by_name.get(
            strip_accents(uname).upper()
        )
        texto = str(msg.get("text", "")).strip()

        result[pid] = ParsedRequest(
            id_pedido=pid,
            canal="slack",
            data_solicitacao=dt_str,
            data_referencia=dt_ref,
            solicitante_nome=req_ref.nome if req_ref else uname,
            solicitante_email=req_ref.email if req_ref else "",
            solicitante_area=req_ref.area if req_ref else "Desconhecida",
            solicitante_reconhecido=req_ref is not None,
            assunto=slack_data.get("channel", "#financeiro-pedidos"),
            texto_original=texto,
            texto_util=texto,
        )

    # 3. EML (2.000 pedidos)
    eml_dir = pedidos_dir / "emails"
    for eml_file in sorted(eml_dir.glob("*.eml")):
        pid = eml_file.stem.strip()
        with eml_file.open("rb") as fp:
            msg = email.message_from_binary_file(fp, policy=policy.default)

        from_hdr = str(msg.get("From", "")).strip()
        m_addr = re.search(r"<([^>]+)>", from_hdr)
        email_addr = (m_addr.group(1) if m_addr else from_hdr).strip().lower()
        m_name = re.match(r"^([^<]+)<", from_hdr)
        disp_name = m_name.group(1).strip().strip('"') if m_name else email_addr

        req_ref = catalog.requesters_by_email.get(email_addr) or catalog.requesters_by_name.get(
            strip_accents(disp_name).upper()
        )

        raw_date_hdr = msg.get("Date")
        try:
            dt_parsed = parsedate_to_datetime(raw_date_hdr).astimezone(TZ_BRT)
            dt_str = dt_parsed.strftime("%Y-%m-%d %H:%M:%S")
            dt_ref = dt_parsed.strftime("%Y-%m-%d")
        except Exception:
            dt_str = str(raw_date_hdr or "")
            dt_ref = "2026-11-15"

        body_part = msg.get_body(preferencelist=("plain", "html"))
        body_text = body_part.get_content().strip() if body_part else ""
        subj = str(msg.get("Subject", "")).strip()
        nome_final = req_ref.nome if req_ref else disp_name
        texto_util = _clean_email_body(body_text, nome_final)

        result[pid] = ParsedRequest(
            id_pedido=pid,
            canal="email",
            data_solicitacao=dt_str,
            data_referencia=dt_ref,
            solicitante_nome=nome_final,
            solicitante_email=req_ref.email if req_ref else email_addr,
            solicitante_area=req_ref.area if req_ref else "Desconhecida",
            solicitante_reconhecido=req_ref is not None,
            assunto=subj,
            texto_original=body_text,
            texto_util=texto_util,
        )

    return result
