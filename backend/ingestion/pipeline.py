import hashlib
import json
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import delete, insert, text
from sqlalchemy.orm import Session

from backend.config import ROOT_DIR, settings
from backend.database import Base, SessionLocal, engine
from backend.ingestion.excel_parser import parse_excel_file
from backend.ingestion.reference_loader import ReferenceCatalog
from backend.ingestion.txt_parser import parse_txt_file
from backend.ingestion.xml_parser import parse_xml_file
from backend.models import (
    CostCenter,
    DataQualityMetric,
    PaymentRecord,
    QuarantineRecord,
    RegisteredRequester,
    Supplier,
)
from backend.normalization.normalizers import (
    normalize_amount,
    normalize_cnpj,
    normalize_cost_center,
    normalize_date,
    normalize_payment_method,
    normalize_protocol,
    normalize_supplier_key,
    normalize_via,
)
from backend.normalization.sanitization import (
    sanitize_destination_account,
    scrub_sensitive_financial_text,
)


def _make_source_hash(origem: str, arquivo: str, aba: Optional[str], linha: Optional[int], proto: Optional[str]) -> str:
    raw = f"{origem}|{arquivo}|{aba or ''}|{linha or 0}|{proto or ''}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:40]


def ensure_audit_append_only_triggers(db: Session) -> None:
    """Cria triggers no SQLite para garantir imutabilidade append-only mesmo fora do ORM."""
    if not settings.database_url.startswith("sqlite"):
        return
    db.execute(
        text(
            """
            CREATE TRIGGER IF NOT EXISTS trg_audit_no_update
            BEFORE UPDATE ON audit_events
            BEGIN
                SELECT RAISE(ABORT, 'Violação de segurança: trilha de auditoria é append-only.');
            END;
            """
        )
    )
    db.execute(
        text(
            """
            CREATE TRIGGER IF NOT EXISTS trg_audit_no_delete
            BEFORE DELETE ON audit_events
            BEGIN
                SELECT RAISE(ABORT, 'Violação de segurança: trilha de auditoria é append-only.');
            END;
            """
        )
    )
    db.commit()


