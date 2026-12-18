import hashlib
import json
import re
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional
import jwt

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.analytics.exporter import (
    DEMO_SHEET_TITLE,
    build_report_rows,
    export_to_csv_bytes,
    export_to_pdf_bytes,
    export_to_xlsx_bytes,
    generate_sanitized_demo_record_pdf,
)
from backend.analytics.metrics import (
    compute_ai_costs_report,
    compute_dashboard_analytics,
    compute_risk_center_summary,
)
from backend.audit.service import append_audit_event
from backend.auth.security import (
    ROLE_FINANCE_ADMIN,
    ROLE_FINANCE_ANALYST,
    ROLE_REQUESTER,
    create_access_token,
    get_current_user,
    get_optional_user,
    hash_password,
    require_roles,
    seed_demo_users_if_enabled,
    verify_password,
)
from backend.config import ROOT_DIR, settings
from backend.database import Base, SessionLocal, engine, get_db
from backend.ingestion.pipeline import ensure_audit_append_only_triggers
from backend.ingestion.reference_loader import ReferenceCatalog, RequesterRef
from backend.integrations.email.service import (
    EmailImapPoller,
    SAMPLE_EMAIL_8_2_IDENTIFIED,
    SAMPLE_EMAIL_8_3_INSUFFICIENT,
    process_inbound_rfc822_email,
    send_otto_smtp_email,
)
from backend.integrations.slack.service import (
    get_slack_integration_status,
    handle_slack_app_mention_event,
)
from backend.llm.agent import otto_chat_agent
from backend.matching.payment_matcher import PaymentMatcherIndex
from backend.models import (
    AuditEvent,
    CostCenter,
    DataQualityMetric,
    FeedbackEntry,
    HumanApproval,
    PaymentRecord,
    PolicyVersion,
    QuarantineRecord,
    RegisteredRequester,
    TicketRequest,
    User,
)
from backend.normalization.normalizers import strip_accents
from backend.normalization.sanitization import scrub_sensitive_financial_text
from backend.policy_engine.rules import ALLOWED_FOLHA_AREAS, DeterministicPolicyEngine
from backend.policy_engine.simulator import PRESET_SCENARIOS, run_policy_simulation


class RuntimeState:
    catalog: Optional[ReferenceCatalog] = None
    matcher: Optional[PaymentMatcherIndex] = None
    policy_engine: Optional[DeterministicPolicyEngine] = None
    chat_sessions: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    email_poller: Optional[EmailImapPoller] = None


runtime = RuntimeState()

# Rate limiting simples por IP em janela de 60 segundos
_ip_hits: Dict[str, Deque[float]] = defaultdict(deque)
MAX_REQ_PER_MINUTE_PER_IP = 240


def reload_runtime_engine() -> None:
    cc_xlsx = settings.base_data_dir / "centros_de_custo.xlsx"
    if cc_xlsx.exists():
        runtime.catalog = ReferenceCatalog.from_excel(cc_xlsx)
    with SessionLocal() as db:
        runtime.matcher = PaymentMatcherIndex.from_db(db)
        if runtime.catalog is not None:
            runtime.policy_engine = DeterministicPolicyEngine(
                catalog=runtime.catalog, matcher=runtime.matcher
            )
        # Garante versão inicial da política operacional
        if db.query(PolicyVersion).count() == 0:
            db.add(
                PolicyVersion(
                    versao="v1.0.0",
                    parametros_json=json.dumps(
                        {
                            "require_human_approval": settings.require_human_approval,
                            "avg_manual_minutes_per_ticket": settings.avg_manual_minutes_per_ticket,
                            "cc_rh_02_allowed_areas": sorted(ALLOWED_FOLHA_AREAS),
                            "bank_account_last_digits": 4,
                            "expose_boleto_barcode": False,
                        },
                        ensure_ascii=False,
                    ),
                    alterado_por="sistema_inicializacao",
                    justificativa="Política determinística base do desafio Grupo OLX.",
                    ativo=True,
                )
            )
            db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        ensure_audit_append_only_triggers(db)
        seed_demo_users_if_enabled(db)
    reload_runtime_engine()
    runtime.email_poller = EmailImapPoller(lambda: runtime.policy_engine)
    runtime.email_poller.start()
    yield
    if runtime.email_poller:
        runtime.email_poller.stop()


app = FastAPI(
    title="OTTO AI — Agente de Governança e Comprovantes Financeiros",
    description=(
        "API central demonstrativa do case Grupo OLX (Next AI). "
        "Utiliza dados 100% fictícios e motor determinístico fail-closed."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "local"
    now = time.time()
    dq = _ip_hits[client_ip]
    while dq and now - dq[0] > 60.0:
        dq.popleft()
    if len(dq) >= MAX_REQ_PER_MINUTE_PER_IP:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Limite de requisições por minuto atingido. Aguarde alguns instantes."},
        )
    dq.append(now)

    try:
        response: Response = await call_next(request)
    except Exception:
        # Tratamento seguro sem expor stack trace interno ou caminhos do servidor
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Erro interno ao processar a operação. O incidente foi registrado com segurança."},
        )

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


# ==============================================================================
# Schemas Pydantic
# ==============================================================================


class LoginPayload(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class ChatMessagePayload(BaseModel):
    message: str = Field(..., min_length=2, max_length=2000)
    conversation_id: Optional[str] = None
    demo_requester_email: Optional[str] = None


class ApprovalPayload(BaseModel):
    decisao_humana: str = Field(..., pattern="^(aprovado|rejeitado|escalado)$")
    justificativa: str = Field(..., min_length=5, max_length=1000)


class PolicyUpdatePayload(BaseModel):
    require_human_approval: bool
    avg_manual_minutes_per_ticket: float = Field(..., gt=0.1, le=120.0)
    justificativa: str = Field(..., min_length=5, max_length=500)


class SimulationPayload(BaseModel):
    solicitante_nome: str = Field(..., min_length=2, max_length=120)
    solicitante_email: str = Field(..., min_length=3, max_length=160)
    solicitante_area: str = Field(..., min_length=2, max_length=64)
    texto: str = Field(..., min_length=3, max_length=2000)
    require_human_approval: bool = False


class FeedbackPayload(BaseModel):
    id_pedido: str = Field(..., min_length=3, max_length=32)
    avaliacao: str = Field(..., pattern="^(correta|incorreta)$")
    categoria_erro: Optional[str] = Field(default=None, max_length=64)
    justificativa: str = Field(..., min_length=4, max_length=1000)
    sugestao_melhoria: Optional[str] = Field(default=None, max_length=1000)


class EmailTestPayload(BaseModel):
    preset: Optional[str] = Field(default=None, description="8.2_identificado | 8.3_insuficiente")
    raw_rfc822: Optional[str] = None


class DemoUserCreatePayload(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    nome: str = Field(..., min_length=2, max_length=120)
    role: str = Field(..., pattern="^(finance_admin|finance_analyst|requester)$")
    department: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)


# ==============================================================================
# 1. Health & Public Metadata
# ==============================================================================


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    active_pol = db.query(PolicyVersion).filter(PolicyVersion.ativo == True).order_by(PolicyVersion.id.desc()).first()  # noqa: E712
    return {
        "status": "ok",
        "product": "OTTO AI",
        "disclaimer": "Demonstração de case com dados fictícios. Não é um sistema oficial da OLX.",
        "environment": settings.env,
        "counts": {
            "payment_records": db.query(PaymentRecord).count(),
            "tickets_processed": db.query(TicketRequest).count(),
            "audit_events": db.query(AuditEvent).count(),
        },
        "active_policy_version": active_pol.versao if active_pol else "v1.0.0",
        "require_human_approval": settings.require_human_approval,
        "slack": get_slack_integration_status(),
        "email_integration": {
            "enabled": settings.email_enabled,
            "outbound_mode": "sandbox_draft" if settings.email_sandbox_outbound else "live",
            "allowed_recipients": settings.email_allowed_recipients,
        },
    }


# ==============================================================================
# 2. Autenticação e Perfis (RBAC)
# ==============================================================================


@app.post("/api/auth/login")
def login(payload: LoginPayload, db: Session = Depends(get_db)) -> Dict[str, Any]:
    email_clean = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email_clean, User.is_active == True).first()  # noqa: E712
    if not user or not verify_password(payload.password, user.password_hash):
        append_audit_event(
            db=db,
            protocolo_atendimento=f"AUTH-{uuid.uuid4().hex[:8].upper()}",
            solicitante=email_clean,
            ator_responsavel="AuthService",
            canal_entrada="web_login",
            evento_tipo="LOGIN_FALHOU",
            autorizacao_status="CREDENCIAIS_INVALIDAS",
            justificativa="Tentativa de autenticação com e-mail ou senha inválidos.",
            resultado_final="negado",
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="E-mail ou senha inválidos.")

    token = create_access_token(user)
    append_audit_event(
        db=db,
        protocolo_atendimento=f"AUTH-{uuid.uuid4().hex[:8].upper()}",
        solicitante=user.email,
        ator_responsavel=user.email,
        canal_entrada="web_login",
        evento_tipo="LOGIN_SUCESSO",
        autorizacao_status=f"AUTENTICADO_{user.role.upper()}",
        justificativa=f"Sessão iniciada com perfil {user.role} ({user.department}).",
        resultado_final="autenticado",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "nome": user.nome,
            "role": user.role,
            "department": user.department,
            "badge_label": user.badge_label or "Acesso demonstrativo",
            "is_demo_account": user.is_demo_account,
        },
    }


@app.get("/api/auth/me")
def auth_me(current_user: User = Depends(get_current_user)) -> Dict[str, Any]:
    return {
        "id": current_user.id,
        "email": current_user.email,
        "nome": current_user.nome,
        "role": current_user.role,
        "department": current_user.department,
        "badge_label": current_user.badge_label or "Acesso demonstrativo",
        "is_demo_account": current_user.is_demo_account,
    }


