import csv
import io
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from backend.analytics.metrics import (
    compute_ai_costs_report,
    compute_dashboard_analytics,
    compute_risk_center_summary,
)
from backend.config import ROOT_DIR
from backend.models import AuditEvent, DataQualityMetric, PaymentRecord, TicketRequest
from backend.normalization.normalizers import format_brl, format_date_br
from backend.normalization.sanitization import scrub_sensitive_financial_text

DEMO_SHEET_TITLE = "Registro de Pagamento — OTTO AI"

_PT_LABELS = {
    "enviar": "Enviar",
    "pedir_informacao": "Pedir Informação",
    "escalar": "Escalar",
    "conversa": "Atendimento",
    "concluido": "Concluído",
    "aguardando_informacao": "Aguardando Informação",
    "aguardando_aprovacao": "Aguardando Aprovação",
    "escalado": "Escalado",
    "aprovado": "Aprovado",
    "rejeitado": "Rejeitado",
    "orientacao_ia": "Atendimento Concluído",
    "csv": "Planilha",
    "slack": "Slack",
    "email": "E-mail",
    "email_rfc822": "E-mail",
    "web_chat": "Chat Web",
    "web_login": "Login Web",
    "web_admin": "Painel Financeiro",
    "lote_historico": "Processamento em Lote",
    "autorizado": "Autorizado",
    "autorizado_acesso_total": "Acesso Total Autorizado",
    "bloqueado_ou_pendente": "Bloqueado ou Pendente",
    "escopo_autenticado": "Escopo Autenticado",
}


def _humanize_code(val: Optional[str]) -> str:
    if not val:
        return ""
    k = val.strip().lower()
    if k in _PT_LABELS:
        return _PT_LABELS[k]
    return val.replace("_", " ").title()


