from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    event,
)
from backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CostCenter(Base):
    __tablename__ = "cost_centers"

    codigo = Column(String(32), primary_key=True)
    descricao = Column(String(255), nullable=False)
    area_dona = Column(String(64), nullable=False, index=True)
    restrito = Column(Boolean, nullable=False, default=False)
    regra_restricao = Column(String(128), nullable=True)


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    razao_social = Column(String(255), nullable=False)
    nome_normalizado = Column(String(255), nullable=False, index=True)
    cnpj = Column(String(32), nullable=False, unique=True, index=True)
    centro_custo_padrao = Column(String(32), ForeignKey("cost_centers.codigo"), nullable=False)


class RegisteredRequester(Base):
    __tablename__ = "registered_requesters"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nome = Column(String(255), nullable=False)
    nome_normalizado = Column(String(255), nullable=False, index=True)
    email = Column(String(255), nullable=False, unique=True, index=True)
    area = Column(String(64), nullable=False, index=True)
    id_slack = Column(String(64), nullable=True, unique=True, index=True)
    is_demo_only = Column(Boolean, nullable=False, default=False)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), nullable=False, unique=True, index=True)
    nome = Column(String(255), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, index=True)  # finance_admin | finance_analyst | requester
    department = Column(String(64), nullable=False, index=True)
    badge_label = Column(String(128), nullable=True)
    is_demo_account = Column(Boolean, nullable=False, default=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class PaymentRecord(Base):
    __tablename__ = "payment_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_hash = Column(String(64), nullable=False, unique=True, index=True)
    protocolo = Column(String(32), nullable=True, index=True)
    data_pagamento = Column(String(16), nullable=True, index=True)  # YYYY-MM-DD
    ano_mes = Column(String(7), nullable=True, index=True)          # YYYY-MM
    valor = Column(Float, nullable=True, index=True)
    favorecido_original = Column(String(255), nullable=True)
    fornecedor_canonico = Column(String(255), nullable=True)
    fornecedor_normalizado = Column(String(255), nullable=True, index=True)
    cnpj = Column(String(32), nullable=True, index=True)
    centro_custo_original = Column(String(32), nullable=True)
    centro_custo_efetivo = Column(String(32), nullable=True, index=True)
    centro_custo_herdado = Column(Boolean, nullable=False, default=False)
    forma_pagamento = Column(String(32), nullable=True)
    conta_mascarada = Column(String(64), nullable=False, default="Não informado")
    via = Column(Integer, nullable=False, default=1)

    origem_tipo = Column(String(16), nullable=False, index=True)    # xml | txt | excel
    arquivo_origem = Column(String(255), nullable=False, index=True)
    aba_origem = Column(String(64), nullable=True)
    linha_origem = Column(Integer, nullable=True)

    fornecedor_reconhecido = Column(Boolean, nullable=False, default=True)
    is_usable = Column(Boolean, nullable=False, default=True, index=True)
    is_canonical_version = Column(Boolean, nullable=False, default=True, index=True)
    has_multiple_vias = Column(Boolean, nullable=False, default=False)
    is_duplicate_copy = Column(Boolean, nullable=False, default=False)
    was_recovered = Column(Boolean, nullable=False, default=False)
    quality_flags = Column(Text, nullable=True)  # JSON list de anomalias tratadas/detectadas

    __table_args__ = (
        Index("ix_payment_lookup_forn_date", "fornecedor_normalizado", "data_pagamento"),
        Index("ix_payment_lookup_forn_month", "fornecedor_normalizado", "ano_mes"),
        Index("ix_payment_lookup_cc_month", "centro_custo_efetivo", "ano_mes"),
    )


class QuarantineRecord(Base):
    __tablename__ = "quarantine_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_hash = Column(String(64), nullable=False, unique=True)
    origem_tipo = Column(String(16), nullable=False, index=True)
    arquivo_origem = Column(String(255), nullable=False, index=True)
    aba_origem = Column(String(64), nullable=True)
    linha_origem = Column(Integer, nullable=True)
    defeito_tipo = Column(String(64), nullable=False, index=True)
    detalhe = Column(Text, nullable=False)
    conteudo_sanitizado = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class DataQualityMetric(Base):
    __tablename__ = "data_quality_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    defeito = Column(String(128), nullable=False)
    origem = Column(String(32), nullable=False)
    quantidade = Column(Integer, nullable=False, default=0)
    tratamento = Column(Text, nullable=False)
    recuperados = Column(Integer, nullable=False, default=0)
    nao_recuperados = Column(Integer, nullable=False, default=0)
    severidade = Column(String(16), nullable=False, default="media")


class TicketRequest(Base):
    __tablename__ = "ticket_requests"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_pedido = Column(String(32), nullable=False, unique=True, index=True)
    protocolo_atendimento = Column(String(32), nullable=False, unique=True, index=True)
    canal = Column(String(16), nullable=False, index=True)  # csv | slack | email | web_chat | email_live
    data_solicitacao = Column(String(32), nullable=True, index=True)
    solicitante_nome = Column(String(255), nullable=False)
    solicitante_email = Column(String(255), nullable=True, index=True)
    solicitante_area = Column(String(64), nullable=False, index=True)
    assunto = Column(String(255), nullable=True)
    texto_original = Column(Text, nullable=False)
    is_gabarito = Column(Boolean, nullable=False, default=False, index=True)
    is_demo_live = Column(Boolean, nullable=False, default=False, index=True)

    # Dados extraídos e correspondência
    fornecedor_identificado = Column(String(255), nullable=True, index=True)
    data_extraida = Column(String(32), nullable=True)
    valor_extraido = Column(Float, nullable=True)
    centro_custo_identificado = Column(String(32), nullable=True, index=True)
    dados_extraidos_json = Column(Text, nullable=True)
    candidatos_json = Column(Text, nullable=True)

    # Decisão original determinística (IMUTÁVEL após registro inicial da política)
    decisao_ia = Column(String(32), nullable=False, index=True)  # enviar | pedir_informacao | escalar
    protocolo_pagamento = Column(Text, nullable=True)
    arquivo_comprovante = Column(String(255), nullable=True)
    regras_acionadas_json = Column(Text, nullable=False)
    autorizacao_valida = Column(Boolean, nullable=False, default=False, index=True)
    justificativa = Column(Text, nullable=False)
    resposta_rascunho = Column(Text, nullable=False)

    # Camada operacional humana (separada da decisão determinística)
    requer_aprovacao_humana = Column(Boolean, nullable=False, default=False)
    status_operacional = Column(
        String(32), nullable=False, default="concluido", index=True
    )  # aguardando_aprovacao | aprovado | rejeitado | escalado | aguardando_informacao | concluido
    responsavel_analise = Column(String(255), nullable=True)
    risco_flag = Column(String(64), nullable=True, index=True)
    risco_severidade = Column(String(16), nullable=True)
    processing_ms = Column(Float, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class HumanApproval(Base):
    __tablename__ = "human_approvals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_pedido = Column(String(32), ForeignKey("ticket_requests.id_pedido"), nullable=False, index=True)
    aprovador_email = Column(String(255), nullable=False)
    aprovador_nome = Column(String(255), nullable=False)
    decisao_humana = Column(String(32), nullable=False)  # aprovado | rejeitado | escalado
    justificativa = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class AuditEvent(Base):
    """Trilha de auditoria estritamente append-only (imutável)."""
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    protocolo_atendimento = Column(String(32), nullable=False, index=True)
    id_pedido = Column(String(32), nullable=True, index=True)
    solicitante = Column(String(255), nullable=False)
    ator_responsavel = Column(String(255), nullable=False)
    canal_entrada = Column(String(32), nullable=False)
    evento_tipo = Column(String(64), nullable=False, index=True)
    decisao_ia_original = Column(String(32), nullable=True)
    regras_acionadas = Column(Text, nullable=True)
    autorizacao_status = Column(String(64), nullable=False)
    decisao_humana = Column(String(32), nullable=True)
    justificativa = Column(Text, nullable=False)
    resultado_final = Column(String(64), nullable=False)
    arquivo_referencia = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow, index=True)


@event.listens_for(AuditEvent, "before_update")
def _forbid_audit_update(mapper, connection, target):
    raise ValueError("Violação de segurança: eventos de auditoria são append-only e não podem ser alterados.")


@event.listens_for(AuditEvent, "before_delete")
def _forbid_audit_delete(mapper, connection, target):
    raise ValueError("Violação de segurança: eventos de auditoria são append-only e não podem ser excluídos.")


class PolicyVersion(Base):
    __tablename__ = "policy_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    versao = Column(String(32), nullable=False, unique=True)
    parametros_json = Column(Text, nullable=False)
    alterado_por = Column(String(255), nullable=False)
    justificativa = Column(Text, nullable=False)
    ativo = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class FeedbackEntry(Base):
    __tablename__ = "feedback_entries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_pedido = Column(String(32), ForeignKey("ticket_requests.id_pedido"), nullable=False, index=True)
    avaliacao = Column(String(32), nullable=False)  # correta | incorreta
    categoria_erro = Column(String(64), nullable=True)
    justificativa = Column(Text, nullable=False)
    sugestao_melhoria = Column(Text, nullable=True)
    autor_email = Column(String(255), nullable=False)
    status_fila = Column(String(32), nullable=False, default="em_analise")
    created_at = Column(DateTime, nullable=False, default=utcnow)


class LLMUsageLog(Base):
    __tablename__ = "llm_usage_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_pedido = Column(String(32), nullable=True, index=True)
    tarefa = Column(String(64), nullable=False)
    provedor = Column(String(32), nullable=False)
    modelo = Column(String(64), nullable=False)
    tokens_entrada = Column(Integer, nullable=False, default=0)
    tokens_saida = Column(Integer, nullable=False, default=0)
    custo_brl = Column(Float, nullable=False, default=0.0)
    cache_hit = Column(Boolean, nullable=False, default=False)
    fallback_acionado = Column(Boolean, nullable=False, default=False)
    detalhe = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