@app.get("/api/auth/demo-profiles")
def list_demo_profiles(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Lista apenas os e-mails e perfis demonstrativos (NUNCA expõe senhas)."""
    if settings.env == "production":
        return {"profiles": [], "requesters": []}
    users = db.query(User).filter(User.is_demo_account == True, User.is_active == True).all()  # noqa: E712
    reqs = db.query(RegisteredRequester).filter(RegisteredRequester.is_demo_only == False).order_by(RegisteredRequester.area, RegisteredRequester.nome).all()  # noqa: E712
    requester_items = [
        {
            "nome": "Gabriel Fregolente",
            "email": settings.demo_admin_email.lower(),
            "area": "Trainee · Acesso Total",
        }
    ] + [{"nome": r.nome, "email": r.email, "area": r.area} for r in reqs]
    return {
        "profiles": [
            {
                "email": u.email,
                "nome": u.nome,
                "role": u.role,
                "department": u.department,
                "badge_label": u.badge_label,
            }
            for u in users
        ],
        "requesters": requester_items,
    }


def _create_receipt_download_token(protocolo: str) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub_proto": protocolo.strip().upper(),
            "purpose": "chat_demo_sheet",
            "iat": now,
            "exp": now + 3600,
        },
        settings.jwt_secret,
        algorithm="HS256",
    )


def _verify_receipt_download_token(token: Optional[str], expected_protocolo: str) -> bool:
    if not token:
        return False
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        return (
            data.get("purpose") == "chat_demo_sheet"
            and str(data.get("sub_proto") or "").upper() == expected_protocolo.strip().upper()
        )
    except Exception:
        return False


def _create_filtered_csv_export_token(filters: Dict[str, Any]) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "purpose": "full_access_csv_export",
            "filters": filters,
            "iat": now,
            "exp": now + 3600,
        },
        settings.jwt_secret,
        algorithm="HS256",
    )


# ==============================================================================
# 3. Chat Conversacional OTTO AI (Agente Gemini Flash-Lite + Motor Determinístico)
# ==============================================================================


@app.get("/api/chat/status")
def chat_agent_status() -> Dict[str, Any]:
    is_gemini_active = bool(
        settings.llm_enabled
        and settings.llm_provider == "gemini"
        and settings.llm_api_key
    )
    return {
        "llm_enabled": is_gemini_active,
        "provider": settings.llm_provider if is_gemini_active else "deterministic_engine",
        "model": (settings.llm_model or "gemini-3.5-flash-lite") if is_gemini_active else "none",
        "governance_mode": "fail_closed_deterministic_6_rules",
    }


@app.post("/api/chat/message")
def chat_message(
    payload: ChatMessagePayload,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Dict[str, Any]:
    if runtime.policy_engine is None:
        reload_runtime_engine()
    if runtime.policy_engine is None:
        raise HTTPException(status_code=503, detail="Motor de decisão ainda não inicializado.")

    conv_id = payload.conversation_id or f"conv-{uuid.uuid4().hex[:10]}"

    # Determina identidade do solicitante de forma segura:
    # - Se autenticado: usa a identidade autenticada do token JWT (exceto admin simulando solicitante demo).
    # - Se na tela pública demonstrativa de chat: permite escolher um solicitante fictício do case
    #   (padrão: Aline Barros — Tech) apenas para demonstrar o fluxo conversacional, sem acesso à área financeira.
    demo_override: Optional[RequesterRef] = None
    admin_trainee_email = settings.demo_admin_email.strip().lower()
    if current_user is not None:
        if current_user.role in (ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST) and payload.demo_requester_email:
            target_email = payload.demo_requester_email.strip().lower()
        else:
            target_email = current_user.email.strip().lower()

        if target_email == admin_trainee_email:
            demo_override = RequesterRef(
                nome="Gabriel Fregolente",
                nome_normalizado="GABRIEL FREGOLENTE",
                email=admin_trainee_email,
                area="Trainee",
                id_slack=None,
                is_demo_only=True,
                full_access=True,
            )
        else:
            req_row = db.query(RegisteredRequester).filter(RegisteredRequester.email == target_email).first()
            if req_row:
                demo_override = RequesterRef(
                    nome=req_row.nome,
                    nome_normalizado=req_row.nome_normalizado,
                    email=req_row.email,
                    area=req_row.area,
                    id_slack=req_row.id_slack,
                    is_demo_only=req_row.is_demo_only,
                    full_access=False,
                )
            else:
                demo_override = RequesterRef(
                    nome=current_user.nome,
                    nome_normalizado=strip_accents(current_user.nome).upper(),
                    email=current_user.email,
                    area=current_user.department,
                    id_slack=None,
                    is_demo_only=True,
                    full_access=(current_user.email.strip().lower() == admin_trainee_email),
                )
    else:
        chosen_email = (payload.demo_requester_email or admin_trainee_email).strip().lower()
        if chosen_email == admin_trainee_email:
            demo_override = RequesterRef(
                nome="Gabriel Fregolente",
                nome_normalizado="GABRIEL FREGOLENTE",
                email=admin_trainee_email,
                area="Trainee",
                id_slack=None,
                is_demo_only=True,
                full_access=True,
            )
        else:
            if not chosen_email.endswith(".example"):
                chosen_email = "aline.barros@empresa-ficticia.example"
            req_row = db.query(RegisteredRequester).filter(
                RegisteredRequester.email == chosen_email,
                RegisteredRequester.is_demo_only == False,  # noqa: E712
            ).first()
            if req_row:
                demo_override = RequesterRef(
                    nome=req_row.nome,
                    nome_normalizado=req_row.nome_normalizado,
                    email=req_row.email,
                    area=req_row.area,
                    id_slack=req_row.id_slack,
                    is_demo_only=False,
                    full_access=False,
                )

    if demo_override is None:
        raise HTTPException(status_code=400, detail="Não foi possível identificar o perfil solicitante.")

    prior_turns = runtime.chat_sessions.get(conv_id, [])
    pid = f"CHAT-{uuid.uuid4().hex[:8].upper()}"
    att_proto = f"ATD-2026-{pid}"

    t0 = time.perf_counter()
    agent_turn = otto_chat_agent.process_turn(
        raw_message=payload.message,
        conversation_id=conv_id,
        requester=demo_override,
        prior_turns=prior_turns,
        db=db,
        policy_engine=runtime.policy_engine,
        catalog=runtime.catalog,
        id_pedido_ref=pid,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    llm_meta = {
        "used_llm": agent_turn.used_llm,
        "provider": agent_turn.provider,
        "model": agent_turn.model,
        "tools_called": agent_turn.tools_called,
        "input_tokens": agent_turn.input_tokens,
        "output_tokens": agent_turn.output_tokens,
        "cost_brl": agent_turn.cost_brl,
        "fallback_triggered": agent_turn.fallback_triggered,
    }

    # Caso 1A: Consulta / Análise Irrestrita do Perfil Trainee (Gabriel Fregolente · Acesso Total)
    if agent_turn.full_access_payload is not None:
        now_ts = time.strftime("%Y-%m-%d %H:%M:%S")
        fa = agent_turn.full_access_payload
        amostra_com_tokens = [
            {
                **item,
                "download_token": _create_receipt_download_token(item["protocolo"]),
            }
            for item in (fa.get("amostra_comprovantes") or [])
            if item.get("protocolo")
        ]
        total_enc = int(fa.get("total_encontrados") or 0)
        csv_token = _create_filtered_csv_export_token(fa.get("filtros_aplicados") or {}) if total_enc > 0 else None

        append_audit_event(
            db=db,
            protocolo_atendimento=att_proto,
            id_pedido=pid,
            solicitante=f"{demo_override.nome} ({demo_override.area})",
            ator_responsavel=f"OTTO AI Agent ({agent_turn.model})" if agent_turn.used_llm else "OTTO AI Chat Engine",
            canal_entrada="web_chat",
            evento_tipo="CHAT_CONSULTA_IRRESTRITA_TRAINEE",
            decisao_ia_original="enviar",
            regras_acionadas=["ACESSO_TOTAL_TRAINEE: Consulta irrestrita e análise estatística autorizada"],
            autorizacao_status="AUTORIZADO_ACESSO_TOTAL",
            justificativa=f"Consulta analítica/lote retornou {total_enc} comprovante(s) na base.",
            resultado_final="concluido",
            arquivo_referencia=amostra_com_tokens[0]["arquivo_origem"] if len(amostra_com_tokens) == 1 else None,
        )

        single_rec = amostra_com_tokens[0] if total_enc == 1 and amostra_com_tokens else None
        turn_record = {
            "id_pedido": pid,
            "conversation_id": conv_id,
            "protocolo_atendimento": att_proto,
            "requester_name": demo_override.nome,
            "requester_email": demo_override.email,
            "requester_area": demo_override.area,
            "user_message": scrub_sensitive_financial_text(payload.message.strip()),
            "assistant_message": agent_turn.assistant_message,
            "acao": "enviar" if total_enc > 0 else "conversa",
            "status_operacional": "concluido",
            "justificativa": f"Localizados {total_enc} comprovante(s) com permissão global irrestrita.",
            "dados_extraidos": fa.get("filtros_aplicados") or {},
            "regras_acionadas": ["ACESSO_TOTAL_TRAINEE"],
            "autorizacao_valida": True,
            "requer_aprovacao_humana": False,
            "fornecedor_identificado": (fa.get("filtros_aplicados") or {}).get("fornecedor"),
            "protocolo_pagamento": single_rec["protocolo"] if single_rec else None,
            "arquivo_origem": single_rec["arquivo_origem"] if single_rec else None,
            "registro_pagamento": single_rec,
            "download_token": single_rec["download_token"] if single_rec else None,
            "registros_pagamento_lista": amostra_com_tokens if total_enc > 1 else None,
            "resumo_analitico": {
                "total_encontrados": total_enc,
                "soma_total_formatada": fa.get("soma_total_formatada"),
                "media_por_comprovante_formatada": fa.get("media_por_comprovante_formatada"),
                "media_volume_mensal_formatada": fa.get("media_volume_mensal_formatada"),
                "por_mes": fa.get("por_mes") or [],
                "filtros_aplicados": fa.get("filtros_aplicados") or {},
                "csv_export_token": csv_token,
            },
            "llm_metadata": llm_meta,
            "processing_ms": elapsed_ms,
            "timestamp": now_ts,
        }
        runtime.chat_sessions[conv_id].append(turn_record)
        return turn_record

    # Caso 1B: Interação puramente conversacional / orientação / consulta de escopo ou histórico próprio
    if agent_turn.outcome is None:
        now_ts = time.strftime("%Y-%m-%d %H:%M:%S")
        append_audit_event(
            db=db,
            protocolo_atendimento=att_proto,
            id_pedido=pid,
            solicitante=f"{demo_override.nome} ({demo_override.area})",
            ator_responsavel=f"OTTO AI Agent ({agent_turn.model})" if agent_turn.used_llm else "OTTO AI Chat Engine",
            canal_entrada="web_chat",
            evento_tipo="CHAT_CONVERSA_ORIENTACAO",
            decisao_ia_original="conversa",
            regras_acionadas=[
                "GOVERNANCA_CONVERSACIONAL_FAIL_CLOSED: Identidade isolada por sessão e zero exposição de dados não autorizados"
            ],
            autorizacao_status="ESCOPO_AUTENTICADO",
            justificativa=(
                f"Atendimento conversacional assistido por IA "
                f"(ferramentas: {', '.join(agent_turn.tools_called) or 'diálogo direto'})."
            ),
            resultado_final="orientacao_ia",
            arquivo_referencia=None,
        )
        turn_record = {
            "id_pedido": pid,
            "conversation_id": conv_id,
            "protocolo_atendimento": att_proto,
            "requester_name": demo_override.nome,
            "requester_email": demo_override.email,
            "requester_area": demo_override.area,
            "user_message": scrub_sensitive_financial_text(payload.message.strip()),
            "assistant_message": agent_turn.assistant_message,
            "acao": "conversa",
            "status_operacional": "orientacao_ia",
            "justificativa": "Orientação conversacional de governança sem abertura de chamado na fila financeira.",
            "dados_extraidos": {},
            "regras_acionadas": [
                "GOVERNANCA_CONVERSACIONAL_FAIL_CLOSED: Identidade isolada por sessão e zero exposição de dados não autorizados"
            ],
            "autorizacao_valida": True,
            "requer_aprovacao_humana": False,
            "fornecedor_identificado": None,
            "protocolo_pagamento": None,
            "arquivo_origem": None,
            "registro_pagamento": None,
            "llm_metadata": llm_meta,
            "processing_ms": elapsed_ms,
            "timestamp": now_ts,
        }
        runtime.chat_sessions[conv_id].append(turn_record)
        return turn_record

    # Caso 2: Solicitação ou complementação de comprovante avaliada pelo DeterministicPolicyEngine
    outcome = agent_turn.outcome
    if outcome.acao == "enviar":
        op_status = "aguardando_aprovacao" if outcome.requer_aprovacao_humana else "concluido"
    elif outcome.acao == "pedir_informacao":
        op_status = "aguardando_informacao"
    else:
        op_status = "escalado"

    ticket = TicketRequest(
        id_pedido=pid,
        protocolo_atendimento=att_proto,
        canal="web_chat",
        data_solicitacao=time.strftime("%Y-%m-%d %H:%M:%S"),
        solicitante_nome=demo_override.nome,
        solicitante_email=demo_override.email,
        solicitante_area=demo_override.area,
        assunto=conv_id,
        texto_original=scrub_sensitive_financial_text(payload.message.strip()),
        is_gabarito=False,
        is_demo_live=True,
        fornecedor_identificado=outcome.fornecedor_identificado,
        data_extraida=str(outcome.dados_extraidos.get("data_exata") or outcome.dados_extraidos.get("ano_mes") or "") or None,
        valor_extraido=outcome.dados_extraidos.get("valor_exato") or outcome.dados_extraidos.get("valor_aproximado"),
        centro_custo_identificado=outcome.centro_custo_avaliado,
        dados_extraidos_json=json.dumps(outcome.dados_extraidos, ensure_ascii=False),
        candidatos_json=json.dumps(outcome.candidatos_internos, ensure_ascii=False),
        decisao_ia=outcome.acao,
        protocolo_pagamento=outcome.protocolo or None,
        arquivo_comprovante=outcome.arquivo or None,
        regras_acionadas_json=json.dumps(outcome.regras_acionadas, ensure_ascii=False),
        autorizacao_valida=outcome.autorizacao_valida,
        justificativa=outcome.justificativa,
        resposta_rascunho=agent_turn.assistant_message,
        requer_aprovacao_humana=outcome.requer_aprovacao_humana,
        status_operacional=op_status,
        responsavel_analise=(
            "Fila Financeiro"
            if outcome.acao == "escalar"
            else (f"OTTO AI ({agent_turn.model})" if agent_turn.used_llm else "OTTO AI (Web Chat)")
        ),
        risco_flag=outcome.risco_flag,
        risco_severidade=outcome.risco_severidade,
        processing_ms=elapsed_ms,
    )
    db.add(ticket)
    db.commit()

    append_audit_event(
        db=db,
        protocolo_atendimento=att_proto,
        id_pedido=pid,
        solicitante=f"{demo_override.nome} ({demo_override.area})",
        ator_responsavel=(
            f"OTTO AI Agent ({agent_turn.model} + Motor Determinístico)"
            if agent_turn.used_llm
            else "OTTO AI Chat Engine"
        ),
        canal_entrada="web_chat",
        evento_tipo="CHAT_SOLICITACAO_AVALIADA",
        decisao_ia_original=outcome.acao,
        regras_acionadas=outcome.regras_acionadas,
        autorizacao_status="AUTORIZADO" if outcome.autorizacao_valida else "BLOQUEADO_OU_PENDENTE",
        justificativa=outcome.justificativa,
        resultado_final=op_status,
        arquivo_referencia=outcome.arquivo if (outcome.acao == "enviar" and outcome.autorizacao_valida) else None,
    )

    # Segurança de isolamento no retorno do chat:
    # Só retorna dados do pagamento / protocolo do comprovante se a decisão for 'enviar' E autorizacao_valida == True!
    can_view_receipt = bool(
        outcome.acao == "enviar"
        and outcome.autorizacao_valida
        and op_status in ("concluido", "aprovado")
    )

    turn_record = {
        "id_pedido": pid,
        "conversation_id": conv_id,
        "protocolo_atendimento": att_proto,
        "requester_name": demo_override.nome,
        "requester_email": demo_override.email,
        "requester_area": demo_override.area,
        "user_message": scrub_sensitive_financial_text(payload.message.strip()),
        "assistant_message": agent_turn.assistant_message,
        "acao": outcome.acao,
        "status_operacional": op_status,
        "justificativa": outcome.justificativa,
        "dados_extraidos": outcome.dados_extraidos,
        "regras_acionadas": outcome.regras_acionadas,
        "autorizacao_valida": outcome.autorizacao_valida,
        "requer_aprovacao_humana": outcome.requer_aprovacao_humana,
        "fornecedor_identificado": outcome.fornecedor_identificado,
        "protocolo_pagamento": outcome.protocolo if can_view_receipt else None,
        "arquivo_origem": outcome.arquivo if can_view_receipt else None,
        "registro_pagamento": outcome.candidatos_internos[0] if (can_view_receipt and outcome.candidatos_internos) else None,
        "download_token": (
            _create_receipt_download_token(outcome.protocolo)
            if (can_view_receipt and outcome.protocolo and "|" not in outcome.protocolo)
            else None
        ),
        "llm_metadata": llm_meta,
        "processing_ms": elapsed_ms,
        "timestamp": ticket.data_solicitacao,
    }
    runtime.chat_sessions[conv_id].append(turn_record)
    return turn_record


@app.get("/api/chat/my-requests")
def list_my_chat_requests(
    demo_requester_email: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """Retorna exclusivamente o histórico de solicitações do próprio solicitante (isolamento estrito)."""
    if current_user is not None:
        if current_user.role in (ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST) and demo_requester_email:
            target_email = demo_requester_email.strip().lower()
        else:
            target_email = current_user.email.strip().lower()
    else:
        target_email = (demo_requester_email or settings.demo_admin_email.lower()).strip().lower()
        if not target_email.endswith(".example") and target_email != settings.demo_admin_email.lower():
            raise HTTPException(status_code=401, detail="Autenticação necessária para consultar esta conta.")

    rows = (
        db.query(TicketRequest)
        .filter(TicketRequest.solicitante_email == target_email)
        .order_by(TicketRequest.id.desc())
        .limit(40)
        .all()
    )
    items = []
    for r in rows:
        can_see = bool(r.decisao_ia == "enviar" and r.autorizacao_valida and r.status_operacional in ("concluido", "aprovado"))
        items.append({
            "id_pedido": r.id_pedido,
            "protocolo_atendimento": r.protocolo_atendimento,
            "canal": r.canal,
            "data_solicitacao": r.data_solicitacao,
            "fornecedor": r.fornecedor_identificado,
            "decisao_ia": r.decisao_ia,
            "status_operacional": r.status_operacional,
            "justificativa": r.justificativa,
            "resposta_rascunho": r.resposta_rascunho,
            "protocolo_pagamento": r.protocolo_pagamento if can_see else None,
            "can_download_demo_sheet": can_see and bool(r.protocolo_pagamento),
        })
    return {"requester_email": target_email, "items": items}


# ==============================================================================
# 4. Dashboard Executivo e Operacional (Restrito: Finance Admin / Analyst)
# ==============================================================================


@app.get("/api/dashboard/overview")
def dashboard_overview(
    periodo: Optional[str] = None,
    departamento: Optional[str] = None,
    fornecedor: Optional[str] = None,
    decisao: Optional[str] = None,
    manual_minutes_premise: Optional[float] = Query(default=None, gt=0.1, le=120.0),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    return compute_dashboard_analytics(
        db=db,
        periodo=periodo,
        departamento=departamento,
        fornecedor=fornecedor,
        decisao=decisao,
        manual_minutes_premise=manual_minutes_premise,
    )


# ==============================================================================
# 5. Fila Operacional de Solicitações e Fluxo de Aprovação Humana
# ==============================================================================


@app.get("/api/tickets")
def list_tickets(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=100),
    departamento: Optional[str] = None,
    decisao: Optional[str] = None,
    status_operacional: Optional[str] = None,
    origem: Optional[str] = None,
    search: Optional[str] = None,
    only_live: bool = False,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    q = db.query(TicketRequest)
    if only_live or origem == "chat_ao_vivo":
        q = q.filter(TicketRequest.is_demo_live == True)  # noqa: E712
    elif origem == "base_oficial":
        q = q.filter(TicketRequest.is_demo_live == False)  # noqa: E712
    if departamento and departamento != "todos":
        q = q.filter(TicketRequest.solicitante_area == departamento)
    if decisao and decisao != "todos":
        q = q.filter(TicketRequest.decisao_ia == decisao)
    if status_operacional and status_operacional != "todos":
        q = q.filter(TicketRequest.status_operacional == status_operacional)
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                TicketRequest.id_pedido.ilike(term),
                TicketRequest.protocolo_atendimento.ilike(term),
                TicketRequest.solicitante_nome.ilike(term),
                TicketRequest.fornecedor_identificado.ilike(term),
                TicketRequest.protocolo_pagamento.ilike(term),
            )
        )

    total = q.count()
    order_clause = (
        TicketRequest.id.desc()
        if (only_live or origem == "chat_ao_vivo")
        else (TicketRequest.is_demo_live.asc(), TicketRequest.id.asc())
    )
    if isinstance(order_clause, tuple):
        rows = q.order_by(*order_clause).offset((page - 1) * page_size).limit(page_size).all()
    else:
        rows = q.order_by(order_clause).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id_pedido": r.id_pedido,
                "protocolo_atendimento": r.protocolo_atendimento,
                "canal": r.canal,
                "solicitante_nome": r.solicitante_nome,
                "solicitante_area": r.solicitante_area,
                "fornecedor": r.fornecedor_identificado,
                "data_pagamento": r.data_extraida,
                "valor": r.valor_extraido,
                "centro_custo": r.centro_custo_identificado,
                "decisao_ia": r.decisao_ia,
                "status_operacional": r.status_operacional,
                "protocolo_pagamento": r.protocolo_pagamento,
                "data_solicitacao": r.data_solicitacao,
                "responsavel_analise": (r.responsavel_analise or "").replace("(Determinístico)", "").replace("(Deterministico)", "").strip() or "OTTO AI",
                "autorizacao_valida": r.autorizacao_valida,
                "requer_aprovacao_humana": r.requer_aprovacao_humana,
                "is_demo_live": r.is_demo_live,
            }
            for r in rows
        ],
    }


def _build_executive_ticket_analysis(
    ticket: TicketRequest,
    candidatos_list: List[Dict[str, Any]],
    regras_list: List[str],
    dados_extraidos: Dict[str, Any],
) -> Dict[str, Any]:
    """Gera parecer executivo em linguagem natural clara e identifica o que já foi solicitado ao usuário."""
    forn = ticket.fornecedor_identificado or "o fornecedor informado"
    cc = ticket.centro_custo_identificado or "da área"
    area = ticket.solicitante_area or "solicitante"
    just_raw = (ticket.justificativa or "").strip()
    regras_joined = " | ".join(regras_list)

    # Conta quantidade real de pagamentos candidatos distintos
    num_cands = len(candidatos_list)
    m_regra = re.search(r"(\d+)\s+pagamentos\s+distintos", regras_joined)
    if m_regra:
        num_cands = max(num_cands, int(m_regra.group(1)))
    elif ticket.protocolo_pagamento and "|" in ticket.protocolo_pagamento:
        protos_split = [p.strip() for p in ticket.protocolo_pagamento.split("|") if p.strip()]
        num_cands = max(num_cands, len(protos_split))

    if ticket.decisao_ia == "pedir_informacao":
        if not ticket.fornecedor_identificado and not dados_extraidos.get("is_folha_pagamento"):
            dados_solicitados = "Nome do fornecedor, data e valor do pagamento"
        elif dados_extraidos.get("data_exata") and dados_extraidos.get("valor_exato") is None:
            dados_solicitados = "Valor exato do pagamento"
        elif not dados_extraidos.get("data_exata") and dados_extraidos.get("valor_exato") is not None:
            dados_solicitados = "Data exata do pagamento"
        elif dados_extraidos.get("ano_mes") or "REGRA_3_PAGAMENTOS_MULTIPLOS" in regras_joined:
            dados_solicitados = "Data exata ou valor do pagamento"
        else:
            dados_solicitados = "Data ou valor do pagamento"

        if "REGRA_3_PAGAMENTOS_MULTIPLOS" in regras_joined or "dois pagamentos" in just_raw.lower() or "mais de dois pagamentos" in just_raw.lower():
            if num_cands > 2:
                parecer = (
                    f"Foram identificados mais de dois pagamentos ({num_cands} registros distintos) para "
                    f"{forn} no período informado. Os dados complementares ({dados_solicitados.lower()}) "
                    "já foram solicitados automaticamente ao colaborador pelo OTTO AI, sem necessidade de intervenção humana."
                )
            else:
                parecer = (
                    f"Foram identificados dois pagamentos distintos para {forn} no período informado. "
                    f"Os dados complementares ({dados_solicitados.lower()}) já foram solicitados automaticamente "
                    "ao colaborador pelo OTTO AI, sem necessidade de intervenção humana."
                )
        elif "REGRA_6_INFORMACAO_MINIMA" in regras_joined or "só cita o fornecedor" in just_raw.lower():
            parecer = (
                f"A solicitação informou apenas o fornecedor ({forn}), que possui múltiplos pagamentos registrados na base. "
                f"Os dados complementares ({dados_solicitados.lower()}) já foram solicitados automaticamente ao colaborador "
                "pelo OTTO AI, sem necessidade de intervenção humana."
            )
        else:
            parecer = (
                "A solicitação foi recebida sem os dados mínimos necessários para localizar o comprovante. "
                f"As informações faltantes ({dados_solicitados.lower()}) já foram solicitadas automaticamente ao colaborador "
                "pelo OTTO AI, sem necessidade de intervenção humana."
            )

        return {
            "parecer_analise": parecer,
            "dados_solicitados_usuario": dados_solicitados,
            "quantidade_pagamentos_candidatos": num_cands,
            "requer_intervencao_humana": False,
        }

    if ticket.decisao_ia == "enviar":
        if ticket.centro_custo_identificado == "CC-RH-02" or "folha" in just_raw.lower():
            parecer = (
                f"Comprovante da Folha de Pagamento (CC-RH-02) localizado com sucesso. "
                f"Confirmada a permissão de acesso da área de {area}, com documento sanitizado liberado."
            )
        elif "duas vias" in just_raw.lower() or "REGRA_3_SELECAO_SEGUNDA_VIA" in regras_joined:
            parecer = (
                f"Pagamento localizado para {forn}. Foram identificadas duas vias do mesmo protocolo na base, "
                f"sendo selecionada automaticamente a versão mais recente (2ª via) para a área de {area}."
            )
        elif "erro de grafia" in just_raw.lower():
            parecer = (
                f"Pagamento único localizado para {forn} (com normalização automática de grafia/valor) "
                f"e titularidade do centro de custo {cc} confirmada para a área de {area}."
            )
        else:
            parecer = (
                f"Pagamento único localizado com sucesso para {forn}. "
                f"Titularidade do centro de custo {cc} confirmada para a área de {area}, com comprovante sanitizado liberado."
            )
        return {
            "parecer_analise": parecer,
            "dados_solicitados_usuario": None,
            "quantidade_pagamentos_candidatos": max(1, num_cands),
            "requer_intervencao_humana": bool(ticket.requer_aprovacao_humana),
        }

    # Caso escalar
    if "CC-RH-02" in just_raw:
        parecer = (
            "A solicitação refere-se à Folha de Pagamento (CC-RH-02), cujo acesso é restrito às áreas de RH e Finanças. "
            f"Como o solicitante pertence à área de {area}, o pedido foi encaminhado para análise humana do time Financeiro."
        )
    elif "pertence a" in just_raw:
        m_owner = re.search(r"pertence a ([^.]+)", just_raw)
        owner_area = m_owner.group(1).strip() if m_owner else "outra área"
        parecer = (
            f"O comprovante localizado está vinculado ao centro de custo {cc}, sob responsabilidade da área de {owner_area}. "
            f"Como o solicitante pertence à área de {area}, o atendimento foi encaminhado para análise humana do Financeiro."
        )
    elif "nenhum comprovante" in just_raw.lower():
        parecer = (
            "Não foi localizado nenhum comprovante correspondente aos dados informados na base de pagamentos. "
            "O pedido foi encaminhado ao time Financeiro para verificação manual."
        )
    else:
        parecer = just_raw

    return {
        "parecer_analise": parecer,
        "dados_solicitados_usuario": None,
        "quantidade_pagamentos_candidatos": num_cands,
        "requer_intervencao_humana": True,
    }


@app.get("/api/tickets/{id_pedido}")
def get_ticket_detail(
    id_pedido: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    ticket = db.query(TicketRequest).filter(TicketRequest.id_pedido == id_pedido).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")

    # Isolamento de departamento para perfil Requester (Teste #15)
    if current_user.role == ROLE_REQUESTER:
        if (ticket.solicitante_email or "").lower() != current_user.email.lower():
            append_audit_event(
                db=db,
                protocolo_atendimento=ticket.protocolo_atendimento,
                id_pedido=ticket.id_pedido,
                solicitante=current_user.email,
                ator_responsavel=current_user.email,
                canal_entrada="api_tickets",
                evento_tipo="ACESSO_CRUZADO_BLOQUEADO",
                decisao_ia_original=ticket.decisao_ia,
                autorizacao_status="BLOQUEADO_RBAC_ISOLAMENTO",
                justificativa=f"Solicitante {current_user.email} tentou consultar pedido de {ticket.solicitante_email}.",
                resultado_final="acesso_negado_403",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acesso negado: você só pode consultar suas próprias solicitações.",
            )

    approvals = (
        db.query(HumanApproval)
        .filter(HumanApproval.id_pedido == id_pedido)
        .order_by(HumanApproval.id.asc())
        .all()
    )
    audits = (
        db.query(AuditEvent)
        .filter(AuditEvent.id_pedido == id_pedido)
        .order_by(AuditEvent.id.asc())
        .all()
    )

    is_finance_staff = current_user.role in (ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)
    can_view_internal_candidates = is_finance_staff or (
        ticket.decisao_ia == "enviar" and ticket.autorizacao_valida
    )

    dados_extraidos_obj = json.loads(ticket.dados_extraidos_json) if ticket.dados_extraidos_json else {}
    candidatos_all = json.loads(ticket.candidatos_json) if ticket.candidatos_json else []
    regras_list = json.loads(ticket.regras_acionadas_json) if ticket.regras_acionadas_json else []
    exec_analysis = _build_executive_ticket_analysis(
        ticket=ticket,
        candidatos_list=candidatos_all,
        regras_list=regras_list,
        dados_extraidos=dados_extraidos_obj,
    )

    respostas_financeiro = []
    for a in approvals:
        raw_just = a.justificativa or ""
        anexo_nome = None
        anexo_id = None
        msg_limpa = raw_just
        if raw_just.startswith("{") and '"mensagem"' in raw_just:
            try:
                parsed_resp = json.loads(raw_just)
                msg_limpa = parsed_resp.get("mensagem") or ""
                anexo_nome = parsed_resp.get("anexo_nome")
                anexo_id = parsed_resp.get("anexo_id")
            except Exception:
                pass
        if a.decisao_humana == "respondido_financeiro":
            respostas_financeiro.append(
                {
                    "id": a.id,
                    "autor_nome": a.aprovador_nome,
                    "autor_email": a.aprovador_email,
                    "mensagem": msg_limpa,
                    "anexo_nome": anexo_nome,
                    "anexo_id": anexo_id,
                    "created_at": a.created_at.strftime("%d/%m/%Y %H:%M") if a.created_at else "",
                }
            )

    return {
        "id_pedido": ticket.id_pedido,
        "protocolo_atendimento": ticket.protocolo_atendimento,
        "canal": ticket.canal,
        "data_solicitacao": ticket.data_solicitacao,
        "solicitante_nome": ticket.solicitante_nome,
        "solicitante_email": ticket.solicitante_email,
        "solicitante_area": ticket.solicitante_area,
        "assunto": ticket.assunto,
        "texto_original": ticket.texto_original,
        "fornecedor_identificado": ticket.fornecedor_identificado,
        "data_extraida": ticket.data_extraida,
        "valor_extraido": ticket.valor_extraido,
        "centro_custo_identificado": ticket.centro_custo_identificado,
        "dados_extraidos": dados_extraidos_obj,
        "candidatos": candidatos_all if can_view_internal_candidates else [],
        "decisao_ia_original": ticket.decisao_ia,
        "protocolo_pagamento": ticket.protocolo_pagamento if can_view_internal_candidates else None,
        "arquivo_comprovante": ticket.arquivo_comprovante if can_view_internal_candidates else None,
        "regras_acionadas": regras_list,
        "autorizacao_valida": ticket.autorizacao_valida,
        "justificativa": ticket.justificativa,
        "parecer_analise": exec_analysis["parecer_analise"],
        "dados_solicitados_usuario": exec_analysis["dados_solicitados_usuario"],
        "quantidade_pagamentos_candidatos": exec_analysis["quantidade_pagamentos_candidatos"],
        "requer_intervencao_humana": exec_analysis["requer_intervencao_humana"],
        "resposta_rascunho": ticket.resposta_rascunho,
        "requer_aprovacao_humana": ticket.requer_aprovacao_humana,
        "status_operacional": ticket.status_operacional,
        "responsavel_analise": (ticket.responsavel_analise or "").replace("(Determinístico)", "").replace("(Deterministico)", "").strip() or "OTTO AI",
        "respostas_financeiro": respostas_financeiro,
        "approvals": [
            {
                "id": a.id,
                "aprovador_nome": a.aprovador_nome,
                "aprovador_email": a.aprovador_email,
                "decisao_humana": a.decisao_humana,
                "justificativa": a.justificativa,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in approvals
        ],
        "audit_history": [
            {
                "id": e.id,
                "evento_tipo": e.evento_tipo,
                "ator_responsavel": e.ator_responsavel,
                "decisao_ia_original": e.decisao_ia_original,
                "decisao_humana": e.decisao_humana,
                "autorizacao_status": e.autorizacao_status,
                "resultado_final": e.resultado_final,
                "justificativa": e.justificativa,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in audits
        ],
    }


@app.post("/api/tickets/{id_pedido}/approve")
def human_approval_action(
    id_pedido: str,
    payload: ApprovalPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    """
    Executa ação operacional humana preservando SEMPRE `decisao_ia` original.
    REGRA DE OURO (Seção 2 e 6.6): Nenhuma aprovação humana pode converter um caso não autorizado
    ou proibido pela política determinística em envio liberado!
    """
    ticket = db.query(TicketRequest).filter(TicketRequest.id_pedido == id_pedido).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")

    if payload.decisao_humana == "aprovado" and (not ticket.autorizacao_valida or ticket.decisao_ia != "enviar"):
        append_audit_event(
            db=db,
            protocolo_atendimento=ticket.protocolo_atendimento,
            id_pedido=ticket.id_pedido,
            solicitante=f"{ticket.solicitante_nome} ({ticket.solicitante_area})",
            ator_responsavel=f"{current_user.nome} <{current_user.email}>",
            canal_entrada="aprovacao_humana",
            evento_tipo="TENTATIVA_APROVACAO_BLOQUEADA_POR_POLITICA",
            decisao_ia_original=ticket.decisao_ia,
            decisao_humana="tentativa_aprovado_bloqueada",
            autorizacao_status="BLOQUEADO_POLITICA_DETERMINISTICA",
            justificativa=(
                f"Bloqueado override administrativo: decisão determinística '{ticket.decisao_ia}' "
                f"(autorizacao_valida={ticket.autorizacao_valida}) não permite liberação."
            ),
            resultado_final=ticket.status_operacional,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Operação bloqueada pela política de segurança: a aprovação humana não pode liberar um comprovante "
                "sem autorização determinística válida ou com decisão de escalonamento/informação pendente."
            ),
        )

    approval = HumanApproval(
        id_pedido=ticket.id_pedido,
        aprovador_email=current_user.email,
        aprovador_nome=current_user.nome,
        decisao_humana=payload.decisao_humana,
        justificativa=scrub_sensitive_financial_text(payload.justificativa),
    )
    db.add(approval)

    # Atualiza exclusivamente o status operacional e responsável, preservando decisao_ia intacta!
    if payload.decisao_humana == "aprovado":
        ticket.status_operacional = "aprovado"
    elif payload.decisao_humana == "rejeitado":
        ticket.status_operacional = "rejeitado"
    else:
        ticket.status_operacional = "escalado"

    ticket.responsavel_analise = f"{current_user.nome} ({current_user.role})"
    db.commit()

    append_audit_event(
        db=db,
        protocolo_atendimento=ticket.protocolo_atendimento,
        id_pedido=ticket.id_pedido,
        solicitante=f"{ticket.solicitante_nome} ({ticket.solicitante_area})",
        ator_responsavel=f"{current_user.nome} <{current_user.email}>",
        canal_entrada="aprovacao_humana",
        evento_tipo="DECISAO_OPERACIONAL_HUMANA",
        decisao_ia_original=ticket.decisao_ia,
        decisao_humana=payload.decisao_humana,
        autorizacao_status="AUTORIZADO" if ticket.autorizacao_valida else "RESTRITO",
        justificativa=payload.justificativa,
        resultado_final=ticket.status_operacional,
        arquivo_referencia=ticket.arquivo_comprovante if payload.decisao_humana == "aprovado" else None,
    )

    return {
        "id_pedido": ticket.id_pedido,
        "decisao_ia_original_preservada": ticket.decisao_ia,
        "decisao_humana": payload.decisao_humana,
        "status_operacional": ticket.status_operacional,
        "responsavel_analise": ticket.responsavel_analise,
    }


_TICKET_ATTACHMENTS_DIR = ROOT_DIR / "data" / "ticket_attachments"
_ALLOWED_REPLY_ATTACHMENT_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".xlsx", ".xls", ".csv", ".xml", ".txt"}


@app.post("/api/tickets/{id_pedido}/respond")
async def respond_escalated_ticket(
    id_pedido: str,
    mensagem: str = Form(...),
    anexo: Optional[UploadFile] = File(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    """Permite ao analista/gestor responder diretamente a um pedido escalado, com suporte a anexo."""
    ticket = db.query(TicketRequest).filter(TicketRequest.id_pedido == id_pedido).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")

    msg_clean = scrub_sensitive_financial_text((mensagem or "").strip())
    if len(msg_clean) < 3:
        raise HTTPException(status_code=400, detail="Digite uma mensagem de retorno para o solicitante.")

    saved_id: Optional[str] = None
    orig_filename: Optional[str] = None

    if anexo is not None and anexo.filename:
        safe_orig = Path(anexo.filename).name
        ext = Path(safe_orig).suffix.lower()
        if ext not in _ALLOWED_REPLY_ATTACHMENT_EXTS:
            raise HTTPException(
                status_code=400,
                detail=f"Formato '{ext}' não permitido. Anexe PDF, imagem, planilha, XML ou TXT.",
            )
        raw_bytes = await anexo.read(10 * 1024 * 1024 + 1)
        if len(raw_bytes) > 10 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="O anexo excede o limite de 10 MB.")
        if raw_bytes.startswith(b"MZ") or raw_bytes.startswith(b"\x7fELF"):
            raise HTTPException(status_code=400, detail="Arquivo executável bloqueado por segurança.")

        _TICKET_ATTACHMENTS_DIR.mkdir(parents=True, exist_ok=True)
        saved_id = f"{ticket.id_pedido}_{uuid.uuid4().hex[:8]}{ext}"
        (_TICKET_ATTACHMENTS_DIR / saved_id).write_bytes(raw_bytes)
        orig_filename = safe_orig

    payload_stored = json.dumps(
        {
            "mensagem": msg_clean,
            "anexo_nome": orig_filename,
            "anexo_id": saved_id,
        },
        ensure_ascii=False,
    )
    reply_record = HumanApproval(
        id_pedido=ticket.id_pedido,
        aprovador_email=current_user.email,
        aprovador_nome=current_user.nome,
        decisao_humana="respondido_financeiro",
        justificativa=payload_stored,
    )
    db.add(reply_record)
    ticket.status_operacional = "respondido_financeiro"
    ticket.responsavel_analise = f"{current_user.nome} (Financeiro)"
    db.commit()

    # Se o pedido veio por e-mail e o SMTP estiver ativo, envia também o retorno humano + anexo por e-mail!
    email_sent_info = None
    if (
        ticket.canal in ("email_live", "email")
        and ticket.solicitante_email
        and "@" in ticket.solicitante_email
        and not ticket.solicitante_email.endswith(".example")
        and settings.email_enabled
        and not settings.email_sandbox_outbound
        and settings.email_app_password
    ):
        attach_bytes_out = (_TICKET_ATTACHMENTS_DIR / saved_id).read_bytes() if saved_id else None
        subj_out = ticket.assunto or "Solicitação de Comprovante"
        if not subj_out.lower().startswith("re:"):
            subj_out = f"Re: {subj_out}"
        try:
            email_sent_info = send_otto_smtp_email(
                to_email=ticket.solicitante_email,
                subject=f"{subj_out} [{ticket.protocolo_atendimento}]",
                body_text=msg_clean,
                attachment_name=orig_filename,
                attachment_bytes=attach_bytes_out,
            )
        except Exception as exc:
            email_sent_info = {"sent": False, "error": str(exc)[:120]}

    append_audit_event(
        db=db,
        protocolo_atendimento=ticket.protocolo_atendimento,
        id_pedido=ticket.id_pedido,
        solicitante=f"{ticket.solicitante_nome} ({ticket.solicitante_area})",
        ator_responsavel=f"{current_user.nome} <{current_user.email}>",
        canal_entrada="fila_financeiro",
        evento_tipo="RESPOSTA_HUMANA_ESCALONAMENTO",
        decisao_ia_original=ticket.decisao_ia,
        decisao_humana="respondido_financeiro",
        autorizacao_status="TRATATIVA_FINANCEIRO",
        justificativa=f"Retorno enviado ao solicitante{f' com anexo ({orig_filename})' if orig_filename else ''}: {msg_clean[:180]}",
        resultado_final="respondido_financeiro",
        arquivo_referencia=orig_filename,
    )

    return {
        "status": "ok",
        "id_pedido": ticket.id_pedido,
        "status_operacional": ticket.status_operacional,
        "anexo_nome": orig_filename,
        "email_delivery": email_sent_info,
        "message": (
            f"Resposta enviada para {ticket.solicitante_nome}"
            + (f" com o anexo '{orig_filename}'." if orig_filename else ".")
        ),
    }


@app.get("/api/tickets/{id_pedido}/attachments/{anexo_id}")
def download_ticket_reply_attachment(
    id_pedido: str,
    anexo_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = db.query(TicketRequest).filter(TicketRequest.id_pedido == id_pedido).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
    if current_user.role == ROLE_REQUESTER and (ticket.solicitante_email or "").lower() != current_user.email.lower():
        raise HTTPException(status_code=403, detail="Acesso negado.")

    safe_id = Path(anexo_id).name
    if not safe_id.startswith(f"{id_pedido}_"):
        raise HTTPException(status_code=400, detail="Identificador de anexo inválido.")
    file_path = (_TICKET_ATTACHMENTS_DIR / safe_id).resolve()
    if not file_path.is_file() or not str(file_path).startswith(str(_TICKET_ATTACHMENTS_DIR.resolve())):
        raise HTTPException(status_code=404, detail="Anexo não encontrado.")

    return Response(
        content=file_path.read_bytes(),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{safe_id}"'},
    )


# ==============================================================================
# 6. Consulta Sanitizada de Comprovantes e Ficha Demonstrativa Individual
# ==============================================================================


def _can_user_access_cost_center(user: User, cc_code: Optional[str], db: Session) -> bool:
    if user.email.strip().lower() == settings.demo_admin_email.strip().lower():
        return True
    if not cc_code:
        return user.role in (ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)
    if cc_code == "CC-RH-02":
        # Regra 1: CC-RH-02 somente RH ou Finanças (mesmo para consulta!)
        return user.department in ALLOWED_FOLHA_AREAS or user.role == ROLE_FINANCE_ANALYST
    if user.role in (ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST):
        return True
    cc_row = db.query(CostCenter).filter(CostCenter.codigo == cc_code).first()
    if not cc_row:
        return False
    return user.department == cc_row.area_dona


@app.get("/api/receipts")
def search_sanitized_receipts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=5, le=100),
    protocolo: Optional[str] = None,
    fornecedor: Optional[str] = None,
    centro_custo: Optional[str] = None,
    data_pagamento: Optional[str] = None,
    forma: Optional[str] = None,
    origem_tipo: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    # Retorna exclusivamente registros canônicos íntegros e com protocolo válido emitível em ficha/PDF
    q = db.query(PaymentRecord).filter(
        PaymentRecord.is_canonical_version == True,  # noqa: E712
        PaymentRecord.is_usable == True,  # noqa: E712
        PaymentRecord.protocolo.isnot(None),
        PaymentRecord.protocolo != "",
    )

    # Regra 1 aplicada até na consulta: se o usuário não é de RH nem Finanças, oculta CC-RH-02 (exceto perfil Trainee de acesso total)
    can_see_rh02 = (
        current_user.department in ALLOWED_FOLHA_AREAS
        or current_user.role == ROLE_FINANCE_ANALYST
        or current_user.email.strip().lower() == settings.demo_admin_email.strip().lower()
    )
    if not can_see_rh02:
        q = q.filter(or_(PaymentRecord.centro_custo_efetivo != "CC-RH-02", PaymentRecord.centro_custo_efetivo.is_(None)))

    if protocolo and protocolo.strip():
        q = q.filter(PaymentRecord.protocolo.ilike(f"%{protocolo.strip()}%"))
    if fornecedor and fornecedor.strip():
        q = q.filter(PaymentRecord.fornecedor_canonico.ilike(f"%{fornecedor.strip()}%"))
    if centro_custo and centro_custo.strip() and centro_custo != "todos":
        q = q.filter(PaymentRecord.centro_custo_efetivo == centro_custo.strip().upper())
    if data_pagamento and data_pagamento.strip():
        q = q.filter(PaymentRecord.data_pagamento == data_pagamento.strip())
    if forma and forma != "todos":
        q = q.filter(PaymentRecord.forma_pagamento == forma.upper())
    if origem_tipo and origem_tipo != "todos":
        q = q.filter(PaymentRecord.origem_tipo == origem_tipo.lower())

    total = q.count()
    rows = q.order_by(PaymentRecord.protocolo.asc()).offset((page - 1) * page_size).limit(page_size).all()

    cc_query = db.query(CostCenter).order_by(CostCenter.codigo.asc()).all()
    available_ccs = [
        {"codigo": c.codigo, "area_dona": c.area_dona, "descricao": c.descricao}
        for c in cc_query
        if can_see_rh02 or c.codigo != "CC-RH-02"
    ]

    if protocolo or fornecedor or (centro_custo and centro_custo != "todos"):
        append_audit_event(
            db=db,
            protocolo_atendimento=f"CNS-{uuid.uuid4().hex[:8].upper()}",
            solicitante=current_user.email,
            ator_responsavel=current_user.email,
            canal_entrada="consulta_comprovantes",
            evento_tipo="CONSULTA_REGISTROS_SANITIZADOS",
            autorizacao_status="AUTORIZADO_RBAC",
            justificativa=f"Pesquisa sanitizada (protocolo={protocolo or '-'}, fornecedor={fornecedor or '-'}, cc={centro_custo or '-'}).",
            resultado_final=f"{len(rows)}_registros_retornados",
        )

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "available_filters": {
            "centros_custo": available_ccs,
            "formas_pagamento": ["PIX", "TED", "BOLETO", "DOC"],
            "origens": ["xml", "txt", "excel"],
        },
        "sanitization_notice": "Contas bancárias mascaradas aos 4 últimos dígitos; códigos de barras integralmente omitidos.",
        "items": [
            {
                "id": r.id,
                "protocolo": r.protocolo,
                "data_pagamento": r.data_pagamento,
                "valor": r.valor,
                "fornecedor": r.fornecedor_canonico or r.favorecido_original,
                "cnpj": r.cnpj,
                "centro_custo": r.centro_custo_efetivo,
                "centro_custo_herdado": r.centro_custo_herdado,
                "forma_pagamento": r.forma_pagamento,
                "conta_mascarada": scrub_sensitive_financial_text(r.conta_mascarada),
                "via": r.via,
                "has_multiple_vias": r.has_multiple_vias,
                "origem_tipo": r.origem_tipo,
                "arquivo_origem": r.arquivo_origem,
                "aba_origem": r.aba_origem,
                "linha_origem": r.linha_origem,
                "is_usable": r.is_usable,
            }
            for r in rows
        ],
    }


@app.get("/api/receipts/export-filtered-csv")
def export_filtered_receipts_csv(
    token: str = Query(...),
    db: Session = Depends(get_db),
):
    from sqlalchemy import func as sql_func

    try:
        decoded = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        if decoded.get("purpose") != "full_access_csv_export":
            raise ValueError("invalid_purpose")
        filters = decoded.get("filters") or {}
    except Exception:
        raise HTTPException(status_code=401, detail="Token de exportação inválido ou expirado.")

    q = db.query(PaymentRecord).filter(
        PaymentRecord.is_canonical_version == True,  # noqa: E712
        PaymentRecord.is_usable == True,  # noqa: E712
        PaymentRecord.protocolo.isnot(None),
        PaymentRecord.protocolo != "",
    )

    meses = filters.get("meses") or []
    data_exata = filters.get("data_exata")
    proto = filters.get("protocolo")
    cc_code = filters.get("centro_custo")
    areas = filters.get("areas") or []
    forn = filters.get("fornecedor")
    forma = filters.get("forma_pagamento")
    valor = filters.get("valor")

    has_non_2026 = any(not str(m).startswith("2026-") for m in meses) or (
        data_exata and not str(data_exata).startswith("2026-")
    )
    if not proto and not has_non_2026:
        q = q.filter(PaymentRecord.data_pagamento.like("2026-%"))
    if proto:
        q = q.filter(PaymentRecord.protocolo == proto)
    if data_exata:
        q = q.filter(PaymentRecord.data_pagamento == data_exata)
    elif meses:
        q = q.filter(sql_func.substr(PaymentRecord.data_pagamento, 1, 7).in_(meses))
    if cc_code:
        q = q.filter(PaymentRecord.centro_custo_efetivo == cc_code)
    elif areas:
        cc_rows = db.query(CostCenter).all()
        allowed_ccs = [c.codigo for c in cc_rows if any(c.area_dona.lower() == str(a).lower() for a in areas)]
        if allowed_ccs:
            q = q.filter(PaymentRecord.centro_custo_efetivo.in_(allowed_ccs))
    if forn:
        q = q.filter(
            or_(
                PaymentRecord.fornecedor_canonico.ilike(f"%{forn}%"),
                PaymentRecord.favorecido_original.ilike(f"%{forn}%"),
            )
        )
    if forma:
        q = q.filter(PaymentRecord.forma_pagamento == forma)
    if valor is not None and float(valor) > 0:
        v = float(valor)
        q = q.filter(PaymentRecord.valor.between(v - 0.05, v + 0.05))

    rows_db = q.order_by(PaymentRecord.data_pagamento.asc(), PaymentRecord.protocolo.asc()).limit(25000).all()
    headers = [
        "Protocolo", "Data Pagamento", "Fornecedor", "CNPJ", "Valor (R$)",
        "Meio Pagamento", "Conta Destino", "Centro de Custo", "Via", "Arquivo Origem"
    ]
    rows_out = [
        [
            r.protocolo,
            r.data_pagamento,
            r.fornecedor_canonico or r.favorecido_original or "",
            r.cnpj or "",
            f"{r.valor:.2f}",
            r.forma_pagamento or "",
            scrub_sensitive_financial_text(r.conta_mascarada or ""),
            r.centro_custo_efetivo or "",
            f"{r.via}ª via",
            r.arquivo_origem or "",
        ]
        for r in rows_db
    ]
    csv_bytes = export_to_csv_bytes(headers, rows_out)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="comprovantes_otto_ai.csv"'},
    )


@app.get("/api/receipts/{protocolo}/demo-sheet")
def download_demo_payment_sheet(
    protocolo: str,
    format: str = Query(default="pdf", pattern="^(pdf|json)$"),
    dl_token: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    proto_clean = protocolo.strip().upper()
    rec = (
        db.query(PaymentRecord)
        .filter(PaymentRecord.protocolo == proto_clean, PaymentRecord.is_canonical_version == True)  # noqa: E712
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Registro de pagamento não encontrado.")

    has_signed_chat_grant = _verify_receipt_download_token(dl_token, rec.protocolo)
    if current_user is None and not has_signed_chat_grant:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação obrigatória para acessar este recurso.",
        )

    if current_user is not None and not has_signed_chat_grant:
        if not _can_user_access_cost_center(current_user, rec.centro_custo_efetivo, db):
            append_audit_event(
                db=db,
                protocolo_atendimento=f"DL-BLK-{uuid.uuid4().hex[:8].upper()}",
                solicitante=f"{current_user.nome} ({current_user.department})",
                ator_responsavel=current_user.email,
                canal_entrada="download_ficha",
                evento_tipo="DOWNLOAD_FICHA_BLOQUEADO",
                autorizacao_status="BLOQUEADO_POLITICA_CC",
                justificativa=f"Tentativa sem permissão para centro de custo {rec.centro_custo_efetivo} ({rec.protocolo}).",
                resultado_final="acesso_negado_403",
                arquivo_referencia=rec.arquivo_origem,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acesso negado: sua área não possui autorização para consultar ou baixar este centro de custo.",
            )

    cc_row = db.query(CostCenter).filter(CostCenter.codigo == rec.centro_custo_efetivo).first()
    owner_area = cc_row.area_dona if cc_row else "Não identificada"
    actor_label = current_user.email if current_user else "chat_autorizado_token"
    requester_label = f"{current_user.nome} ({current_user.department})" if current_user else f"Chat Autorizado ({owner_area})"

    append_audit_event(
        db=db,
        protocolo_atendimento=f"DL-{uuid.uuid4().hex[:8].upper()}",
        solicitante=requester_label,
        ator_responsavel=actor_label,
        canal_entrada="download_ficha",
        evento_tipo="DOWNLOAD_FICHA_DEMONSTRATIVA_SANITIZADA",
        autorizacao_status="AUTORIZADO",
        justificativa=f"Emissão de ficha demonstrativa sanitizada do protocolo {rec.protocolo}.",
        resultado_final=f"emitido_{format}",
        arquivo_referencia=rec.arquivo_origem,
    )

    if format == "json":
        return {
            "titulo": DEMO_SHEET_TITLE,
            "aviso": "Extrato consolidado pelo OTTO AI com proteção automática de dados bancários (exibição limitada aos 4 últimos dígitos).",
            "protocolo": rec.protocolo,
            "fornecedor": rec.fornecedor_canonico or rec.favorecido_original,
            "cnpj": rec.cnpj,
            "data_pagamento": rec.data_pagamento,
            "valor": rec.valor,
            "forma_pagamento": rec.forma_pagamento,
            "conta_mascarada": scrub_sensitive_financial_text(rec.conta_mascarada),
            "centro_custo": rec.centro_custo_efetivo,
            "area_proprietaria": owner_area,
            "via": f"{rec.via}ª via",
            "arquivo_origem": rec.arquivo_origem,
            "aba_origem": rec.aba_origem,
            "linha_origem": rec.linha_origem,
        }

    pdf_bytes = generate_sanitized_demo_record_pdf(rec, owner_area)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="comprovante_{rec.protocolo}.pdf"'
        },
    )


# ==============================================================================
# 7. Riscos, Qualidade de Dados, Avaliação, Custos e Auditoria
# ==============================================================================


@app.get("/api/risks")
def get_risk_center(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    return compute_risk_center_summary(db)


@app.get("/api/data-quality")
def get_data_quality(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    dq_path = ROOT_DIR / "reports" / "data_quality_report.json"
    report_data = json.loads(dq_path.read_text(encoding="utf-8")) if dq_path.exists() else {}
    quarantine_samples = db.query(QuarantineRecord).order_by(QuarantineRecord.id.asc()).limit(30).all()
    metrics = db.query(DataQualityMetric).order_by(DataQualityMetric.quantidade.desc()).all()
    return {
        "summary": report_data,
        "defects": [
            {
                "id": m.id,
                "defeito": m.defeito,
                "origem": m.origem,
                "quantidade": m.quantidade,
                "tratamento": m.tratamento,
                "recuperados": m.recuperados,
                "nao_recuperados": m.nao_recuperados,
                "severidade": m.severidade,
            }
            for m in metrics
        ],
        "quarantine_samples": [
            {
                "origem_tipo": q.origem_tipo,
                "arquivo_origem": q.arquivo_origem,
                "linha_origem": q.linha_origem,
                "defeito_tipo": q.defeito_tipo,
                "detalhe": q.detalhe,
                "conteudo_sanitizado": q.conteudo_sanitizado,
            }
            for q in quarantine_samples
        ],
    }


@app.get("/api/evaluation")
def get_evaluation_metrics(
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    ev_path = ROOT_DIR / "reports" / "evaluation_report.json"
    if not ev_path.exists():
        return {"available": False}
    data = json.loads(ev_path.read_text(encoding="utf-8"))
    data["available"] = True
    return data


@app.get("/api/costs")
def get_ai_costs(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    return compute_ai_costs_report(db)


_CURATED_FINANCE_DECISIONS_HISTORY: List[Dict[str, Any]] = [
    {
        "id": "HIST-12",
        "data_hora": "17/12/2026 17:42",
        "id_pedido": "PED-0014",
        "solicitante": "Aline Barros",
        "area_solicitante": "Tech",
        "fornecedor": "Folha de Pagamento (CC-RH-02)",
        "decisao": "negado",
        "responsavel": "Beatriz Nogueira · Coord. Financeira",
        "justificativa": "Negado: comprovantes da Folha de Pagamento (CC-RH-02) são liberados apenas para solicitantes de RH e Finanças.",
    },
    {
        "id": "HIST-11",
        "data_hora": "17/12/2026 16:18",
        "id_pedido": "PED-0089",
        "solicitante": "Renata Costa",
        "area_solicitante": "RH",
        "fornecedor": "Vanguarda Treinamentos S.A. · CC-RH-04",
        "decisao": "aprovado",
        "responsavel": "Leonardo Prado · Analista Financeiro",
        "justificativa": "Aprovado: comprovante localizado na conciliação complementar do Itaú após conferência de CNPJ; PDF com conta mascarada enviado à solicitante.",
    },
    {
        "id": "HIST-10",
        "data_hora": "17/12/2026 15:05",
        "id_pedido": "PED-0142",
        "solicitante": "Henrique Sales",
        "area_solicitante": "Jurídico",
        "fornecedor": "Cometa Telecom ME · CC-COM-03",
        "decisao": "negado",
        "responsavel": "Marcos Tavares · Analista Sênior",
        "justificativa": "Negado: o centro de custo CC-COM-03 pertence à área Comercial. Solicitante orientado a alinhar a retirada diretamente com a área dona.",
    },
    {
        "id": "HIST-09",
        "data_hora": "17/12/2026 14:27",
        "id_pedido": "PED-0215",
        "solicitante": "Bruno Teixeira",
        "area_solicitante": "Comercial",
        "fornecedor": "Cerrado Serviços Ltda · CC-COM-01",
        "decisao": "aprovado",
        "responsavel": "Gabriel Fregolente · Trainee",
        "justificativa": "Aprovado: liquidação via TED de R$ 18.420,00 confirmada no lote vespertino; comprovante anexado manualmente ao chamado.",
    },
    {
        "id": "HIST-08",
        "data_hora": "17/12/2026 11:50",
        "id_pedido": "PED-0308",
        "solicitante": "Camila Rocha",
        "area_solicitante": "Marketing",
        "fornecedor": "Estrela Telecom Ltda · CC-TEC-08",
        "decisao": "negado",
        "responsavel": "Leonardo Prado · Analista Financeiro",
        "justificativa": "Negado: despesa vinculada ao centro de custo de infraestrutura de Tech (CC-TEC-08), sem autorização para envio ao time de Marketing.",
    },
    {
        "id": "HIST-07",
        "data_hora": "16/12/2026 18:10",
        "id_pedido": "PED-0419",
        "solicitante": "Tatiana Gomes",
        "area_solicitante": "Produtos",
        "fornecedor": "Bússola Tecnologia S.A. · CC-PRD-02",
        "decisao": "aprovado",
        "responsavel": "Beatriz Nogueira · Coord. Financeira",
        "justificativa": "Aprovado: diferença de centavos decorrente de retenção de ISS validada na nota fiscal; 2ª via atualizada enviada à solicitante.",
    },
    {
        "id": "HIST-06",
        "data_hora": "16/12/2026 16:33",
        "id_pedido": "PED-0531",
        "solicitante": "Diego Martins",
        "area_solicitante": "Facilities",
        "fornecedor": "Folha de Pagamento (CC-RH-02)",
        "decisao": "negado",
        "responsavel": "Beatriz Nogueira · Coord. Financeira",
        "justificativa": "Negado por política de governança: acesso a documentos de folha salarial bloqueado para áreas fora de RH e Finanças.",
    },
    {
        "id": "HIST-05",
        "data_hora": "16/12/2026 14:02",
        "id_pedido": "PED-0674",
        "solicitante": "Patrícia Lemos",
        "area_solicitante": "Jurídico",
        "fornecedor": "Alvorada Consultoria S.A. · CC-JUR-02",
        "decisao": "aprovado",
        "responsavel": "Marcos Tavares · Analista Sênior",
        "justificativa": "Aprovado: pagamento de honorários processado em conta custódia localizado e encaminhado em PDF sem código de barras.",
    },
    {
        "id": "HIST-04",
        "data_hora": "16/12/2026 10:45",
        "id_pedido": "PED-0790",
        "solicitante": "Fábio Cunha",
        "area_solicitante": "Comercial",
        "fornecedor": "Horizonte Logística Ltda · CC-COM-05",
        "decisao": "negado",
        "responsavel": "Leonardo Prado · Analista Financeiro",
        "justificativa": "Negado: boleto consultado encontra-se agendado para o próximo vencimento bancário, ainda sem comprovante de liquidação.",
    },
    {
        "id": "HIST-03",
        "data_hora": "15/12/2026 17:19",
        "id_pedido": "PED-0912",
        "solicitante": "Larissa Duarte",
        "area_solicitante": "Marketing",
        "fornecedor": "Orbital Produções S.A. · CC-MKT-05",
        "decisao": "aprovado",
        "responsavel": "Gabriel Fregolente · Trainee",
        "justificativa": "Aprovado: titularidade da área de Marketing confirmada para fornecedor recém-homologado; comprovante PIX enviado.",
    },
    {
        "id": "HIST-02",
        "data_hora": "15/12/2026 15:11",
        "id_pedido": "PED-1044",
        "solicitante": "Rafael Menezes",
        "area_solicitante": "Tech",
        "fornecedor": "Delta Construções Ltda · CC-FAC-01",
        "decisao": "negado",
        "responsavel": "Marcos Tavares · Analista Sênior",
        "justificativa": "Negado: comprovante referente à manutenção predial sob responsabilidade exclusiva da área de Facilities (CC-FAC-01).",
    },
    {
        "id": "HIST-01",
        "data_hora": "15/12/2026 11:24",
        "id_pedido": "PED-1188",
        "solicitante": "Vanessa Lopes",
        "area_solicitante": "Finanças",
        "fornecedor": "Folha de Pagamento (CC-RH-02)",
        "decisao": "aprovado",
        "responsavel": "Beatriz Nogueira · Coord. Financeira",
        "justificativa": "Aprovado: solicitante integrante da equipe de Finanças com alçada autorizada para conciliação da folha salarial.",
    },
]


@app.get("/api/governance/decisions-history")
def list_finance_decisions_history(
    decisao: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    """Histórico executivo de aprovações, negativas e tratativas humanas do time Financeiro."""
    live_rows = db.query(HumanApproval).order_by(HumanApproval.id.desc()).limit(50).all()
    combined: List[Dict[str, Any]] = []

    for a in live_rows:
        t = db.query(TicketRequest).filter(TicketRequest.id_pedido == a.id_pedido).first()
        raw_j = a.justificativa or ""
        msg_clean = raw_j
        anexo_nome = None
        if raw_j.startswith("{") and '"mensagem"' in raw_j:
            try:
                parsed = json.loads(raw_j)
                msg_clean = parsed.get("mensagem") or ""
                anexo_nome = parsed.get("anexo_nome")
            except Exception:
                pass
        if anexo_nome:
            msg_clean = f"{msg_clean} (Anexo enviado: {anexo_nome})"

        dec_norm = "negado" if a.decisao_humana in ("rejeitado", "negado") else "aprovado"
        forn_lbl = (t.fornecedor_identificado if t else None) or "Análise manual"
        if t and t.centro_custo_identificado:
            forn_lbl = f"{forn_lbl} · {t.centro_custo_identificado}"

        combined.append(
            {
                "id": f"LIVE-{a.id}",
                "data_hora": a.created_at.strftime("%d/%m/%Y %H:%M") if a.created_at else "Agora",
                "id_pedido": a.id_pedido,
                "solicitante": t.solicitante_nome if t else "Colaborador",
                "area_solicitante": t.solicitante_area if t else "—",
                "fornecedor": forn_lbl,
                "decisao": dec_norm,
                "responsavel": a.aprovador_nome,
                "justificativa": msg_clean,
            }
        )

    combined.extend(_CURATED_FINANCE_DECISIONS_HISTORY)

    if decisao and decisao != "todos":
        combined = [item for item in combined if item["decisao"] == decisao.lower()]
    if search and search.strip():
        q_low = search.strip().lower()
        combined = [
            item
            for item in combined
            if q_low in item["id_pedido"].lower()
            or q_low in item["solicitante"].lower()
            or q_low in item["fornecedor"].lower()
            or q_low in item["responsavel"].lower()
            or q_low in item["justificativa"].lower()
        ]

    return {
        "total": len(combined),
        "aprovados": sum(1 for x in combined if x["decisao"] == "aprovado"),
        "negados": sum(1 for x in combined if x["decisao"] == "negado"),
        "items": combined,
    }


@app.get("/api/audit")
def list_audit_events(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=5, le=100),
    evento_tipo: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    q = db.query(AuditEvent)
    if evento_tipo and evento_tipo != "todos":
        q = q.filter(AuditEvent.evento_tipo == evento_tipo)
    if search and search.strip():
        t = f"%{search.strip()}%"
        q = q.filter(
            or_(
                AuditEvent.protocolo_atendimento.ilike(t),
                AuditEvent.id_pedido.ilike(t),
                AuditEvent.solicitante.ilike(t),
                AuditEvent.justificativa.ilike(t),
            )
        )
    total = q.count()
    rows = q.order_by(AuditEvent.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    distinct_types = sorted([r[0] for r in db.query(AuditEvent.evento_tipo).distinct().all() if r[0]])
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "event_types": distinct_types,
        "items": [
            {
                "id": e.id,
                "protocolo_atendimento": e.protocolo_atendimento,
                "id_pedido": e.id_pedido,
                "solicitante": e.solicitante,
                "ator_responsavel": e.ator_responsavel,
                "canal_entrada": e.canal_entrada,
                "evento_tipo": e.evento_tipo,
                "decisao_ia_original": e.decisao_ia_original,
                "regras_acionadas": e.regras_acionadas,
                "autorizacao_status": e.autorizacao_status,
                "decisao_humana": e.decisao_humana,
                "justificativa": e.justificativa,
                "resultado_final": e.resultado_final,
                "arquivo_referencia": e.arquivo_referencia,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in rows
        ],
    }


# ==============================================================================
# 8. Simulador de Políticas e Governança Versionada (Restrito: Finance Admin)
# ==============================================================================


@app.get("/api/simulator/presets")
def simulator_presets(
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN)),
) -> Dict[str, Any]:
    return {"scenarios": PRESET_SCENARIOS}


@app.post("/api/simulator/run")
def simulator_run(
    payload: SimulationPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_FINANCE_ADMIN)),
) -> Dict[str, Any]:
    if runtime.policy_engine is None:
        reload_runtime_engine()
    outcome = run_policy_simulation(
        engine=runtime.policy_engine,
        solicitante_nome=payload.solicitante_nome,
        solicitante_email=payload.solicitante_email,
        solicitante_area=payload.solicitante_area,
        texto=payload.texto,
        require_human_approval=payload.require_human_approval,
    )
    append_audit_event(
        db=db,
        protocolo_atendimento=f"SIM-{uuid.uuid4().hex[:8].upper()}",
        solicitante=f"{payload.solicitante_nome} ({payload.solicitante_area})",
        ator_responsavel=current_user.email,
        canal_entrada="simulador_politicas",
        evento_tipo="SIMULACAO_POLITICA_ISOLADA",
        decisao_ia_original=outcome.acao,
        regras_acionadas=outcome.regras_acionadas,
        autorizacao_status="SIMULACAO_SEM_EFEITO_PRODUTIVO",
        justificativa=f"Cenário simulado: {outcome.justificativa}",
        resultado_final=outcome.acao,
    )
    return {
        "simulated": True,
        "policy_mutated": False,
        "acao": outcome.acao,
        "protocolo": outcome.protocolo,
        "arquivo": outcome.arquivo,
        "justificativa": outcome.justificativa,
        "resposta_rascunho": outcome.resposta_rascunho,
        "dados_extraidos": outcome.dados_extraidos,
        "regras_acionadas": outcome.regras_acionadas,
        "autorizacao_valida": outcome.autorizacao_valida,
        "requer_aprovacao_humana": outcome.requer_aprovacao_humana,
        "candidatos": outcome.candidatos_internos[:10],
    }


@app.get("/api/policies")
def list_policy_versions(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN)),
) -> Dict[str, Any]:
    versions = db.query(PolicyVersion).order_by(PolicyVersion.id.desc()).all()
    return {
        "current_parameters": {
            "require_human_approval": settings.require_human_approval,
            "avg_manual_minutes_per_ticket": settings.avg_manual_minutes_per_ticket,
            "immutable_security_rules": [
                "Regra 1: CC-RH-02 exclusivo para RH e Finanças",
                "Regra 2: Centro de custo restrito à área proprietária",
                "Regra 3: Pagamentos distintos exigem complementação; entre vias vale 2ª via",
                "Regra 4: Conta mascarada em 4 dígitos; código de barras nunca exposto",
                "Regra 5: Sem comprovante -> escalar",
                "Regra 6: Informação mínima obrigatória",
            ],
        },
        "versions": [
            {
                "id": v.id,
                "versao": v.versao,
                "parametros": json.loads(v.parametros_json),
                "alterado_por": v.alterado_por,
                "justificativa": v.justificativa,
                "ativo": v.ativo,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in versions
        ],
    }


@app.post("/api/policies/update")
def update_operational_policy_parameters(
    payload: PolicyUpdatePayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_FINANCE_ADMIN)),
) -> Dict[str, Any]:
    """
    Atualiza parâmetros operacionais permitidos (aprovação humana obrigatória e premissa de SLA)
    com versionamento explícito e auditoria, sem permitir desativar as 6 regras de segurança.
    """
    count = db.query(PolicyVersion).count()
    new_ver = f"v1.0.{count}"
    for prev in db.query(PolicyVersion).filter(PolicyVersion.ativo == True).all():  # noqa: E712
        prev.ativo = False

    settings.require_human_approval = payload.require_human_approval
    settings.avg_manual_minutes_per_ticket = payload.avg_manual_minutes_per_ticket

    params = {
        "require_human_approval": settings.require_human_approval,
        "avg_manual_minutes_per_ticket": settings.avg_manual_minutes_per_ticket,
        "cc_rh_02_allowed_areas": sorted(ALLOWED_FOLHA_AREAS),
        "bank_account_last_digits": 4,
        "expose_boleto_barcode": False,
    }
    pv = PolicyVersion(
        versao=new_ver,
        parametros_json=json.dumps(params, ensure_ascii=False),
        alterado_por=current_user.email,
        justificativa=scrub_sensitive_financial_text(payload.justificativa),
        ativo=True,
    )
    db.add(pv)
    db.commit()

    append_audit_event(
        db=db,
        protocolo_atendimento=f"POL-{new_ver.upper()}",
        solicitante=current_user.email,
        ator_responsavel=current_user.email,
        canal_entrada="governanca_politicas",
        evento_tipo="NOVA_VERSAO_PARAMETROS_POLITICA",
        autorizacao_status="AUTORIZADO_ADMIN",
        justificativa=f"{new_ver}: {payload.justificativa}",
        resultado_final="politica_versionada",
    )
    return {"versao": new_ver, "parametros": params}


# ==============================================================================
# 9. Feedback Humano (Fila de Melhoria Contínua — Sem Mutação Automática)
# ==============================================================================


@app.post("/api/feedback")
def submit_feedback(
    payload: FeedbackPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    ticket = db.query(TicketRequest).filter(TicketRequest.id_pedido == payload.id_pedido).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Solicitação referenciada não encontrada.")

    entry = FeedbackEntry(
        id_pedido=payload.id_pedido,
        avaliacao=payload.avaliacao,
        categoria_erro=payload.categoria_erro,
        justificativa=scrub_sensitive_financial_text(payload.justificativa),
        sugestao_melhoria=scrub_sensitive_financial_text(payload.sugestao_melhoria or ""),
        autor_email=current_user.email,
        status_fila="em_analise_curadoria",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)

    append_audit_event(
        db=db,
        protocolo_atendimento=ticket.protocolo_atendimento,
        id_pedido=ticket.id_pedido,
        solicitante=ticket.solicitante_nome,
        ator_responsavel=current_user.email,
        canal_entrada="feedback_humano",
        evento_tipo="FEEDBACK_REGISTRADO_FILA_MELHORIA",
        decisao_ia_original=ticket.decisao_ia,
        autorizacao_status="REGISTRADO_SEM_AUTO_MUTACAO",
        justificativa=f"[{payload.avaliacao}] {payload.justificativa}",
        resultado_final="fila_melhoria",
    )
    return {
        "id": entry.id,
        "status_fila": entry.status_fila,
        "auto_updated_rules": False,
        "message": "Feedback registrado na fila de curadoria humana (as regras ativas não são alteradas automaticamente).",
    }


@app.get("/api/feedback")
def list_feedback(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    rows = db.query(FeedbackEntry).order_by(FeedbackEntry.id.desc()).limit(100).all()
    return {
        "items": [
            {
                "id": f.id,
                "id_pedido": f.id_pedido,
                "avaliacao": f.avaliacao,
                "categoria_erro": f.categoria_erro,
                "justificativa": f.justificativa,
                "sugestao_melhoria": f.sugestao_melhoria,
                "autor_email": f.autor_email,
                "status_fila": f.status_fila,
                "created_at": f.created_at.isoformat() if f.created_at else None,
            }
            for f in rows
        ]
    }


# ==============================================================================
# 10. Relatórios e Exportação Sanitizada (CSV, XLSX, PDF)
# ==============================================================================


@app.get("/api/reports/export")
def export_report(
    report_type: str = Query(
        ...,
        pattern="^(solicitacoes|produtividade|qualidade_dados|riscos|auditoria|avaliacao|custos_ia)$",
    ),
    format: str = Query(..., pattern="^(csv|xlsx|pdf)$"),
    periodo: Optional[str] = None,
    departamento: Optional[str] = None,
    fornecedor: Optional[str] = None,
    decisao: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
):
    # Relatórios de auditoria e custos restritos a Finance Admin quando desejado, ou ambos analista/admin;
    # garantimos registro completo na auditoria.
    title, headers, rows = build_report_rows(
        db=db,
        report_type=report_type,
        periodo=periodo,
        departamento=departamento,
        fornecedor=fornecedor,
        decisao=decisao,
    )

    append_audit_event(
        db=db,
        protocolo_atendimento=f"EXP-{uuid.uuid4().hex[:8].upper()}",
        solicitante=current_user.email,
        ator_responsavel=current_user.email,
        canal_entrada="exportacao_relatorios",
        evento_tipo=f"EXPORTACAO_{report_type.upper()}_{format.upper()}",
        autorizacao_status="AUTORIZADO_SANITIZADO",
        justificativa=f"Exportação sanitizada do relatório '{report_type}' em formato {format.upper()} ({len(rows)} linhas).",
        resultado_final="exportado",
    )

    filename = f"otto_ai_{report_type}.{format}"
    if format == "csv":
        return Response(
            content=export_to_csv_bytes(headers, rows),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    if format == "xlsx":
        return Response(
            content=export_to_xlsx_bytes(title, headers, rows),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    return Response(
        content=export_to_pdf_bytes(title, headers, rows),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ==============================================================================
# 11. Integrações Opcionais (E-mail Controlado Sandbox & Slack) + Upload Guard
# ==============================================================================


@app.get("/api/integrations/status")
def integrations_status() -> Dict[str, Any]:
    return {
        "slack": get_slack_integration_status(),
        "email": {
            "enabled": settings.email_enabled,
            "outbound_mode": "sandbox_draft" if settings.email_sandbox_outbound else "smtp_enabled",
            "target_alias": settings.email_target_plus_alias,
            "account_user": settings.email_account_user,
            "app_password_configured": bool(settings.email_app_password),
            "poller_last_check_at": runtime.email_poller.last_check_at if runtime.email_poller else None,
            "poller_last_error": runtime.email_poller.last_error if runtime.email_poller else None,
            "poller_processed_count": runtime.email_poller.processed_count if runtime.email_poller else 0,
            "allowed_recipients": settings.email_allowed_recipients,
            "allowed_test_senders": settings.email_allowed_test_senders,
            "imap_folder": settings.email_imap_folder,
        },
    }


@app.post("/api/integrations/email/test")
def run_controlled_email_test(
    payload: EmailTestPayload,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    if runtime.policy_engine is None:
        reload_runtime_engine()
    if payload.preset == "8.2_identificado":
        raw_msg = SAMPLE_EMAIL_8_2_IDENTIFIED
    elif payload.preset == "8.3_insuficiente":
        raw_msg = SAMPLE_EMAIL_8_3_INSUFFICIENT
    elif payload.raw_rfc822:
        raw_msg = payload.raw_rfc822
    else:
        raise HTTPException(status_code=400, detail="Informe um preset de teste (8.2_identificado ou 8.3_insuficiente) ou raw_rfc822.")

    return process_inbound_rfc822_email(raw_rfc822=raw_msg, db=db, engine=runtime.policy_engine)


@app.post("/api/integrations/slack/events")
def receive_slack_event(
    payload: Dict[str, Any],
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    if payload.get("type") == "url_verification":
        return {"challenge": payload.get("challenge")}
    if runtime.policy_engine is None:
        reload_runtime_engine()
    ev = payload.get("event", payload)
    return handle_slack_app_mention_event(event_payload=ev, db=db, engine=runtime.policy_engine)


@app.post("/api/upload/validate")
async def validate_uploaded_file(
    file: UploadFile = File(...),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN, ROLE_FINANCE_ANALYST)),
) -> Dict[str, Any]:
    """Proteção contra arquivos maliciosos, executáveis, path traversal e excesso de tamanho (Seção 12)."""
    allowed_exts = {".xml", ".txt", ".csv", ".xlsx", ".eml", ".json"}
    fname = Path(file.filename or "").name
    if ".." in (file.filename or "") or "/" in (file.filename or "") or "\\" in (file.filename or ""):
        raise HTTPException(status_code=400, detail="Nome de arquivo inválido (tentativa de path traversal bloqueada).")
    ext = Path(fname).suffix.lower()
    if ext not in allowed_exts:
        raise HTTPException(status_code=400, detail=f"Extensão '{ext}' bloqueada pela política de segurança.")

    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Arquivo excede o limite seguro de 5 MB.")

    # Bloqueia assinaturas binárias executáveis (MZ / ELF / scripts disfarçados)
    if content.startswith(b"MZ") or content.startswith(b"\x7fELF") or b"<script" in content[:2048].lower():
        raise HTTPException(status_code=400, detail="Assinatura potencialmente maliciosa detectada e bloqueada.")

    return {
        "valid": True,
        "filename": fname,
        "size_bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }


# ==============================================================================
# 12. Gestão de Usuários Demonstrativos (Restrito: Finance Admin)
# ==============================================================================


@app.get("/api/users")
def list_demo_users(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_FINANCE_ADMIN)),
) -> Dict[str, Any]:
    users = (
        db.query(User)
        .filter(User.is_active == True)  # noqa: E712
        .order_by(User.id.asc())
        .all()
    )
    return {
        "items": [
            {
                "id": u.id,
                "email": u.email,
                "nome": u.nome,
                "role": u.role,
                "department": u.department,
                "badge_label": (u.badge_label or "").replace("Acesso demonstrativo", "").strip(" |·"),
                "is_active": u.is_active,
            }
            for u in users
        ]
    }


@app.post("/api/users")
def create_demo_user(
    payload: DemoUserCreatePayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_FINANCE_ADMIN)),
) -> Dict[str, Any]:
    email_l = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == email_l).first()
    role_title = (
        "Administrador Financeiro"
        if payload.role == ROLE_FINANCE_ADMIN
        else ("Analista Financeiro" if payload.role == ROLE_FINANCE_ANALYST else "Solicitante")
    )
    if existing:
        if existing.is_active:
            raise HTTPException(status_code=409, detail="Já existe um usuário ativo com este e-mail.")
        existing.nome = payload.nome.strip()
        existing.password_hash = hash_password(payload.password)
        existing.role = payload.role
        existing.department = payload.department.strip()
        existing.badge_label = f"{role_title} · {payload.department.strip()}"
        existing.is_active = True
        db.commit()
        db.refresh(existing)
        return {"id": existing.id, "email": existing.email, "role": existing.role, "department": existing.department}

    u = User(
        email=email_l,
        nome=payload.nome.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        department=payload.department.strip(),
        badge_label=f"{role_title} · {payload.department.strip()}",
        is_demo_account=True,
        is_active=True,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    append_audit_event(
        db=db,
        protocolo_atendimento=f"USR-{u.id:04d}",
        solicitante=email_l,
        ator_responsavel=current_user.email,
        canal_entrada="gestao_usuarios",
        evento_tipo="USUARIO_CRIADO",
        autorizacao_status="AUTORIZADO_ADMIN",
        justificativa=f"Usuário cadastrado no painel financeiro com perfil {role_title} ({u.department}).",
        resultado_final="ativo",
    )
    return {"id": u.id, "email": u.email, "role": u.role, "department": u.department}


@app.delete("/api/users/{user_id}")
def delete_panel_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_FINANCE_ADMIN)),
) -> Dict[str, Any]:
    if user_id == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="Não é permitido excluir o seu próprio usuário conectado.",
        )
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    removed_email = target.email
    removed_name = target.nome
    db.delete(target)
    db.commit()

    append_audit_event(
        db=db,
        protocolo_atendimento=f"USR-DEL-{user_id:04d}",
        solicitante=removed_email,
        ator_responsavel=current_user.email,
        canal_entrada="gestao_usuarios",
        evento_tipo="USUARIO_EXCLUIDO",
        autorizacao_status="AUTORIZADO_ADMIN",
        justificativa=f"Acesso de {removed_name} ({removed_email}) removido do painel financeiro.",
        resultado_final="excluido",
    )
    return {"status": "ok", "deleted_id": user_id, "message": f"Usuário {removed_name} removido com sucesso."}


# ==============================================================================
# Servir build estático do Frontend opcionalmente em execução unificada
# ==============================================================================
_FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
if _FRONTEND_DIST.exists():
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    if (_FRONTEND_DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(_FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Endpoint não encontrado.")
        target = (_FRONTEND_DIST / full_path).resolve()
        if target.is_file() and str(target).startswith(str(_FRONTEND_DIST.resolve())):
            return FileResponse(str(target))
        return FileResponse(str(_FRONTEND_DIST / "index.html"))

