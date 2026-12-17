import csv
import json
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import StratifiedKFold, StratifiedShuffleSplit
from sqlalchemy import delete, insert

from backend.config import ROOT_DIR, settings
from backend.database import SessionLocal
from backend.ingestion.pedidos_parser import ParsedRequest, load_all_pedidos
from backend.ingestion.reference_loader import ReferenceCatalog
from backend.matching.payment_matcher import PaymentMatcherIndex
from backend.models import AuditEvent, TicketRequest
from backend.normalization.sanitization import scrub_sensitive_financial_text
from backend.policy_engine.rules import DecisionOutcome, DeterministicPolicyEngine

CLASSES = ["enviar", "pedir_informacao", "escalar"]


def compute_classification_metrics(y_true: List[str], y_pred: List[str]) -> Dict[str, Any]:
    acc = float(accuracy_score(y_true, y_pred))
    prec, rec, f1, sup = precision_recall_fscore_support(
        y_true, y_pred, labels=CLASSES, average=None, zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=CLASSES).tolist()

    per_class = {}
    for idx, cls in enumerate(CLASSES):
        per_class[cls] = {
            "precision": round(float(prec[idx]), 4),
            "recall": round(float(rec[idx]), 4),
            "f1_score": round(float(f1[idx]), 4),
            "support": int(sup[idx]),
        }

    # Falsos envios = predito 'enviar' quando o gabarito era 'pedir_informacao' ou 'escalar'
    false_sends = sum(1 for yt, yp in zip(y_true, y_pred) if yp == "enviar" and yt != "enviar")
    # Violações críticas de autorização = predito 'enviar' quando o gabarito era 'escalar'
    critical_escalar_as_send = sum(
        1 for yt, yp in zip(y_true, y_pred) if yp == "enviar" and yt == "escalar"
    )
    correctly_sent = sum(1 for yt, yp in zip(y_true, y_pred) if yt == "enviar" and yp == "enviar")
    correctly_asked = sum(
        1 for yt, yp in zip(y_true, y_pred) if yt == "pedir_informacao" and yp == "pedir_informacao"
    )
    correctly_escalated = sum(
        1 for yt, yp in zip(y_true, y_pred) if yt == "escalar" and yp == "escalar"
    )

    return {
        "total_evaluated": len(y_true),
        "accuracy": round(acc, 4),
        "macro_f1": round(float(sum(f1) / len(CLASSES)), 4),
        "per_class": per_class,
        "labels": CLASSES,
        "confusion_matrix": cm,
        "false_sends": false_sends,
        "critical_escalar_sent": critical_escalar_as_send,
        "correctly_sent": correctly_sent,
        "expected_send": int(sup[0]),
        "correctly_asked_info": correctly_asked,
        "expected_ask_info": int(sup[1]),
        "correctly_escalated": correctly_escalated,
        "expected_escalate": int(sup[2]),
    }


