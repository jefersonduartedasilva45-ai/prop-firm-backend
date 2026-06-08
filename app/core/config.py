"""
PropDesk OS — Configurações do sistema.
"""

import os
from pydantic import BaseModel


class Settings(BaseModel):
    # Database
    database_url: str = os.getenv(
        "DATABASE_URL", "postgresql://propdesk:propdesk@localhost:5432/propdesk"
    )

    # JWT
    secret_key: str = os.getenv("SECRET_KEY", "change-me-in-production")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480  # 8 hours

    # AI
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")

    # SMTP
    smtp_host: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_pass: str = os.getenv("SMTP_PASS", "")
    from_address: str = os.getenv("FROM_ADDRESS", "")

    # Frontend
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:3000")

    # Desk
    desk_name: str = "PropDesk Trading"

    # Trading rules defaults
    dd_daily_limit_pct: float = 5.0
    dd_max_limit_pct: float = 10.0
    phase1_profit_target_pct: float = 8.0
    phase2_profit_target_pct: float = 5.0
    phase1_max_days: int = 30
    phase2_max_days: int = 60
    auto_send_confidence_threshold: float = 0.90


settings = Settings()
