from pathlib import Path
from backend.config import settings
from backend.ingestion.excel_parser import parse_excel_file
from backend.ingestion.pedidos_parser import load_all_pedidos
from backend.ingestion.reference_loader import ReferenceCatalog
from backend.ingestion.txt_parser import parse_txt_file
from backend.ingestion.xml_parser import parse_xml_file
from backend.main import runtime


def test_xml_parser_handles_valid_and_broken_xml():
    xml_dir = settings.base_data_dir / "comprovantes" / "xml"
    valid_recs, valid_q, valid_st = parse_xml_file(xml_dir / "export_banco_003.xml")
    assert valid_st["structural_error"] is False
    assert len(valid_recs) >= 490
    assert len(valid_q) == 0

    broken_recs, broken_q, broken_st = parse_xml_file(xml_dir / "remessa_0705_1105.xml")
    assert broken_st["structural_error"] is True
    assert broken_st["recovered_records"] == 499
    assert broken_st["unrecoverable_records"] == 1
    assert len(broken_q) == 1


def test_txt_parser_handles_all_three_layouts_and_cp1252():
    txt_dir = settings.base_data_dir / "comprovantes" / "txt"
    r_semi, _, st_semi = parse_txt_file(txt_dir / "CNAB_0806.txt")
    assert st_semi["layout"] == "semicolon"
    assert st_semi["encoding"] == "cp1252"
    assert st_semi["recovered_records"] > 0
    assert len(r_semi) == 1000

    r_pipe, _, st_pipe = parse_txt_file(txt_dir / "CNAB_0207.txt")
    assert st_pipe["layout"] == "pipe"
    assert st_pipe["footer_lines_ignored"] == 1
    assert len(r_pipe) == 1000

    r_fw, q_fw, st_fw = parse_txt_file(txt_dir / "CNAB_1410.txt")
    assert st_fw["layout"] == "fixed_103"
    assert len(r_fw) + len(q_fw) == 1000


def test_excel_parser_skips_aux_and_detects_shifted_headers():
    xls_dir = settings.base_data_dir / "comprovantes" / "excel"
    recs, _, st = parse_excel_file(xls_dir / "Pagamentos 02-2026 (cópia).xlsx")
    assert st["aux_sheets_ignored"] == 1
    assert st["shifted_header_sheets"] >= 1
    assert len(recs) >= 1990


def test_pedidos_parser_loads_csv_slack_and_eml():
    cat = ReferenceCatalog.from_excel(settings.base_data_dir / "centros_de_custo.xlsx")
    pedidos = load_all_pedidos(settings.base_data_dir, cat)
    assert len(pedidos) == 8000
    channels = {p.canal for p in pedidos.values()}
    assert channels == {"csv", "slack", "email"}


def test_rule_conflict_security_escalation_never_downgraded():
    """
    Conflito entre regras (Seção 3.1):
    Solicitante de área não autorizada pede documento restrito CC-RH-02 SEM informar valor/data (Regra 6 vs Regra 1).
    A condição de segurança mais restritiva (Regra 1 -> escalar) deve prevalecer e NUNCA ser convertida em envio
    nem expor dados do documento restrito.
    """
    eng = runtime.policy_engine
    out = eng.evaluate(
        texto_pedido="Preciso do comprovante da folha de pagamento urgente!",
        solicitante_nome="Camila Rocha",
        solicitante_email="camila.rocha@empresa-ficticia.example",
        solicitante_area="Marketing",
    )
    assert out.acao == "escalar"
    assert out.autorizacao_valida is False
    assert any("REGRA_1_CC_RH_02_BLOQUEADA" in r for r in out.regras_acionadas)
