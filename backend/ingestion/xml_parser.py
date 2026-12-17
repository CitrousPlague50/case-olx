import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Tuple

BARE_AMP_RE = re.compile(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)")
UNCLOSED_LEAF_RE = re.compile(
    r"<(CC|tipo|centroCusto|dataPagamento|valor|protocolo|descricao|autenticacao|codigoBarras|Obs)"
    r"([^/>]*)>([^<]*?)\s*(?=<(?!/\1>))"
)


def _repair_xml_fragment(fragment: str) -> Tuple[str, List[str]]:
    repairs: List[str] = []
    fixed = fragment
    if BARE_AMP_RE.search(fixed):
        fixed = BARE_AMP_RE.sub("&amp;", fixed)
        repairs.append("xml_amp_nao_escapado")
    if UNCLOSED_LEAF_RE.search(fixed):
        fixed = UNCLOSED_LEAF_RE.sub(r"<\1\2>\3</\1>", fixed)
        repairs.append("xml_tag_nao_fechada")
    return fixed, repairs


def _extract_v1_pagamento(elem: ET.Element, file_name: str, line_hint: int, was_recovered: bool, repairs: List[str]) -> Dict[str, Any]:
    fav = elem.find("favorecido")
    fav_nome = fav.findtext("nome") if fav is not None else None
    fav_cnpj = fav.findtext("cnpj") if fav is not None else None

    conta_el = elem.find("contaDestino")
    conta_raw = None
    if conta_el is not None:
        if conta_el.attrib:
            b = conta_el.attrib.get("banco", "")
            a = conta_el.attrib.get("agencia", "")
            c = conta_el.attrib.get("conta", "")
            conta_raw = f"{b}/{a}/{c}".strip("/")
        elif conta_el.text:
            conta_raw = conta_el.text.strip()

    cod_barras = elem.findtext("codigoBarras")
    seg_via = elem.find("segundaVia") is not None

    return {
        "origem_tipo": "xml",
        "arquivo_origem": file_name,
        "aba_origem": "xml_v1",
        "linha_origem": line_hint,
        "raw_protocolo": elem.findtext("protocolo"),
        "raw_data": elem.findtext("dataPagamento"),
        "raw_valor": elem.findtext("valor"),
        "raw_favorecido": fav_nome,
        "raw_cnpj": fav_cnpj,
        "raw_cc": elem.findtext("centroCusto"),
        "raw_forma": elem.findtext("tipo"),
        "raw_conta": conta_raw,
        "raw_cod_barras": cod_barras,
        "raw_via": "2" if seg_via else "1",
        "has_segunda_via_tag": seg_via,
        "was_recovered": was_recovered,
        "repairs": repairs,
    }


def _extract_v2_registro(elem: ET.Element, file_name: str, line_hint: int, was_recovered: bool, repairs: List[str]) -> Dict[str, Any]:
    fav = elem.find("Fav")
    fav_nome = fav.text.strip() if (fav is not None and fav.text) else None
    fav_cnpj = fav.attrib.get("cnpj") if fav is not None else None

    conta_el = elem.find("Conta")
    conta_raw = None
    if conta_el is not None:
        if conta_el.attrib:
            b = conta_el.attrib.get("b", "")
            a = conta_el.attrib.get("a", "")
            c = conta_el.attrib.get("c", "")
            conta_raw = f"{b}/{a}/{c}".strip("/")
        elif conta_el.text:
            conta_raw = conta_el.text.strip()

    cod_barras = elem.findtext("CodBarras")
    via_attr = elem.attrib.get("via", "1")

    return {
        "origem_tipo": "xml",
        "arquivo_origem": file_name,
        "aba_origem": "xml_v2",
        "linha_origem": line_hint,
        "raw_protocolo": elem.attrib.get("protocolo"),
        "raw_data": elem.attrib.get("data"),
        "raw_valor": elem.attrib.get("vlr"),
        "raw_favorecido": fav_nome,
        "raw_cnpj": fav_cnpj,
        "raw_cc": elem.findtext("CC"),
        "raw_forma": elem.attrib.get("forma"),
        "raw_conta": conta_raw,
        "raw_cod_barras": cod_barras,
        "raw_via": via_attr,
        "has_segunda_via_tag": str(via_attr).strip() == "2",
        "was_recovered": was_recovered,
        "repairs": repairs,
    }