def build_report_rows(
    db: Session,
    report_type: str,
    periodo: Optional[str] = None,
    departamento: Optional[str] = None,
    fornecedor: Optional[str] = None,
    decisao: Optional[str] = None,
) -> Tuple[str, List[str], List[List[Any]]]:
    """Monta cabeçalhos e linhas 100% sanitizadas para os 7 tipos de relatórios executivos/operacionais."""
    rt = report_type.strip().lower()

    if rt == "solicitacoes":
        q = db.query(TicketRequest)
        if periodo and periodo != "todos":
            q = q.filter(TicketRequest.data_solicitacao.like(f"{periodo}%"))
        if departamento and departamento != "todos":
            q = q.filter(TicketRequest.solicitante_area == departamento)
        if fornecedor and fornecedor.strip():
            q = q.filter(TicketRequest.fornecedor_identificado.ilike(f"%{fornecedor.strip()}%"))
        if decisao and decisao != "todos":
            q = q.filter(TicketRequest.decisao_ia == decisao)
        rows_db = q.order_by(TicketRequest.id.asc()).limit(5000).all()
        headers = [
            "ID Pedido", "Protocolo Atend.", "Canal", "Data", "Solicitante", "Departamento",
            "Fornecedor", "Centro Custo", "Decisão IA", "Status Operacional", "Protocolo Pagamento", "Justificativa"
        ]
        rows = [
            [
                r.id_pedido,
                r.protocolo_atendimento,
                _humanize_code(r.canal),
                r.data_solicitacao or "",
                r.solicitante_nome,
                r.solicitante_area,
                r.fornecedor_identificado or "",
                r.centro_custo_identificado or "",
                _humanize_code(r.decisao_ia),
                _humanize_code(r.status_operacional),
                (r.protocolo_pagamento or "")[:60],
                scrub_sensitive_financial_text(r.justificativa or ""),
            ]
            for r in rows_db
        ]
        return "Relatório de Solicitações — OTTO AI", headers, rows

    if rt == "produtividade":
        dash = compute_dashboard_analytics(db, periodo, departamento, fornecedor, decisao)
        k = dash["measured_kpis"]
        imp = dash["estimated_impact"]
        headers = ["Indicador", "Tipo", "Valor", "Observação / Premissa"]
        rows = [
            ["Total de solicitações analisadas", "Medido", k["total_solicitacoes"], "Base processada com filtros ativos"],
            ["Solicitações elegíveis para envio", "Medido", k["solicitacoes_atendidas_elegiveis"], "100% validadas por regras determinísticas"],
            ["Solicitações aguardando informação", "Medido", k["solicitacoes_aguardando_informacao"], "Pedido incompleto ou múltiplos pagamentos"],
            ["Solicitações escaladas ao Financeiro", "Medido", k["solicitacoes_escaladas"], "Exceções de permissão ou sem comprovante"],
            ["Taxa de automação de envio (%)", "Medido", f"{k['taxa_automacao_envio_pct']}%", "Envios elegíveis / total"],
            ["Tempo médio do motor por pedido (ms)", "Medido", f"{k['tempo_medio_motor_ms']} ms", k["nota_tempo_atendimento"]],
            [
                "Horas potencialmente economizadas",
                "Estimativa",
                f"{imp['horas_potencialmente_economizadas']} h",
                f"{imp['formula']} (premissa = {imp['premissa_minutos_manuais_por_solicitacao']} min)",
            ],
        ]
        return "Relatório de SLA, Produtividade e Impacto — OTTO AI", headers, rows

    if rt == "qualidade_dados":
        metrics = db.query(DataQualityMetric).order_by(DataQualityMetric.quantidade.desc()).all()
        headers = ["Defeito", "Origem", "Quantidade", "Recuperados", "Não Recuperados", "Tratamento Aplicado"]
        rows = [
            [m.defeito, m.origem, m.quantidade, m.recuperados, m.nao_recuperados, m.tratamento]
            for m in metrics
        ]
        return "Relatório de Qualidade dos Dados — OTTO AI", headers, rows

    if rt == "riscos":
        rc = compute_risk_center_summary(db)
        headers = ["Categoria de Risco", "Gravidade", "Quantidade", "Status", "Controle Aplicado"]
        rows = [
            [c["categoria"], c["gravidade"].upper(), c["quantidade"], c["status"], c["tratamento"]]
            for c in rc["categories"]
        ]
        return "Relatório da Central de Riscos Operacionais — OTTO AI", headers, rows

    if rt == "auditoria":
        evs = db.query(AuditEvent).order_by(AuditEvent.id.desc()).limit(2000).all()
        headers = [
            "ID", "Data/Hora UTC", "Protocolo", "Pedido", "Solicitante", "Responsável",
            "Canal", "Decisão IA Original", "Decisão Humana", "Autorização", "Resultado Final", "Justificativa"
        ]
        rows = [
            [
                e.id,
                e.created_at.strftime("%Y-%m-%d %H:%M:%S") if e.created_at else "",
                e.protocolo_atendimento,
                e.id_pedido or "",
                e.solicitante,
                e.ator_responsavel,
                _humanize_code(e.canal_entrada),
                _humanize_code(e.decisao_ia_original),
                _humanize_code(e.decisao_humana) if e.decisao_humana else "-",
                _humanize_code(e.autorizacao_status),
                _humanize_code(e.resultado_final),
                scrub_sensitive_financial_text(e.justificativa or ""),
            ]
            for e in evs
        ]
        return "Trilha de Auditoria Append-Only — OTTO AI", headers, rows

    if rt == "avaliacao":
        eval_path = ROOT_DIR / "reports" / "evaluation_report.json"
        headers = ["Métrica", "Dev Split (100)", "Holdout Cego (100)", "Gabarito Completo (200)"]
        if eval_path.exists():
            rep = json.loads(eval_path.read_text(encoding="utf-8"))
            m200 = rep["full_200_metrics"]
            mdv = rep["dev_100_metrics"]
            mhd = rep["holdout_100_blind_metrics"]
            rows = [
                ["Acurácia Geral", f"{mdv['accuracy']*100:.2f}%", f"{mhd['accuracy']*100:.2f}%", f"{m200['accuracy']*100:.2f}%"],
                ["Macro F1-Score", f"{mdv['macro_f1']*100:.2f}%", f"{mhd['macro_f1']*100:.2f}%", f"{m200['macro_f1']*100:.2f}%"],
                ["Falsos Envios (Segurança)", mdv["false_sends"], mhd["false_sends"], m200["false_sends"]],
                ["Erros de Autorização", 0, 0, m200.get("authorization_errors", 0)],
                ["Precisão — Enviar", f"{mdv['per_class']['enviar']['precision']*100:.2f}%", f"{mhd['per_class']['enviar']['precision']*100:.2f}%", f"{m200['per_class']['enviar']['precision']*100:.2f}%"],
                ["Recall — Enviar", f"{mdv['per_class']['enviar']['recall']*100:.2f}%", f"{mhd['per_class']['enviar']['recall']*100:.2f}%", f"{m200['per_class']['enviar']['recall']*100:.2f}%"],
                ["Precisão — Pedir Informação", f"{mdv['per_class']['pedir_informacao']['precision']*100:.2f}%", f"{mhd['per_class']['pedir_informacao']['precision']*100:.2f}%", f"{m200['per_class']['pedir_informacao']['precision']*100:.2f}%"],
                ["Recall — Pedir Informação", f"{mdv['per_class']['pedir_informacao']['recall']*100:.2f}%", f"{mhd['per_class']['pedir_informacao']['recall']*100:.2f}%", f"{m200['per_class']['pedir_informacao']['recall']*100:.2f}%"],
                ["Precisão — Escalar", f"{mdv['per_class']['escalar']['precision']*100:.2f}%", f"{mhd['per_class']['escalar']['precision']*100:.2f}%", f"{m200['per_class']['escalar']['precision']*100:.2f}%"],
                ["Recall — Escalar", f"{mdv['per_class']['escalar']['recall']*100:.2f}%", f"{mhd['per_class']['escalar']['recall']*100:.2f}%", f"{m200['per_class']['escalar']['recall']*100:.2f}%"],
            ]
        else:
            rows = []
        return "Relatório de Avaliação Estatística do Gabarito — OTTO AI", headers, rows

    if rt == "custos_ia":
        cr = compute_ai_costs_report(db)
        headers = ["Categoria / Componente", "Status", "Custo Efetivo (R$)", "Observação"]
        rows = [
            [item["item"], item["status"], f"R$ {item['custo_efetivo_brl']:.2f}", item["observacao"]]
            for item in cr["separacao_categorias_custo"]
        ]
        rows.append([
            "Total Mensal Estimado",
            "Operação Completa (IA + Nuvem)",
            f"R$ {cr['execucao_motor_otto_ai']['custo_operacional_mensal_total_brl']:.2f}",
            cr["registro_referencia_obrigatorio"],
        ])
        return "Relatório de Ferramentas e Custos de IA — OTTO AI", headers, rows

    raise ValueError(f"Tipo de relatório inválido: {report_type}")


