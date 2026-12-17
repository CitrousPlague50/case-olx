import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _try_recover_semicolon_8cols(parts: List[str]) -> Optional[List[str]]:
    """
    Recupera deterministicamente linhas ';' com 8 colunas onde um único ';' foi omitido
    entre dois campos adjacentes com fronteira léxica inequívoca.
    Layout esperado (9 cols): protocolo;data;valor;favorecido;cnpj;centro_custo;forma;conta_destino;via
    """
    if len(parts) != 8:
        return None

    for i, token in enumerate(parts):
        # Fronteira 0->1: protocolo colado com data (PAG-2026-123456 + data)
        if i == 0:
            m = re.match(r"^(PAG-\d{4}-\d{6})(.+)$", token)
            if m:
                return [m.group(1), m.group(2)] + parts[1:]
        # Fronteira 1->2: data colada com valor (ex: 10-jun-2026R$ 3.983,05 ou 2026-06-103983,05)
        if i == 1:
            m = re.match(
                r"^(\d{2}-[a-zA-ZçÇ]{3}-\d{4}|\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{2,4})(R\$\s*[\d.,]+|\d+[\d.,]*)$",
                token,
            )
            if m:
                return parts[:1] + [m.group(1), m.group(2)] + parts[2:]
        # Fronteira 2->3: valor colado com favorecido (ex: R$ 4.101,12Cobalto Materiais S.A.)
        if i == 2:
            m = re.match(r"^(R\$\s*[\d.]+,\d{2}|[\d.]+,\d{2}|\d+\.\d{2})([A-Za-zÀ-ÿ].+)$", token)
            if m:
                return parts[:2] + [m.group(1), m.group(2)] + parts[3:]
        # Fronteira 3->4: favorecido colado com CNPJ (ex: Granito Comércio S.A.99.300.246/0001-00)
        if i == 3:
            m = re.match(r"^(.+?)(\d{2}\.\d{3}\.\d{3}/\s*\d{4}-\d{2})$", token)
            if m:
                return parts[:3] + [m.group(1), re.sub(r"\s+", "", m.group(2))] + parts[4:]
        # Fronteira 4->5: CNPJ colado com centro_custo
        if i == 4:
            m = re.match(r"^(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})(CC-[A-Z]{2,4}-\d{2})$", token)
            if m:
                return parts[:4] + [m.group(1), m.group(2)] + parts[5:]
        # Fronteira 5->6: centro_custo colado com forma
        if i == 5:
            m = re.match(r"^(CC-[A-Z]{2,4}-\d{2})(.+)$", token)
            if m:
                return parts[:5] + [m.group(1), m.group(2)] + parts[6:]
        # Fronteira 7->8: conta_destino colada com via
        if i == 7:
            m = re.match(r"^(.+-\d)([12])$", token)
            if m:
                return parts[:7] + [m.group(1), m.group(2)]
    return None


