from datetime import datetime, timedelta, timezone
from typing import Callable, List, Optional
import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.models import RegisteredRequester, User
from backend.normalization.normalizers import strip_accents

bearer_scheme = HTTPBearer(auto_error=False)

ROLE_FINANCE_ADMIN = "finance_admin"
ROLE_FINANCE_ANALYST = "finance_analyst"
ROLE_REQUESTER = "requester"


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": user.email,
        "uid": user.id,
        "role": user.role,
        "dept": user.department,
        "name": user.nome,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão expirada. Faça login novamente.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token de autenticação inválido.")


def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if creds is None or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação obrigatória para acessar este recurso.",
        )
    payload = decode_access_token(creds.credentials)
    email = payload.get("sub")
    user = db.query(User).filter(User.email == email, User.is_active == True).first()  # noqa: E712
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário inativo ou não encontrado.")
    return user


def get_optional_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if creds is None or not creds.credentials:
        return None
    try:
        payload = decode_access_token(creds.credentials)
        email = payload.get("sub")
        return db.query(User).filter(User.email == email, User.is_active == True).first()  # noqa: E712
    except HTTPException:
        return None


def require_roles(*allowed_roles: str) -> Callable:
    def _dep(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Acesso negado: seu perfil ({current_user.role}) não possui permissão para esta operação.",
            )
        return current_user

    return _dep


def seed_demo_users_if_enabled(db: Session) -> None:
    """
    Cria usuários locais demonstrativos a partir de variáveis de ambiente locais (.env),
    armazenando exclusivamente hash bcrypt no banco e preservando intacto o cadastro original do case.
    """
    if settings.env == "production" or not settings.enable_demo_users:
        return
    if not settings.demo_admin_password:
        return

    pwd_hash = hash_password(settings.demo_admin_password)

    demo_accounts = [
        {
            "email": settings.demo_admin_email.lower(),
            "nome": "Gabriel Fregolente",
            "role": ROLE_FINANCE_ADMIN,
            "department": "Trainee",
            "badge_label": "Trainee",
        },
        {
            "email": "analista.financeiro@empresa-ficticia.example",
            "nome": "Leonardo Prado",
            "role": ROLE_FINANCE_ANALYST,
            "department": "Finanças",
            "badge_label": "Finance Analyst · Finanças",
        },
        {
            "email": "aline.barros@empresa-ficticia.example",
            "nome": "Aline Barros",
            "role": ROLE_REQUESTER,
            "department": "Tech",
            "badge_label": "Solicitante · Tech",
        },
        {
            "email": "camila.rocha@empresa-ficticia.example",
            "nome": "Camila Rocha",
            "role": ROLE_REQUESTER,
            "department": "Marketing",
            "badge_label": "Solicitante · Marketing",
        },
        {
            "email": "renata.costa@empresa-ficticia.example",
            "nome": "Renata Costa",
            "role": ROLE_REQUESTER,
            "department": "RH",
            "badge_label": "Solicitante · RH",
        },
    ]

    for acc in demo_accounts:
        existing = db.query(User).filter(User.email == acc["email"]).first()
        if not existing:
            db.add(
                User(
                    email=acc["email"],
                    nome=acc["nome"],
                    password_hash=pwd_hash,
                    role=acc["role"],
                    department=acc["department"],
                    badge_label=acc["badge_label"],
                    is_demo_account=True,
                    is_active=True,
                )
            )
        else:
            existing.password_hash = pwd_hash
            existing.badge_label = acc["badge_label"]
            if acc["email"] == settings.demo_admin_email.lower():
                existing.department = "Trainee"

    # Registra solicitante demonstrativo separado (is_demo_only=True) para testes controlados de chat/e-mail
    # sem contaminar os 24 solicitantes oficiais nem as 7.800 predições.
    for demo_email in [settings.demo_admin_email.lower(), "gabrielfregolente2013@gmail.com"]:
        existing_req = db.query(RegisteredRequester).filter(RegisteredRequester.email == demo_email).first()
        if not existing_req:
            db.add(
                RegisteredRequester(
                    nome="Gabriel Fregolente",
                    nome_normalizado=strip_accents("Gabriel Fregolente").upper(),
                    email=demo_email,
                    area="Tech",
                    id_slack=None,
                    is_demo_only=True,
                )
            )
    db.commit()