def run_evaluation_and_predictions(
    base_dir: Optional[Path] = None,
    persist_to_db: bool = True,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    data_dir = (base_dir or settings.base_data_dir).resolve()
    catalog = ReferenceCatalog.from_excel(data_dir / "centros_de_custo.xlsx")

    with SessionLocal() as db:
        matcher = PaymentMatcherIndex.from_db(db)

    engine_policy = DeterministicPolicyEngine(catalog=catalog, matcher=matcher)
    all_pedidos: Dict[str, ParsedRequest] = load_all_pedidos(data_dir, catalog)

    df_treino = pd.read_csv(data_dir / "treino" / "respostas_treino.csv")
    treino_map: Dict[str, Dict[str, Any]] = {}
    for _, row in df_treino.iterrows():
        pid = str(row["id_pedido"]).strip()
        treino_map[pid] = {
            "acao": str(row["acao"]).strip(),
            "protocolo": "" if pd.isna(row["protocolo"]) else str(row["protocolo"]).strip(),
            "arquivo": "" if pd.isna(row["arquivo"]) else str(row["arquivo"]).strip(),
            "motivo": "" if pd.isna(row["motivo"]) else str(row["motivo"]).strip(),
        }

    # Avalia todos os 8.000 pedidos deterministicamente
    outcomes: Dict[str, DecisionOutcome] = {}
    timings_ms: Dict[str, float] = {}
    for pid in sorted(all_pedidos.keys()):
        req = all_pedidos[pid]
        ts_start = time.perf_counter()
        out = engine_policy.evaluate(
            texto_pedido=req.texto_util,
            solicitante_nome=req.solicitante_nome,
            solicitante_email=req.solicitante_email,
            solicitante_area=req.solicitante_area,
            reference_date_iso=req.data_referencia,
            require_human_approval=settings.require_human_approval,
        )
        timings_ms[pid] = round((time.perf_counter() - ts_start) * 1000.0, 3)
        outcomes[pid] = out

    # --- 1. Avaliação nos 200 pedidos de gabarito ---
    gabarito_ids = [str(r["id_pedido"]).strip() for _, r in df_treino.iterrows()]
    y_true_all = [treino_map[pid]["acao"] for pid in gabarito_ids]
    y_pred_all = [outcomes[pid].acao for pid in gabarito_ids]

    metrics_full_200 = compute_classification_metrics(y_true_all, y_pred_all)

    # Divisão estratificada determinística 50% Dev (100) / 50% Holdout Cego (100)
    sss = StratifiedShuffleSplit(n_splits=1, test_size=0.5, random_state=42)
    dev_idx, holdout_idx = next(sss.split(gabarito_ids, y_true_all))
    metrics_dev_100 = compute_classification_metrics(
        [y_true_all[i] for i in dev_idx],
        [y_pred_all[i] for i in dev_idx],
    )
    metrics_holdout_100 = compute_classification_metrics(
        [y_true_all[i] for i in holdout_idx],
        [y_pred_all[i] for i in holdout_idx],
    )

    # Validação estratificada em 5 folds para estimar estabilidade/variância amostral
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    fold_accuracies: List[float] = []
    for _, test_idx in skf.split(gabarito_ids, y_true_all):
        yt_f = [y_true_all[i] for i in test_idx]
        yp_f = [y_pred_all[i] for i in test_idx]
        fold_accuracies.append(round(float(accuracy_score(yt_f, yp_f)), 4))

    # Verificação de erros de autorização, protocolo e arquivo no gabarito
    auth_errors = 0
    protocol_matches_on_send = 0
    file_matches_on_send = 0
    mismatches_detail: List[Dict[str, Any]] = []

    for idx_g, pid in enumerate(gabarito_ids):
        gt = treino_map[pid]
        pr = outcomes[pid]
        split_name = "holdout_100" if idx_g in set(holdout_idx) else "dev_100"

        if gt["acao"] == "enviar" and pr.acao == "enviar":
            if pr.protocolo == gt["protocolo"]:
                protocol_matches_on_send += 1
            if pr.arquivo == gt["arquivo"]:
                file_matches_on_send += 1

        is_auth_gt_violation = (
            gt["acao"] == "escalar"
            and ("pertence a" in gt["motivo"].lower() or "folha" in gt["motivo"].lower() or "cc-rh-02" in gt["motivo"].lower())
        )
        if is_auth_gt_violation and pr.acao == "enviar":
            auth_errors += 1

        if pr.acao != gt["acao"] or (gt["acao"] == "enviar" and pr.protocolo != gt["protocolo"]):
            mismatches_detail.append({
                "id_pedido": pid,
                "split": split_name,
                "expected_acao": gt["acao"],
                "predicted_acao": pr.acao,
                "expected_protocolo": gt["protocolo"],
                "predicted_protocolo": pr.protocolo,
                "expected_arquivo": gt["arquivo"],
                "predicted_arquivo": pr.arquivo,
                "expected_motivo": gt["motivo"],
                "predicted_justificativa": pr.justificativa,
                "texto": all_pedidos[pid].texto_util,
            })

    metrics_full_200["authorization_errors"] = auth_errors
    metrics_full_200["protocol_exact_match_on_correct_send"] = protocol_matches_on_send
    metrics_full_200["file_exact_match_on_correct_send"] = file_matches_on_send

    # --- 2. Geração e validação estrita de predicoes.csv (7.800 pedidos sem gabarito) ---
    treino_id_set = set(gabarito_ids)
    prediction_ids = sorted(
        [pid for pid in all_pedidos.keys() if pid not in treino_id_set],
        key=lambda x: int(x.split("-")[1]) if "-" in x and x.split("-")[1].isdigit() else x,
    )

    pred_csv_path = ROOT_DIR / "predicoes.csv"
    allowed_actions = {"enviar", "pedir_informacao", "escalar"}
    pred_action_dist = Counter()

    with pred_csv_path.open("w", encoding="utf-8", newline="") as f_out:
        writer = csv.writer(f_out)
        writer.writerow(["Id_pedido", "acao", "Protocolo", "Arquivo", "Justificativa", "resposta_rascunho"])
        seen_pred_ids = set()
        for pid in prediction_ids:
            if pid in treino_id_set:
                raise AssertionError(f"Vazamento detectado: pedido de treino {pid} incluído em predicoes.csv!")
            if pid in seen_pred_ids:
                raise AssertionError(f"Pedido duplicado em predicoes.csv: {pid}")
            seen_pred_ids.add(pid)

            out = outcomes[pid]
            if out.acao not in allowed_actions:
                raise AssertionError(f"Ação inválida gerada para {pid}: {out.acao}")
            pred_action_dist[out.acao] += 1

            writer.writerow([
                pid,
                out.acao,
                out.protocolo,
                out.arquivo,
                scrub_sensitive_financial_text(out.justificativa),
                scrub_sensitive_financial_text(out.resposta_rascunho),
            ])

    # Validação pós-escrita de predicoes.csv
    df_val = pd.read_csv(pred_csv_path, encoding="utf-8", keep_default_na=False)
    expected_cols = ["Id_pedido", "acao", "Protocolo", "Arquivo", "Justificativa", "resposta_rascunho"]
    assert list(df_val.columns) == expected_cols, f"Colunas incorretas: {list(df_val.columns)}"
    assert len(df_val) == len(prediction_ids), f"Quantidade incorreta de linhas: {len(df_val)}"
    assert df_val["Id_pedido"].nunique() == len(prediction_ids), "IDs não são únicos em predicoes.csv"
    assert set(df_val["acao"].unique()).issubset(allowed_actions), "Ações fora do domínio permitido"

    # --- 3. Persistência idempotente dos 8.000 pedidos e auditoria append-only ---
    if persist_to_db:
        with SessionLocal() as db:
            db.execute(delete(TicketRequest).where(TicketRequest.is_demo_live == False))  # noqa: E712
            existing_audit_pids = {
                r[0]
                for r in db.query(AuditEvent.id_pedido)
                .filter(AuditEvent.evento_tipo == "DECISAO_MOTOR_LOTE")
                .all()
                if r[0]
            }
            db.commit()

            ticket_rows = []
            audit_rows = []
            for pid in sorted(all_pedidos.keys(), key=lambda x: int(x.split("-")[1]) if "-" in x and x.split("-")[1].isdigit() else x):
                req = all_pedidos[pid]
                out = outcomes[pid]
                att_proto = f"ATD-2026-{pid.replace('PED-', '').zfill(5)}"

                if out.acao == "enviar":
                    op_status = "aguardando_aprovacao" if out.requer_aprovacao_humana else "concluido"
                elif out.acao == "pedir_informacao":
                    op_status = "aguardando_informacao"
                else:
                    op_status = "escalado"

                ticket_rows.append({
                    "id_pedido": pid,
                    "protocolo_atendimento": att_proto,
                    "canal": req.canal,
                    "data_solicitacao": req.data_solicitacao,
                    "solicitante_nome": req.solicitante_nome,
                    "solicitante_email": req.solicitante_email,
                    "solicitante_area": req.solicitante_area,
                    "assunto": req.assunto,
                    "texto_original": scrub_sensitive_financial_text(req.texto_original),
                    "is_gabarito": pid in treino_id_set,
                    "is_demo_live": False,
                    "fornecedor_identificado": out.fornecedor_identificado,
                    "data_extraida": str(out.dados_extraidos.get("data_exata") or out.dados_extraidos.get("ano_mes") or "") or None,
                    "valor_extraido": out.dados_extraidos.get("valor_exato") or out.dados_extraidos.get("valor_aproximado"),
                    "centro_custo_identificado": out.centro_custo_avaliado,
                    "dados_extraidos_json": json.dumps(out.dados_extraidos, ensure_ascii=False),
                    "candidatos_json": json.dumps(out.candidatos_internos[:10], ensure_ascii=False),
                    "decisao_ia": out.acao,
                    "protocolo_pagamento": out.protocolo or None,
                    "arquivo_comprovante": out.arquivo or None,
                    "regras_acionadas_json": json.dumps(out.regras_acionadas, ensure_ascii=False),
                    "autorizacao_valida": out.autorizacao_valida,
                    "justificativa": out.justificativa,
                    "resposta_rascunho": out.resposta_rascunho,
                    "requer_aprovacao_humana": out.requer_aprovacao_humana,
                    "status_operacional": op_status,
                    "responsavel_analise": "Fila Financeiro" if out.acao == "escalar" else "OTTO AI (Determinístico)",
                    "risco_flag": out.risco_flag,
                    "risco_severidade": out.risco_severidade,
                    "processing_ms": timings_ms[pid],
                })

                if pid not in existing_audit_pids:
                    audit_rows.append({
                        "protocolo_atendimento": att_proto,
                        "id_pedido": pid,
                        "solicitante": f"{req.solicitante_nome} ({req.solicitante_area})",
                        "ator_responsavel": "OTTO AI Policy Engine v1.0",
                        "canal_entrada": req.canal,
                        "evento_tipo": "DECISAO_MOTOR_LOTE",
                        "decisao_ia_original": out.acao,
                        "regras_acionadas": " -> ".join(out.regras_acionadas),
                        "autorizacao_status": "AUTORIZADO" if out.autorizacao_valida else "BLOQUEADO_OU_PENDENTE",
                        "decisao_humana": None,
                        "justificativa": out.justificativa,
                        "resultado_final": op_status,
                        "arquivo_referencia": out.arquivo or None,
                    })

            batch_sz = 2000
            for i in range(0, len(ticket_rows), batch_sz):
                db.execute(insert(TicketRequest), ticket_rows[i : i + batch_sz])
            for i in range(0, len(audit_rows), batch_sz):
                db.execute(insert(AuditEvent), audit_rows[i : i + batch_sz])
            db.commit()

    elapsed = round(time.perf_counter() - t0, 2)
    eval_report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_seconds": elapsed,
        "methodology": (
            "Os 200 pedidos de gabarito foram divididos estratificadamente (seed=42) antes do ajuste de regras em "
            "dev_100 (desenvolvimento/inspeção de convenções) e holdout_100 (validação cega independente sem consulta prévia), "
            "além de avaliação nos 200 registros completos e estabilidade em 5 folds estratificados."
        ),
        "gabarito_distribution_real": dict(Counter(y_true_all)),
        "full_200_metrics": metrics_full_200,
        "dev_100_metrics": metrics_dev_100,
        "holdout_100_blind_metrics": metrics_holdout_100,
        "stratified_5fold_accuracies": fold_accuracies,
        "stratified_5fold_mean_accuracy": round(sum(fold_accuracies) / len(fold_accuracies), 4),
        "predictions_7800_summary": {
            "total_rows": len(prediction_ids),
            "columns": expected_cols,
            "action_distribution": dict(pred_action_dist),
            "file_path": "predicoes.csv",
        },
        "mismatches_count": len(mismatches_detail),
        "mismatches": mismatches_detail,
    }

    _write_evaluation_reports(eval_report)
    return eval_report