def parse_txt_file(txt_path: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    file_name = txt_path.name
    raw_bytes = txt_path.read_bytes()
    encoding_issue = False
    try:
        text = raw_bytes.decode("utf-8")
        encoding = "utf-8"
    except UnicodeDecodeError:
        text = raw_bytes.decode("cp1252")
        encoding = "cp1252"
        encoding_issue = True

    lines = text.splitlines()
    non_empty = [(idx + 1, ln) for idx, ln in enumerate(lines) if ln.strip()]

    records: List[Dict[str, Any]] = []
    quarantines: List[Dict[str, Any]] = []
    stats = {
        "file": file_name,
        "encoding": encoding,
        "encoding_issue": encoding_issue,
        "layout": "unknown",
        "footer_lines_ignored": 0,
        "recovered_records": 0,
        "unrecoverable_records": 0,
    }

    if not non_empty:
        return records, quarantines, stats

    first_line = non_empty[0][1]

    # Layout 1: Delimitado por ';' com cabeçalho
    if ";" in first_line and "protocolo" in first_line.lower():
        stats["layout"] = "semicolon"
        for line_no, ln in non_empty[1:]:
            if ln.upper().startswith("TOTAL;"):
                stats["footer_lines_ignored"] += 1
                continue
            parts = ln.split(";")
            was_rec = False
            repairs: List[str] = []
            if len(parts) != 9:
                recovered = _try_recover_semicolon_8cols(parts)
                if recovered is not None:
                    parts = recovered
                    was_rec = True
                    repairs.append("txt_delimitador_ponto_virgula_recuperado")
                    stats["recovered_records"] += 1
                else:
                    stats["unrecoverable_records"] += 1
                    quarantines.append({
                        "origem_tipo": "txt",
                        "arquivo_origem": file_name,
                        "aba_origem": "txt_semicolon",
                        "linha_origem": line_no,
                        "defeito_tipo": "txt_colunas_invalidas",
                        "detalhe": f"Linha com {len(parts)} colunas em layout ';' (esperado 9).",
                        "raw_preview": ln[:160],
                    })
                    continue
            if encoding_issue:
                repairs.append("encoding_cp1252")
            records.append({
                "origem_tipo": "txt",
                "arquivo_origem": file_name,
                "aba_origem": "txt_semicolon",
                "linha_origem": line_no,
                "raw_protocolo": parts[0],
                "raw_data": parts[1],
                "raw_valor": parts[2],
                "raw_favorecido": parts[3],
                "raw_cnpj": parts[4],
                "raw_cc": parts[5],
                "raw_forma": parts[6],
                "raw_conta": parts[7],
                "raw_cod_barras": None,
                "raw_via": parts[8],
                "has_segunda_via_tag": False,
                "fixed_yyyymmdd": False,
                "in_cents": False,
                "was_recovered": was_rec,
                "repairs": repairs,
            })

    # Layout 2: Delimitado por '|' sem cabeçalho
    elif "|" in first_line:
        stats["layout"] = "pipe"
        for line_no, ln in non_empty:
            if ln.upper().startswith("TOTAL|"):
                stats["footer_lines_ignored"] += 1
                continue
            parts = ln.split("|")
            was_rec = False
            repairs = []
            if len(parts) != 9:
                if len(parts) == 10 and parts[1] == "":
                    parts = [parts[0]] + parts[2:]
                    was_rec = True
                    repairs.append("txt_pipe_duplo_recuperado")
                    stats["recovered_records"] += 1
                else:
                    stats["unrecoverable_records"] += 1
                    quarantines.append({
                        "origem_tipo": "txt",
                        "arquivo_origem": file_name,
                        "aba_origem": "txt_pipe",
                        "linha_origem": line_no,
                        "defeito_tipo": "txt_colunas_invalidas",
                        "detalhe": f"Linha com {len(parts)} colunas em layout '|' (esperado 9).",
                        "raw_preview": ln[:160],
                    })
                    continue
            if encoding_issue:
                repairs.append("encoding_cp1252")
            # data|favorecido|cnpj|valor|forma|centro_custo|protocolo|via|conta_destino
            records.append({
                "origem_tipo": "txt",
                "arquivo_origem": file_name,
                "aba_origem": "txt_pipe",
                "linha_origem": line_no,
                "raw_data": parts[0],
                "raw_favorecido": parts[1],
                "raw_cnpj": parts[2],
                "raw_valor": parts[3],
                "raw_forma": parts[4],
                "raw_cc": parts[5],
                "raw_protocolo": parts[6],
                "raw_via": parts[7],
                "raw_conta": parts[8],
                "raw_cod_barras": None,
                "has_segunda_via_tag": False,
                "fixed_yyyymmdd": False,
                "in_cents": False,
                "was_recovered": was_rec,
                "repairs": repairs,
            })

    # Layout 3: Largura fixa (103 caracteres)
    else:
        stats["layout"] = "fixed_103"
        for line_no, ln in non_empty:
            if ln.startswith("99999999TOTAL") or ln.upper().startswith("TOTAL"):
                stats["footer_lines_ignored"] += 1
                continue
            if len(ln) != 103:
                stats["unrecoverable_records"] += 1
                quarantines.append({
                    "origem_tipo": "txt",
                    "arquivo_origem": file_name,
                    "aba_origem": "txt_fixed_103",
                    "linha_origem": line_no,
                    "defeito_tipo": "txt_largura_fixa_truncado",
                    "detalhe": f"Registro CNAB largura fixa truncado ({len(ln)} caracteres de 103 esperados).",
                    "raw_preview": ln[:160],
                })
                continue
            repairs = ["encoding_cp1252"] if encoding_issue else []
            records.append({
                "origem_tipo": "txt",
                "arquivo_origem": file_name,
                "aba_origem": "txt_fixed_103",
                "linha_origem": line_no,
                "raw_data": ln[0:8],
                "raw_valor": ln[8:21],
                "raw_cnpj": ln[21:35],
                "raw_favorecido": ln[35:75].strip(),
                "raw_cc": ln[75:85].strip(),
                "raw_protocolo": ln[85:99].strip(),
                "raw_forma": ln[99:102].strip(),
                "raw_via": ln[102:103].strip(),
                "raw_conta": None,
                "raw_cod_barras": None,
                "has_segunda_via_tag": False,
                "fixed_yyyymmdd": True,
                "in_cents": True,
                "was_recovered": False,
                "repairs": repairs,
            })

    return records, quarantines, stats
