from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import openpyxl

from backend.normalization.normalizers import strip_accents

COLUMN_MAP = {
    "protocolo": "raw_protocolo",
    "id": "raw_protocolo",
    "data": "raw_data",
    "dt. pagamento": "raw_data",
    "dt pagamento": "raw_data",
    "data_pgto": "raw_data",
    "data pagamento": "raw_data",
    "valor": "raw_valor",
    "valor (r$)": "raw_valor",
    "vlr": "raw_valor",
    "favorecido": "raw_favorecido",
    "fornecedor": "raw_favorecido",
    "razao_social": "raw_favorecido",
    "cnpj": "raw_cnpj",
    "cnpj/cpf": "raw_cnpj",
    "centro de custo": "raw_cc",
    "c. custo": "raw_cc",
    "cc": "raw_cc",
    "centro_custo": "raw_cc",
    "forma": "raw_forma",
    "meio de pagamento": "raw_forma",
    "tipo": "raw_forma",
    "conta destino": "raw_conta",
    "dados bancarios": "raw_conta",
    "destino": "raw_conta",
    "conta_destino": "raw_conta",
    "via": "raw_via",
    "emissao": "raw_via",
}


def _normalize_col_header(val: object) -> str:
    if val is None:
        return ""
    return strip_accents(str(val)).lower().strip()


def parse_excel_file(excel_path: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    file_name = excel_path.name
    wb = openpyxl.load_workbook(excel_path, read_only=True, data_only=True)

    records: List[Dict[str, Any]] = []
    quarantines: List[Dict[str, Any]] = []
    stats = {
        "file": file_name,
        "total_sheets": len(wb.sheetnames),
        "data_sheets": 0,
        "aux_sheets_ignored": 0,
        "shifted_header_sheets": 0,
        "footer_rows_ignored": 0,
    }

    for sname in wb.sheetnames:
        ws = wb[sname]
        col_indices: Optional[Dict[str, int]] = None
        header_row_num = 0

        for row_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
            non_empty = [(i, v) for i, v in enumerate(row) if v is not None and str(v).strip() != ""]
            if not non_empty:
                continue

            if col_indices is None:
                if row_idx <= 10 and len(non_empty) >= 5:
                    mapped: Dict[str, int] = {}
                    for col_i, cell_val in non_empty:
                        norm_h = _normalize_col_header(cell_val)
                        if norm_h in COLUMN_MAP:
                            mapped[COLUMN_MAP[norm_h]] = col_i
                    if len(mapped) >= 6:
                        col_indices = mapped
                        header_row_num = row_idx
                        stats["data_sheets"] += 1
                        if header_row_num > 1:
                            stats["shifted_header_sheets"] += 1
                continue

            # Linhas de rodapé/totalização no fim da aba
            first_str = str(non_empty[0][1]).strip().upper()
            if first_str.startswith("TOTAL") or len(non_empty) <= 2:
                stats["footer_rows_ignored"] += 1
                continue

            repairs: List[str] = []
            if header_row_num > 1:
                repairs.append(f"excel_cabecalho_linha_{header_row_num}")

            def _get(field: str) -> Any:
                idx = col_indices.get(field)
                return row[idx] if (idx is not None and idx < len(row)) else None

            records.append({
                "origem_tipo": "excel",
                "arquivo_origem": file_name,
                "aba_origem": sname,
                "linha_origem": row_idx,
                "raw_protocolo": _get("raw_protocolo"),
                "raw_data": _get("raw_data"),
                "raw_valor": _get("raw_valor"),
                "raw_favorecido": _get("raw_favorecido"),
                "raw_cnpj": _get("raw_cnpj"),
                "raw_cc": _get("raw_cc"),
                "raw_forma": _get("raw_forma"),
                "raw_conta": _get("raw_conta"),
                "raw_cod_barras": None,
                "raw_via": _get("raw_via"),
                "has_segunda_via_tag": False,
                "fixed_yyyymmdd": False,
                "in_cents": False,
                "was_recovered": False,
                "repairs": repairs,
            })

        if col_indices is None:
            stats["aux_sheets_ignored"] += 1

    wb.close()
    return records, quarantines, stats