def run_ingestion_pipeline(base_dir: Optional[Path] = None, force_rebuild: bool = True) -> Dict[str, Any]:
    """
    Executa a ingestão completa e idempotente dos cadastros e dos 175 arquivos de comprovantes.
    Calcula dinamicamente todas as métricas de qualidade de dados sem valores fixos.
    """
    t0 = time.perf_counter()
    data_dir = (base_dir or settings.base_data_dir).resolve()
    if not data_dir.exists():
        raise FileNotFoundError(f"Diretório da base não encontrado: {data_dir}")

    Base.metadata.create_all(bind=engine)

    catalog = ReferenceCatalog.from_excel(data_dir / "centros_de_custo.xlsx")

    file_counts = {"xml": 0, "txt": 0, "excel": 0}
    counters = Counter()
    origin_defect_counts: Dict[Tuple[str, str], Counter] = defaultdict(Counter)

    def _record_defect(defeito: str, origem: str, total: int = 1, rec: int = 0, unrec: int = 0) -> None:
        key = (defeito, origem)
        origin_defect_counts[key]["quantidade"] += total
        origin_defect_counts[key]["recuperados"] += rec
        origin_defect_counts[key]["nao_recuperados"] += unrec

    all_normalized: List[Dict[str, Any]] = []
    all_quarantines: List[Dict[str, Any]] = []
    seen_source_hashes = set()

    def _process_raw_item(raw: Dict[str, Any]) -> None:
        origem = raw["origem_tipo"]
        arquivo = raw["arquivo_origem"]
        aba = raw.get("aba_origem")
        linha = raw.get("linha_origem")
        s_hash = _make_source_hash(origem, arquivo, aba, linha, str(raw.get("raw_protocolo") or ""))
        if s_hash in seen_source_hashes:
            return
        seen_source_hashes.add(s_hash)

        counters["raw_records_found"] += 1
        counters[f"raw_records_{origem}"] += 1

        flags: List[str] = list(raw.get("repairs", []))

        # 1. Protocolo
        proto, proto_err = normalize_protocol(raw.get("raw_protocolo"))
        if proto_err == "protocolo_ausente":
            flags.append("protocolo_ausente")
            _record_defect("Protocolo de pagamento ausente", origem.upper(), 1, 0, 1)
            counters["missing_protocol"] += 1
        elif proto_err == "protocolo_formato_ajustado":
            flags.append("protocolo_formato_ajustado")
            _record_defect("Protocolo fora do padrão canônico", origem.upper(), 1, 1, 0)
        elif proto_err:
            flags.append(proto_err)
            _record_defect("Protocolo inválido", origem.upper(), 1, 0, 1)
            counters["invalid_protocol"] += 1

        # 2. Data
        iso_date, date_anom = normalize_date(raw.get("raw_data"), fixed_yyyymmdd=bool(raw.get("fixed_yyyymmdd")))
        if iso_date is None:
            flags.append(date_anom or "data_invalida")
            _record_defect("Data inválida ou ausente", origem.upper(), 1, 0, 1)
            counters["invalid_date"] += 1
        elif date_anom == "data_fora_periodo_2026":
            flags.append("data_fora_periodo_2026")
            _record_defect("Data fora do exercício 2026 (ano inconsistente)", origem.upper(), 1, 0, 1)
            counters["out_of_range_date"] += 1
        elif date_anom:
            flags.append(date_anom)
            _record_defect("Formato de data não convencional normalizado", origem.upper(), 1, 1, 0)

        # 3. Valor
        valor, val_anom = normalize_amount(raw.get("raw_valor"), in_cents=bool(raw.get("in_cents")))
        if valor is None:
            flags.append(val_anom or "valor_invalido")
            _record_defect("Valor monetário inválido, zerado ou negativo", origem.upper(), 1, 0, 1)
            counters["invalid_amount"] += 1

        # 4. CNPJ e Fornecedor
        cnpj_norm, cnpj_err = normalize_cnpj(raw.get("raw_cnpj"))
        fav_orig = str(raw.get("raw_favorecido") or "").strip() or None
        sup_ref = catalog.resolve_supplier(fav_orig, cnpj_norm)

        if cnpj_err:
            flags.append(cnpj_err)
            if sup_ref:
                cnpj_norm = sup_ref.cnpj
                _record_defect("CNPJ ausente ou incompleto (recuperado via cadastro)", origem.upper(), 1, 1, 0)
            else:
                _record_defect("CNPJ ausente ou inválido sem correspondência", origem.upper(), 1, 0, 1)

        if sup_ref:
            forn_canonico = sup_ref.razao_social
            forn_norm = sup_ref.nome_normalizado
            forn_ok = True
            if fav_orig and fav_orig != forn_canonico:
                flags.append("grafia_fornecedor_normalizada")
                _record_defect("Divergência de grafia/truncamento em nome de fornecedor", origem.upper(), 1, 1, 0)
                counters["supplier_spelling_normalized"] += 1
        else:
            forn_canonico = fav_orig
            forn_norm = normalize_supplier_key(fav_orig)
            forn_ok = False
            flags.append("fornecedor_nao_reconhecido")
            _record_defect("Fornecedor não reconhecido no cadastro mestre", origem.upper(), 1, 0, 1)
            counters["unrecognized_supplier"] += 1

        # 5. Centro de custo (Regra 2: herança do centro de custo padrão do fornecedor quando ausente)
        cc_orig = normalize_cost_center(raw.get("raw_cc"))
        cc_herdado = False
        if cc_orig:
            if cc_orig in catalog.cost_centers:
                cc_efetivo = cc_orig
            else:
                flags.append(f"centro_custo_desconhecido:{cc_orig}")
                if sup_ref and sup_ref.centro_custo_padrao in catalog.cost_centers:
                    cc_efetivo = sup_ref.centro_custo_padrao
                    cc_herdado = True
                    _record_defect("Centro de custo inexistente (substituído pelo padrão do fornecedor)", origem.upper(), 1, 1, 0)
                else:
                    cc_efetivo = None
                    _record_defect("Centro de custo inexistente sem fallback", origem.upper(), 1, 0, 1)
        else:
            counters["missing_cost_center"] += 1
            if sup_ref and sup_ref.centro_custo_padrao in catalog.cost_centers:
                cc_efetivo = sup_ref.centro_custo_padrao
                cc_herdado = True
                flags.append("centro_custo_herdado_fornecedor")
                _record_defect("Centro de custo ausente (preenchido via fornecedor padrão)", origem.upper(), 1, 1, 0)
            else:
                cc_efetivo = None
                flags.append("centro_custo_ausente_sem_fallback")
                _record_defect("Centro de custo ausente sem fornecedor cadastrado", origem.upper(), 1, 0, 1)

        # 6. Forma, Via e Sanitização Bancária (Regra 4)
        forma = normalize_payment_method(raw.get("raw_forma"))
        via = normalize_via(raw.get("raw_via"), bool(raw.get("has_segunda_via_tag")))
        conta_sanitizada = sanitize_destination_account(
            raw.get("raw_conta"),
            raw.get("raw_cod_barras"),
            forma,
        )

        # Registro utilizável para matching seguro: precisa ter valor válido, data válida em 2026 e fornecedor ou protocolo
        # Nota: se data for fora de 2026 (ex: 2027), mantemos o registro no banco com flag e data preservada,
        # mas sinalizamos anomalia; se data ou valor forem nulos, registro não é utilizável para envio automático.
        is_usable = (
            valor is not None
            and iso_date is not None
            and (forn_ok or proto is not None)
        )
        if not is_usable:
            counters["unusable_normalized_records"] += 1

        all_normalized.append({
            "source_hash": s_hash,
            "protocolo": proto,
            "data_pagamento": iso_date,
            "ano_mes": iso_date[:7] if iso_date else None,
            "valor": valor,
            "favorecido_original": fav_orig,
            "fornecedor_canonico": forn_canonico,
            "fornecedor_normalizado": forn_norm,
            "cnpj": cnpj_norm,
            "centro_custo_original": cc_orig,
            "centro_custo_efetivo": cc_efetivo,
            "centro_custo_herdado": cc_herdado,
            "forma_pagamento": forma,
            "conta_mascarada": conta_sanitizada,
            "via": via,
            "origem_tipo": origem,
            "arquivo_origem": arquivo,
            "aba_origem": aba,
            "linha_origem": linha,
            "fornecedor_reconhecido": forn_ok,
            "is_usable": is_usable,
            "is_canonical_version": True,
            "has_multiple_vias": False,
            "is_duplicate_copy": False,
            "was_recovered": bool(raw.get("was_recovered")),
            "quality_flags": json.dumps(flags, ensure_ascii=False) if flags else None,
        })

    # --- 1. Ingestão XML ---
    xml_dir = data_dir / "comprovantes" / "xml"
    for xml_file in sorted(xml_dir.glob("*.xml")):
        file_counts["xml"] += 1
        recs, quars, st = parse_xml_file(xml_file)
        if st["encoding_issue"]:
            counters["encoding_issue_files"] += 1
            _record_defect("Arquivo em codificação CP1252 (convertido para UTF-8)", "XML", len(recs), len(recs), 0)
        if st["structural_error"]:
            counters["xml_broken_files"] += 1
            counters["xml_recovered_records"] += st["recovered_records"]
            counters["xml_unrecoverable_records"] += st["unrecoverable_records"]
            _record_defect(
                "XML com erro estrutural (tags abertas, '&' literal ou truncamento EOF)",
                "XML",
                st["recovered_records"] + st["unrecoverable_records"],
                st["recovered_records"],
                st["unrecoverable_records"],
            )
        for r in recs:
            _process_raw_item(r)
        all_quarantines.extend(quars)

    # --- 2. Ingestão TXT ---
    txt_dir = data_dir / "comprovantes" / "txt"
    for txt_file in sorted(txt_dir.glob("*.txt")):
        file_counts["txt"] += 1
        recs, quars, st = parse_txt_file(txt_file)
        counters[f"txt_layout_{st['layout']}"] += 1
        if st["encoding_issue"]:
            counters["encoding_issue_files"] += 1
            _record_defect("Arquivo em codificação CP1252 (convertido para UTF-8)", "TXT", len(recs), len(recs), 0)
        if st["footer_lines_ignored"] > 0:
            counters["footer_lines_ignored"] += st["footer_lines_ignored"]
            _record_defect("Linha totalizadora de rodapé ignorada (TOTAL)", "TXT", st["footer_lines_ignored"], 0, 0)
        if st["recovered_records"] > 0:
            counters["txt_recovered_records"] += st["recovered_records"]
            defect_label = (
                "Delimitador ';' ausente entre campos adjacentes"
                if st["layout"] == "semicolon"
                else "Delimitador '|' duplicado (coluna vazia extra)"
            )
            _record_defect(defect_label, "TXT", st["recovered_records"], st["recovered_records"], 0)
        if st["unrecoverable_records"] > 0:
            counters["txt_unrecoverable_records"] += st["unrecoverable_records"]
            defect_label = (
                "Registro CNAB largura fixa truncado (< 103 caracteres)"
                if st["layout"] == "fixed_103"
                else "Linha TXT com estrutura de colunas irrecuperável"
            )
            _record_defect(defect_label, "TXT", st["unrecoverable_records"], 0, st["unrecoverable_records"])
        for r in recs:
            _process_raw_item(r)
        all_quarantines.extend(quars)

    # --- 3. Ingestão Excel ---
    xls_dir = data_dir / "comprovantes" / "excel"
    for xls_file in sorted(xls_dir.glob("*.xlsx")):
        file_counts["excel"] += 1
        recs, quars, st = parse_excel_file(xls_file)
        counters["excel_data_sheets"] += st["data_sheets"]
        if st["aux_sheets_ignored"] > 0:
            counters["excel_aux_sheets"] += st["aux_sheets_ignored"]
            _record_defect("Aba auxiliar de apoio ignorada ('aux')", "EXCEL", st["aux_sheets_ignored"], 0, 0)
        if st["shifted_header_sheets"] > 0:
            counters["excel_shifted_headers"] += st["shifted_header_sheets"]
            _record_defect("Cabeçalho deslocado (linhas de título acima da tabela)", "EXCEL", st["shifted_header_sheets"], st["shifted_header_sheets"], 0)
        if st["footer_rows_ignored"] > 0:
            counters["footer_lines_ignored"] += st["footer_rows_ignored"]
            _record_defect("Linha totalizadora de rodapé ignorada (TOTAL)", "EXCEL", st["footer_rows_ignored"], 0, 0)
        for r in recs:
            _process_raw_item(r)
        all_quarantines.extend(quars)

    # --- 4. Deduplicação e Resolução de Múltiplas Vias por Protocolo (Regra 3) ---
    by_proto: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rec in all_normalized:
        if rec["protocolo"]:
            by_proto[rec["protocolo"]].append(rec)

    for proto, group in by_proto.items():
        if len(group) == 1:
            continue
        vias_present = {g["via"] for g in group}
        has_multi_vias = len(vias_present) > 1
        if has_multi_vias:
            counters["protocols_with_multiple_vias"] += 1
            _record_defect("Múltiplas vias do mesmo pagamento (1ª e 2ª via)", "MULTI-ORIGEM", len(group) - 1, len(group) - 1, 0)

        # Ordena: utilizável primeiro, maior via (2ª via vence 1ª via), centro de custo presente, menor penalidade de flags
        group_sorted = sorted(
            group,
            key=lambda x: (
                1 if x["is_usable"] else 0,
                x["via"],
                1 if (x["data_pagamento"] and x["data_pagamento"].startswith("2026-")) else 0,
                1 if x["centro_custo_original"] else 0,
                0 if x["was_recovered"] else 1,
            ),
            reverse=True,
        )
        winner = group_sorted[0]
        winner["is_canonical_version"] = True
        winner["has_multiple_vias"] = has_multi_vias
        winner["is_duplicate_copy"] = False

        for other in group_sorted[1:]:
            other["is_canonical_version"] = False
            other["has_multiple_vias"] = has_multi_vias
            if other["via"] == winner["via"]:
                other["is_duplicate_copy"] = True
                counters["duplicate_same_via_records"] += 1
                _record_defect("Cópia duplicada da mesma via de pagamento", other["origem_tipo"].upper(), 1, 1, 0)
            else:
                counters["superseded_via1_records"] += 1

    # Prepara registros de quarentena sanitizados
    quarantine_rows = []
    seen_q_hashes = set()
    for q in all_quarantines:
        qh = _make_source_hash(
            q["origem_tipo"], q["arquivo_origem"], q.get("aba_origem"), q.get("linha_origem"), q["defeito_tipo"]
        )
        if qh in seen_q_hashes:
            continue
        seen_q_hashes.add(qh)
        quarantine_rows.append({
            "source_hash": qh,
            "origem_tipo": q["origem_tipo"],
            "arquivo_origem": q["arquivo_origem"],
            "aba_origem": q.get("aba_origem"),
            "linha_origem": q.get("linha_origem"),
            "defeito_tipo": q["defeito_tipo"],
            "detalhe": q["detalhe"],
            "conteudo_sanitizado": scrub_sensitive_financial_text(q.get("raw_preview") or ""),
        })

    # Constrói tabela consolidada de métricas de qualidade
    treatments_map = {
        "XML com erro estrutural (tags abertas, '&' literal ou truncamento EOF)": (
            "Recuperação controlada bloco a bloco (<pagamento>/<Registro>), escape de '&' literal, fechamento de tags folha e quarentena de blocos truncados sem inventar dados.",
            "alta",
        ),
        "Arquivo em codificação CP1252 (convertido para UTF-8)": (
            "Detecção automática de fallback UTF-8 -> CP1252 e normalização integral para UTF-8.",
            "baixa",
        ),
        "Delimitador ';' ausente entre campos adjacentes": (
            " Separação determinística por fronteira léxica inequívoca (data/valor, valor/razão social, razão social/CNPJ).",
            "media",
        ),
        "Delimitador '|' duplicado (coluna vazia extra)": (
            "Remoção controlada da coluna vazia adjacente ao delimitador duplicado validando posição do protocolo.",
            "media",
        ),
        "Registro CNAB largura fixa truncado (< 103 caracteres)": (
            "Segregação em quarentena (quarantine_records) sem fabricar protocolo, forma ou via ausentes.",
            "alta",
        ),
        "Aba auxiliar de apoio ignorada ('aux')": (
            "Identificação estrutural de abas auxiliares de de-para sem colunas de pagamento.",
            "baixa",
        ),
        "Cabeçalho deslocado (linhas de título acima da tabela)": (
            "Varredura dinâmica das primeiras 10 linhas e mapeamento semântico das 9 colunas independente da ordem.",
            "baixa",
        ),
        "Linha totalizadora de rodapé ignorada (TOTAL)": (
            "Filtro de linhas de somatório/rodapé (TOTAL) para evitar falsos registros inválidos.",
            "baixa",
        ),
        "Protocolo de pagamento ausente": (
            "Sinalização em quality_flags; registro mantido para rastreabilidade sem protocolo fabricado.",
            "alta",
        ),
        "Protocolo fora do padrão canônico": (
            "Padronização para o formato PAG-AAAA-NNNNNN.",
            "baixa",
        ),
        "Protocolo inválido": (
            "Sinalização de protocolo inválido sem geração artificial de código.",
            "alta",
        ),
        "Data inválida ou ausente": (
            "Marcação de registro como não utilizável para envio automático (fail-closed).",
            "alta",
        ),
        "Data fora do exercício 2026 (ano inconsistente)": (
            "Data preservada com flag 'data_fora_periodo_2026' para auditoria e análise de risco.",
            "media",
        ),
        "Formato de data não convencional normalizado": (
            "Conversão determinística para ISO-8601 (YYYY-MM-DD).",
            "baixa",
        ),
        "Valor monetário inválido, zerado ou negativo": (
            "Marcação como não utilizável (is_usable=False) impedindo associação financeira insegura.",
            "alta",
        ),
        "CNPJ ausente ou incompleto (recuperado via cadastro)": (
            "Vinculação exata pela razão social normalizada no cadastro de fornecedores.",
            "media",
        ),
        "CNPJ ausente ou inválido sem correspondência": (
            "Sinalização de inconsistência cadastral na camada de risco.",
            "alta",
        ),
        "Divergência de grafia/truncamento em nome de fornecedor": (
            "Vinculação via CNPJ/prefixo de 40 caracteres preservando favorecido_original e fornecedor_canonico.",
            "baixa",
        ),
        "Fornecedor não reconhecido no cadastro mestre": (
            "Marcação fornecedor_reconhecido=False e bloqueio de inferência de centro de custo padrão.",
            "alta",
        ),
        "Centro de custo ausente (preenchido via fornecedor padrão)": (
            "Aplicação determinística da Regra 2 utilizando centro_custo_padrao comprovado no cadastro.",
            "media",
        ),
        "Centro de custo ausente sem fornecedor cadastrado": (
            "Mantido nulo; qualquer solicitação associada é escalada ao Financeiro (fail-closed).",
            "alta",
        ),
        "Centro de custo inexistente (substituído pelo padrão do fornecedor)": (
            "Substituição auditada pelo centro_custo_padrao do fornecedor.",
            "media",
        ),
        "Centro de custo inexistente sem fallback": (
            "Escalonamento obrigatório ao Financeiro.",
            "alta",
        ),
        "Múltiplas vias do mesmo pagamento (1ª e 2ª via)": (
            "Agrupamento por protocolo e seleção automática da versão mais recente (2ª via) conforme Regra 3.",
            "baixa",
        ),
        "Cópia duplicada da mesma via de pagamento": (
            "Deduplicação lógica por protocolo e via (is_duplicate_copy=True), mantendo rastreabilidade de todas as origens.",
            "media",
        ),
    }

    quality_metric_rows = []
    for (defeito, origem), cdict in sorted(origin_defect_counts.items()):
        trat, sev = treatments_map.get(defeito, ("Sinalizado e auditado na camada de qualidade.", "media"))
        quality_metric_rows.append({
            "defeito": defeito,
            "origem": origem,
            "quantidade": int(cdict["quantidade"]),
            "tratamento": trat.strip(),
            "recuperados": int(cdict["recuperados"]),
            "nao_recuperados": int(cdict["nao_recuperados"]),
            "severidade": sev,
        })

    # --- 5. Persistência Idempotente em Lote no Banco ---
    with SessionLocal() as db:
        ensure_audit_append_only_triggers(db)
        if force_rebuild:
            db.execute(delete(DataQualityMetric))
            db.execute(delete(QuarantineRecord))
            db.execute(delete(PaymentRecord))
            db.execute(delete(RegisteredRequester).where(RegisteredRequester.is_demo_only == False))  # noqa: E712
            db.execute(delete(Supplier))
            db.execute(delete(CostCenter))
            db.commit()

            db.execute(
                insert(CostCenter),
                [
                    {
                        "codigo": cc.codigo,
                        "descricao": cc.descricao,
                        "area_dona": cc.area_dona,
                        "restrito": cc.restrito,
                        "regra_restricao": cc.regra_restricao,
                    }
                    for cc in catalog.cost_centers.values()
                ],
            )
            db.execute(
                insert(Supplier),
                [
                    {
                        "razao_social": s.razao_social,
                        "nome_normalizado": s.nome_normalizado,
                        "cnpj": s.cnpj,
                        "centro_custo_padrao": s.centro_custo_padrao,
                    }
                    for s in catalog.suppliers_list
                ],
            )
            db.execute(
                insert(RegisteredRequester),
                [
                    {
                        "nome": r.nome,
                        "nome_normalizado": r.nome_normalizado,
                        "email": r.email,
                        "area": r.area,
                        "id_slack": r.id_slack,
                        "is_demo_only": False,
                    }
                    for r in catalog.requesters_by_email.values()
                ],
            )
            db.commit()

            # Inserção em lotes de 5.000 registros para baixa pegada de memória/transação
            batch_size = 5000
            for i in range(0, len(all_normalized), batch_size):
                db.execute(insert(PaymentRecord), all_normalized[i : i + batch_size])
            if quarantine_rows:
                db.execute(insert(QuarantineRecord), quarantine_rows)
            if quality_metric_rows:
                db.execute(insert(DataQualityMetric), quality_metric_rows)
            db.commit()

    elapsed = round(time.perf_counter() - t0, 2)
    total_canonical_usable = sum(
        1 for r in all_normalized if r["is_canonical_version"] and r["is_usable"]
    )
    total_usable = sum(1 for r in all_normalized if r["is_usable"])
    total_quarantined = len(quarantine_rows)
    total_records_encountered = len(all_normalized) + total_quarantined

    summary = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_seconds": elapsed,
        "files_analyzed": {
            "xml": file_counts["xml"],
            "txt": file_counts["txt"],
            "excel": file_counts["excel"],
            "total_comprovantes_files": sum(file_counts.values()),
        },
        "reference_counts": {
            "cost_centers": len(catalog.cost_centers),
            "suppliers": len(catalog.suppliers_list),
            "requesters": len(catalog.requesters_by_email),
        },
        "record_counts": {
            "total_records_encountered": total_records_encountered,
            "normalized_records_persisted": len(all_normalized),
            "valid_usable_records": total_usable,
            "invalid_or_unusable_normalized": len(all_normalized) - total_usable,
            "quarantined_unrecoverable_records": total_quarantined,
            "canonical_unique_payments": total_canonical_usable,
            "duplicate_same_via_records": int(counters["duplicate_same_via_records"]),
            "superseded_via1_records": int(counters["superseded_via1_records"]),
            "protocols_with_multiple_vias": int(counters["protocols_with_multiple_vias"]),
            "xml_broken_files": int(counters["xml_broken_files"]),
            "xml_recovered_records": int(counters["xml_recovered_records"]),
            "xml_unrecoverable_records": int(counters["xml_unrecoverable_records"]),
            "txt_recovered_records": int(counters["txt_recovered_records"]),
            "txt_unrecoverable_records": int(counters["txt_unrecoverable_records"]),
            "encoding_cp1252_files": int(counters["encoding_issue_files"]),
            "excel_data_sheets": int(counters["excel_data_sheets"]),
            "excel_aux_sheets_ignored": int(counters["excel_aux_sheets"]),
            "excel_shifted_header_sheets": int(counters["excel_shifted_headers"]),
            "footer_lines_ignored": int(counters["footer_lines_ignored"]),
            "missing_protocol": int(counters["missing_protocol"]),
            "missing_cost_center": int(counters["missing_cost_center"]),
            "invalid_date": int(counters["invalid_date"]),
            "out_of_range_date": int(counters["out_of_range_date"]),
            "invalid_amount": int(counters["invalid_amount"]),
            "unrecognized_supplier": int(counters["unrecognized_supplier"]),
            "supplier_spelling_normalized": int(counters["supplier_spelling_normalized"]),
        },
        "defects_table": quality_metric_rows,
    }

    _write_quality_reports(summary)
    return summary


