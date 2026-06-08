"""
Centralized configuration — single source of truth for env vars and clients.
"""

import os

import anthropic

# Database
DB_URL: str = os.environ["DATABASE_URL"]

# AI client (singleton)
AI_CLIENT = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

# SMTP
SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER: str | None = os.getenv("SMTP_USER")
SMTP_PASS: str | None = os.getenv("SMTP_PASS")
FROM_ADDRESS: str | None = os.getenv("FROM_ADDRESS", SMTP_USER)

# Frontend
FRONTEND_URL: str = os.getenv("FRONTEND_URL", "")