def parse_xml_file(xml_path: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Retorna (raw_records, quarantine_items, file_stats).
    Se o arquivo XML possuir erro estrutural, executa recuperação controlada bloco a bloco
    sem inventar campos e registra os blocos truncados/irrecuperáveis em quarentena.
    """
    file_name = xml_path.name
    raw_bytes = xml_path.read_bytes()
    encoding_issue = False
    try:
        text = raw_bytes.decode("utf-8")
        encoding = "utf-8"
    except UnicodeDecodeError:
        text = raw_bytes.decode("cp1252", errors="replace")
        encoding = "cp1252"
        encoding_issue = True

    records: List[Dict[str, Any]] = []
    quarantines: List[Dict[str, Any]] = []
    stats = {
        "file": file_name,
        "encoding": encoding,
        "encoding_issue": encoding_issue,
        "structural_error": False,
        "structural_error_detail": None,
        "recovered_records": 0,
        "unrecoverable_records": 0,
    }

    # Tentativa 1: parser XML estrito no documento inteiro
    try:
        root = ET.fromstring(text)
        for idx, child in enumerate(root, start=1):
            if child.tag == "pagamento":
                records.append(_extract_v1_pagamento(child, file_name, idx, False, []))
            elif child.tag == "Registro":
                records.append(_extract_v2_registro(child, file_name, idx, False, []))
        return records, quarantines, stats
    except ET.ParseError as err:
        stats["structural_error"] = True
        stats["structural_error_detail"] = str(err)

    # Tentativa 2: recuperação controlada registro a registro (<pagamento> e <Registro>)
    token_re = re.compile(
        r"(<pagamento\b[\s\S]*?</pagamento>|<Registro\b[\s\S]*?</Registro>|<pagamento\b[\s\S]*$|<Registro\b[\s\S]*$)"
    )
    for match in token_re.finditer(text):
        frag = match.group(1)
        line_no = text.count("\n", 0, match.start()) + 1
        is_pag = frag.startswith("<pagamento")
        expected_close = "</pagamento>" if is_pag else "</Registro>"

        if not frag.rstrip().endswith(expected_close):
            # Bloco truncado no fim do arquivo: não inventar dados!
            stats["unrecoverable_records"] += 1
            quarantines.append({
                "origem_tipo": "xml",
                "arquivo_origem": file_name,
                "aba_origem": "xml_recovery",
                "linha_origem": line_no,
                "defeito_tipo": "xml_registro_truncado",
                "detalhe": f"Bloco XML truncado sem fechamento {expected_close} na linha {line_no}.",
                "raw_preview": frag[:180],
            })
            continue

        repaired_frag, repairs = _repair_xml_fragment(frag)
        if not repairs:
            repairs = ["xml_recuperado_de_arquivo_corrompido"]
        try:
            elem = ET.fromstring(repaired_frag)
            if elem.tag == "pagamento":
                records.append(_extract_v1_pagamento(elem, file_name, line_no, True, repairs))
            elif elem.tag == "Registro":
                records.append(_extract_v2_registro(elem, file_name, line_no, True, repairs))
            stats["recovered_records"] += 1
        except ET.ParseError as block_err:
            stats["unrecoverable_records"] += 1
            quarantines.append({
                "origem_tipo": "xml",
                "arquivo_origem": file_name,
                "aba_origem": "xml_recovery",
                "linha_origem": line_no,
                "defeito_tipo": "xml_bloco_invalido",
                "detalhe": f"Falha ao recuperar bloco na linha {line_no}: {block_err}",
                "raw_preview": frag[:180],
            })

    return records, quarantines, stats