def _write_quality_reports(summary: Dict[str, Any]) -> None:
    reports_dir = ROOT_DIR / "reports"
    docs_dir = ROOT_DIR / "docs"
    reports_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    (reports_dir / "data_quality_report.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    fc = summary["files_analyzed"]
    rc = summary["record_counts"]
    ref = summary["reference_counts"]

    md_lines = [
        "# Relatório de Qualidade dos Dados — OTTO AI",
        "",
        "> **Nota:** Todos os indicadores abaixo foram medidos dinamicamente durante o processamento real da base `base_candidato`.",
        "",
        "## 1. Resumo de Volume e Origens Analisadas",
        "",
        "| Indicador | Valor Medido |",
        "|---|---:|",
        f"| Arquivos XML analisados | {fc['xml']} |",
        f"| Arquivos TXT analisados | {fc['txt']} |",
        f"| Arquivos Excel (`.xlsx`) analisados | {fc['excel']} |",
        f"| **Total de arquivos de comprovantes** | **{fc['total_comprovantes_files']}** |",
        f"| Abas de dados Excel processadas | {rc['excel_data_sheets']} |",
        f"| Abas auxiliares Excel ignoradas (`aux`) | {rc['excel_aux_sheets_ignored']} |",
        f"| Centros de custo cadastrados | {ref['cost_centers']} |",
        f"| Fornecedores cadastrados | {ref['suppliers']} |",
        f"| Solicitantes cadastrados | {ref['requesters']} |",
        f"| **Total de registros de pagamento encontrados** | **{rc['total_records_encountered']:,}** |".replace(",", "."),
        f"| Registros normalizados persistidos | {rc['normalized_records_persisted']:,} |".replace(",", "."),
        f"| Registros válidos e utilizáveis | {rc['valid_usable_records']:,} |".replace(",", "."),
        f"| Registros normalizados com dados críticos inválidos/incompletos | {rc['invalid_or_unusable_normalized']:,} |".replace(",", "."),
        f"| Registros irrecuperáveis segregados em quarentena | {rc['quarantined_unrecoverable_records']:,} |".replace(",", "."),
        f"| Pagamentos únicos canônicos (após deduplicação e resolução de 2ª via) | {rc['canonical_unique_payments']:,} |".replace(",", "."),
        f"| Cópias duplicadas da mesma via identificadas | {rc['duplicate_same_via_records']:,} |".replace(",", "."),
        f"| Primeiras vias substituídas por 2ª via mais recente | {rc['superseded_via1_records']:,} |".replace(",", "."),
        "",
        "## 2. Tabela Consolidada de Defeitos, Tratamentos e Recuperação",
        "",
        "| Defeito Identificado | Origem | Quantidade | Tratamento Aplicado | Recuperados | Não Recuperados |",
        "|---|---|---:|---|---:|---:|",
    ]
    for row in summary["defects_table"]:
        md_lines.append(
            f"| {row['defeito']} | {row['origem']} | {row['quantidade']} | {row['tratamento']} | {row['recuperados']} | {row['nao_recuperados']} |"
        )

    md_content = "\n".join(md_lines) + "\n"
    (reports_dir / "data_quality_report.md").write_text(md_content, encoding="utf-8")
    (docs_dir / "data_quality.md").write_text(md_content, encoding="utf-8")


if __name__ == "__main__":
    res = run_ingestion_pipeline()
    print(json.dumps({k: v for k, v in res.items() if k != "defects_table"}, indent=2, ensure_ascii=False))
    print(f"Total defect rows: {len(res['defects_table'])}")