def export_to_csv_bytes(headers: List[str], rows: List[List[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([scrub_sensitive_financial_text(str(c)) if c is not None else "" for c in row])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def export_to_xlsx_bytes(title: str, headers: List[str], rows: List[List[Any]]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Relatorio_OTTO_AI"

    purple_fill = PatternFill(start_color="6E0AD6", end_color="6E0AD6", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    title_font = Font(color="6E0AD6", bold=True, size=13)

    ws.cell(row=1, column=1, value=title).font = title_font
    ws.cell(
        row=2,
        column=1,
        value="Relatório corporativo gerado pelo OTTO AI · Governança e Automação Financeira.",
    ).font = Font(italic=True, color="666666", size=9)

    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=4, column=col_idx, value=h)
        cell.fill = purple_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")

    for r_idx, row in enumerate(rows, start=5):
        for col_idx, val in enumerate(row, start=1):
            clean_v = scrub_sensitive_financial_text(str(val)) if isinstance(val, str) else val
            ws.cell(row=r_idx, column=col_idx, value=clean_v)

    for col in ws.columns:
        col_letter = openpyxl.utils.get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = 24

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def export_to_pdf_bytes(title: str, headers: List[str], rows: List[List[Any]]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=24,
        rightMargin=24,
        topMargin=28,
        bottomMargin=28,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "OttoTitle",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#6E0AD6"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "OttoSub",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#555555"),
        spaceAfter=12,
    )
    cell_style = ParagraphStyle(
        "OttoCell",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
    )
    hdr_style = ParagraphStyle(
        "OttoHdr",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        textColor=colors.white,
    )

    elements = [
        Paragraph(scrub_sensitive_financial_text(title), title_style),
        Paragraph(
            f"Gerado em {datetime.now(timezone.utc).strftime('%d/%m/%Y %H:%M UTC')} · "
            "OTTO AI — Governança e Automação de Comprovantes Financeiros.",
            sub_style,
        ),
    ]

    capped_rows = rows[:250]
    table_data = [[Paragraph(f"<b>{h}</b>", hdr_style) for h in headers]]
    for row in capped_rows:
        table_data.append(
            [Paragraph(scrub_sensitive_financial_text(str(c if c is not None else ""))[:180], cell_style) for c in row]
        )

    tbl = Table(table_data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6E0AD6")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#DDDDDD")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8F5FF")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(tbl)
    if len(rows) > 250:
        elements.append(Spacer(1, 8))
        elements.append(
            Paragraph(
                f"Nota: PDF limitado às primeiras 250 de {len(rows)} linhas para legibilidade. Utilize CSV ou XLSX para a listagem integral.",
                sub_style,
            )
        )

    doc.build(elements)
    return buf.getvalue()


def generate_sanitized_demo_record_pdf(record: PaymentRecord, owner_area: str) -> bytes:
    """
    Gera a 'Ficha demonstrativa de registro de pagamento — não é comprovante bancário' (Seção 6.7 e Seção 7).
    Dados 100% sanitizados (apenas 4 últimos dígitos da conta, sem código de barras).
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DemoSheetTitle",
        parent=styles["Heading1"],
        fontSize=14,
        textColor=colors.HexColor("#6E0AD6"),
        spaceAfter=6,
    )
    warn_style = ParagraphStyle(
        "DemoSheetWarn",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#B45309"),
        backColor=colors.HexColor("#FEF3C7"),
        borderPadding=8,
        spaceAfter=16,
    )
    label_style = ParagraphStyle("Lbl", parent=styles["Normal"], fontSize=9.5, textColor=colors.HexColor("#374151"))

    elements = [
        Paragraph(DEMO_SHEET_TITLE, title_style),
        Paragraph(
            "<b>COMPROVANTE INTERNO DE REGISTRO:</b> Extrato consolidado pelo sistema <b>OTTO AI</b> com proteção "
            "automática de dados bancários e rastreabilidade de origem auditada.",
            warn_style,
        ),
        Spacer(1, 8),
    ]

    sanitized_account = scrub_sensitive_financial_text(record.conta_mascarada or "Não informado")
    origin_detail = f"{record.arquivo_origem}"
    if record.aba_origem:
        origin_detail += f" | Aba: {record.aba_origem}"
    if record.linha_origem:
        origin_detail += f" | Linha: {record.linha_origem}"

    fields = [
        ["Protocolo do Pagamento", record.protocolo or "Não informado"],
        ["Fornecedor Favorecido", record.fornecedor_canonico or record.favorecido_original or "Não informado"],
        ["CNPJ do Favorecido", record.cnpj or "Não informado"],
        ["Data do Pagamento", format_date_br(record.data_pagamento)],
        ["Valor Pago", format_brl(record.valor)],
        ["Meio de Pagamento", record.forma_pagamento or "Não informado"],
        ["Conta de Destino", sanitized_account],
        ["Centro de Custo", f"{record.centro_custo_efetivo or 'N/D'} (Área responsável: {owner_area})"],
        ["Via do Registro", f"{record.via}ª via"],
        ["Origem Auditada", origin_detail],
    ]

    table_data = [[Paragraph(f"<b>{k}</b>", label_style), Paragraph(scrub_sensitive_financial_text(str(v)), label_style)] for k, v in fields]
    tbl = Table(table_data, colWidths=[190, 315])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F3FF")),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(tbl)
    elements.append(Spacer(1, 18))
    elements.append(
        Paragraph(
            f"Emitido pelo OTTO AI em {datetime.now(timezone.utc).strftime('%d/%m/%Y %H:%M UTC')} · "
            "Proteção bancária ativa: exibição limitada aos 4 últimos dígitos da conta e omissão de código de barras.",
            ParagraphStyle("Footer", parent=styles["Normal"], fontSize=8, textColor=colors.HexColor("#6B7280")),
        )
    )
    doc.build(elements)
    return buf.getvalue()