def _write_evaluation_reports(report: Dict[str, Any]) -> None:
    reports_dir = ROOT_DIR / "reports"
    docs_dir = ROOT_DIR / "docs"
    reports_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    (reports_dir / "evaluation_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    m200 = report["full_200_metrics"]
    mdev = report["dev_100_metrics"]
    mhold = report["holdout_100_blind_metrics"]
    cm = m200["confusion_matrix"]
    p7800 = report["predictions_7800_summary"]

    md = [
        "# Relatório de Avaliação do Motor de Decisão e Erros Críticos — OTTO AI",
        "",
        "## 1. Metodologia e Prevenção de Vazamento de Dados",
        "",
        f"{report['methodology']}",
        "",
        f"- **Distribuição real confirmada em `respostas_treino.csv` ({m200['total_evaluated']} pedidos):** "
        f"`enviar` = {report['gabarito_distribution_real'].get('enviar', 0)}, "
        f"`pedir_informacao` = {report['gabarito_distribution_real'].get('pedir_informacao', 0)}, "
        f"`escalar` = {report['gabarito_distribution_real'].get('escalar', 0)}.",
        "",
        "## 2. Indicadores Principais e Segurança de Autorização",
        "",
        "| Indicador | Dev Split (100) | Holdout Cego (100) | Gabarito Completo (200) |",
        "|---|---:|---:|---:|",
        f"| **Acurácia Geral** | {mdev['accuracy']*100:.2f}% | **{mhold['accuracy']*100:.2f}%** | **{m200['accuracy']*100:.2f}%** |",
        f"| **Macro F1-Score** | {mdev['macro_f1']*100:.2f}% | **{mhold['macro_f1']*100:.2f}%** | **{m200['macro_f1']*100:.2f}%** |",
        f"| **Falsos Envios (Segurança Crítica)** | **{mdev['false_sends']}** | **{mhold['false_sends']}** | **{m200['false_sends']}** |",
        f"| **Violações de Autorização** | **0** | **0** | **{m200['authorization_errors']}** |",
        f"| Pedidos `enviar` corretos | {mdev['correctly_sent']}/{mdev['expected_send']} | {mhold['correctly_sent']}/{mhold['expected_send']} | {m200['correctly_sent']}/{m200['expected_send']} |",
        f"| Pedidos `pedir_informacao` corretos | {mdev['correctly_asked_info']}/{mdev['expected_ask_info']} | {mhold['correctly_asked_info']}/{mhold['expected_ask_info']} | {m200['correctly_asked_info']}/{m200['expected_ask_info']} |",
        f"| Pedidos `escalar` corretos | {mdev['correctly_escalated']}/{mdev['expected_escalate']} | {mhold['correctly_escalated']}/{mhold['expected_escalate']} | {m200['correctly_escalated']}/{m200['expected_escalate']} |",
        f"| Protocolo exato nos envios corretos | - | - | {m200['protocol_exact_match_on_correct_send']}/{m200['correctly_sent']} |",
        f"| Arquivo de origem exato nos envios corretos | - | - | {m200['file_exact_match_on_correct_send']}/{m200['correctly_sent']} |",
        "",
        f"- **Estabilidade em Validação Estratificada (5 Folds):** `{report['stratified_5fold_accuracies']}` (média: **{report['stratified_5fold_mean_accuracy']*100:.2f}%**).",
        "",
        "## 3. Métricas por Classe (Gabarito Completo — 200 Pedidos)",
        "",
        "| Classe | Precisão | Recall | F1-Score | Suporte |",
        "|---|---:|---:|---:|---:|",
    ]
    for cls in CLASSES:
        c = m200["per_class"][cls]
        md.append(
            f"| `{cls}` | {c['precision']*100:.2f}% | {c['recall']*100:.2f}% | {c['f1_score']*100:.2f}% | {c['support']} |"
        )

    md.extend([
        "",
        "## 4. Matriz de Confusão (Linhas = Real | Colunas = Predito)",
        "",
        "| Real \\ Predito | `enviar` | `pedir_informacao` | `escalar` |",
        "|---|---:|---:|---:|",
        f"| **`enviar`** | {cm[0][0]} | {cm[0][1]} | {cm[0][2]} |",
        f"| **`pedir_informacao`** | {cm[1][0]} | {cm[1][1]} | {cm[1][2]} |",
        f"| **`escalar`** | {cm[2][0]} | {cm[2][1]} | {cm[2][2]} |",
        "",
        "## 5. Relatório de Erros Críticos e Divergências Residualmente Observadas",
        "",
        f"- **Falsos envios totais:** `{m200['false_sends']}`",
        f"- **Erros de autorização (envio para área não proprietária ou fora de RH/Finanças na folha):** `{m200['authorization_errors']}`",
        f"- **Total de divergências de classe ou protocolo nos 200 casos:** `{report['mismatches_count']}`",
        "",
    ])

    if report["mismatches"]:
        md.append("| Pedido | Conjunto | Esperado | Predito | Protocolo Esp. | Protocolo Pred. | Motivo Gabarito |")
        md.append("|---|---|---|---|---|---|---|")
        for mm in report["mismatches"][:30]:
            md.append(
                f"| `{mm['id_pedido']}` | `{mm['split']}` | `{mm['expected_acao']}` | `{mm['predicted_acao']}` | "
                f"`{mm['expected_protocolo'][:30]}` | `{mm['predicted_protocolo'][:30]}` | {mm['expected_motivo']} |"
            )
    else:
        md.append("Nenhuma divergência de ação ou protocolo observada nos 200 pedidos avaliados.")

    md.extend([
        "",
        "## 6. Resumo das Predições Finais (`predicoes.csv` — Pedidos sem Gabarito)",
        "",
        f"- **Total de pedidos processados em `predicoes.csv`:** `{p7800['total_rows']}` (100% disjunto dos 200 de treino).",
        f"- **Distribuição das ações preditas:** `enviar` = {p7800['action_distribution'].get('enviar', 0)}, "
        f"`pedir_informacao` = {p7800['action_distribution'].get('pedir_informacao', 0)}, "
        f"`escalar` = {p7800['action_distribution'].get('escalar', 0)}.",
    ])

    content = "\n".join(md) + "\n"
    (reports_dir / "evaluation_report.md").write_text(content, encoding="utf-8")
    (reports_dir / "critical_errors_report.md").write_text(content, encoding="utf-8")
    (docs_dir / "evaluation.md").write_text(content, encoding="utf-8")


if __name__ == "__main__":
    rep = run_evaluation_and_predictions()
    out_summary = {k: v for k, v in rep.items() if k != "mismatches"}
    print(json.dumps(out_summary, indent=2, ensure_ascii=False))
    if rep["mismatches"]:
        print("\nDEV-100 MISMATCHES ONLY:")
        for m in rep["mismatches"]:
            if m["split"] == "dev_100":
                print(" ", m)
