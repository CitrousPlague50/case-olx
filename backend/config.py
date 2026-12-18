import os
from pathlib import Path
from dataclasses import dataclass, field


def _load_dotenv_file(dotenv_path: Path) -> None:
    """Carrega variáveis de ambiente do arquivo .env local sem sobrescrever variáveis já definidas."""
    if not dotenv_path.exists():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


ROOT_DIR = Path(__file__).resolve().parent.parent
_load_dotenv_file(ROOT_DIR / ".env")


def _parse_bool(val: str, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "sim", "on")


@dataclass
class Settings:
    env: str = field(default_factory=lambda: os.getenv("OTTO_ENV", "development").strip().lower())
    base_data_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("OTTO_BASE_DATA_DIR", str(ROOT_DIR / "base_candidato" / "base_candidato"))
        ).resolve()
    )
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "OTTO_DATABASE_URL", f"sqlite:///{(ROOT_DIR / 'data' / 'otto_ai.db').as_posix()}"
        )
    )
    jwt_secret: str = field(
        default_factory=lambda: os.getenv(
            "OTTO_JWT_SECRET", "dev-only-ephemeral-secret-change-in-production-0123456789"
        )
    )
    jwt_expire_minutes: int = field(
        default_factory=lambda: int(os.getenv("OTTO_JWT_EXPIRE_MINUTES", "480"))
    )

    enable_demo_users: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("OTTO_ENABLE_DEMO_USERS", "true"), True)
    )
    demo_admin_email: str = field(
        default_factory=lambda: os.getenv("OTTO_DEMO_ADMIN_EMAIL", "gabrielfregolente@olx.com").strip()
    )
    demo_admin_password: str = field(
        default_factory=lambda: os.getenv("OTTO_DEMO_ADMIN_PASSWORD", "")
    )

    require_human_approval: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("OTTO_REQUIRE_HUMAN_APPROVAL", "false"), False)
    )
    avg_manual_minutes_per_ticket: float = field(
        default_factory=lambda: float(os.getenv("OTTO_AVG_MANUAL_MINUTES_PER_TICKET", "5.0"))
    )

    # LLM / IA Econômica Opcional
    llm_enabled: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("OTTO_LLM_ENABLED", "false"), False)
    )
    llm_provider: str = field(
        default_factory=lambda: os.getenv("OTTO_LLM_PROVIDER", "none").strip().lower()
    )
    llm_model: str = field(
        default_factory=lambda: os.getenv("OTTO_LLM_MODEL", "").strip()
    )
    llm_api_key: str = field(
        default_factory=lambda: os.getenv("OTTO_LLM_API_KEY", "").strip()
    )
    llm_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("OTTO_LLM_TIMEOUT_SECONDS", "8.0"))
    )
    llm_max_retries: int = field(
        default_factory=lambda: int(os.getenv("OTTO_LLM_MAX_RETRIES", "1"))
    )
    llm_max_tokens_per_request: int = field(
        default_factory=lambda: int(os.getenv("OTTO_LLM_MAX_TOKENS_PER_REQUEST", "600"))
    )
    llm_budget_brl: float = field(
        default_factory=lambda: float(os.getenv("OTTO_LLM_BUDGET_BRL", "50.0"))
    )
    usd_to_brl_rate: float = field(
        default_factory=lambda: float(os.getenv("OTTO_USD_TO_BRL_RATE", "5.80"))
    )

    # E-mail Opcional
    email_enabled: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("OTTO_EMAIL_ENABLED", "false"), False)
    )
    email_sandbox_outbound: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("OTTO_EMAIL_SANDBOX_OUTBOUND", "true"), True)
    )
    email_allowed_recipients: list[str] = field(
        default_factory=lambda: [
            e.strip().lower()
            for e in os.getenv(
                "OTTO_EMAIL_ALLOWED_RECIPIENTS",
                "gabriel.fregolente+1@kolab.com.br,gabriel.fregolente@kolab.com.br",
            ).split(",")
            if e.strip()
        ]
    )
    email_allowed_test_senders: list[str] = field(
        default_factory=lambda: [
            e.strip().lower()
            for e in os.getenv(
                "OTTO_EMAIL_ALLOWED_TEST_SENDERS",
                "gabrielfregolente2013@gmail.com",
            ).split(",")
            if e.strip()
        ]
    )
    email_imap_host: str = field(
        default_factory=lambda: os.getenv("OTTO_EMAIL_IMAP_HOST", "imap.gmail.com").strip()
    )
    email_imap_port: int = field(
        default_factory=lambda: int(os.getenv("OTTO_EMAIL_IMAP_PORT", "993"))
    )
    email_smtp_host: str = field(
        default_factory=lambda: os.getenv("OTTO_EMAIL_SMTP_HOST", "smtp.gmail.com").strip()
    )
    email_smtp_port: int = field(
        default_factory=lambda: int(os.getenv("OTTO_EMAIL_SMTP_PORT", "465"))
    )
    email_account_user: str = field(
        default_factory=lambda: os.getenv("OTTO_EMAIL_ACCOUNT_USER", "gabriel.fregolente@kolab.com.br").strip()
    )
    email_app_password: str = field(
        default_factory=lambda: os.getenv("OTTO_EMAIL_APP_PASSWORD", "").strip().replace(" ", "")
    )
    email_target_plus_alias: str = field(
        default_factory=lambda: os.getenv(
            "OTTO_EMAIL_TARGET_PLUS_ALIAS", "gabriel.fregolente+1@kolab.com.br"
        ).strip().lower()
    )
    email_poll_interval_seconds: int = field(
        default_factory=lambda: int(os.getenv("OTTO_EMAIL_POLL_INTERVAL_SECONDS", "10"))
    )
    email_imap_folder: str = field(default_factory=lambda: os.getenv("OTTO_EMAIL_IMAP_FOLDER", "INBOX").strip())

    # Slack Opcional
    slack_enabled: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("OTTO_SLACK_ENABLED", "false"), False)
    )
    slack_channel_url: str = field(default_factory=lambda: os.getenv("OTTO_SLACK_CHANNEL_URL", "").strip())
    slack_channel_name: str = field(default_factory=lambda: os.getenv("OTTO_SLACK_CHANNEL_NAME", "#otto-ai").strip())
    slack_bot_token: str = field(default_factory=lambda: os.getenv("OTTO_SLACK_BOT_TOKEN", "").strip())
    slack_app_token: str = field(default_factory=lambda: os.getenv("OTTO_SLACK_APP_TOKEN", "").strip())

    def validate_security(self) -> None:
        """Validação fail-closed para impedir credenciais demonstrativas ou segredos fracos em produção."""
        if self.env == "production":
            if self.enable_demo_users:
                raise RuntimeError("OTTO_ENABLE_DEMO_USERS não pode estar ativo em produção.")
            if len(self.jwt_secret) < 32 or "dev-only" in self.jwt_secret or "troque-por" in self.jwt_secret:
                raise RuntimeError("OTTO_JWT_SECRET inseguro para ambiente de produção.")
            if self.demo_admin_password and len(self.demo_admin_password) < 12:
                raise RuntimeError("Senha administrativa curta/demonstrativa bloqueada em produção.")


settings = Settings()
settings.validate_security()
