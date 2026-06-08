"""
PropDesk OS — Ponto de entrada da aplicação FastAPI.

Sistema interno de controle e gerenciamento de contas de traders
para mesa proprietária (Prop Firm).
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, contracts, dashboard, emails, payouts, tasks, traders, violations
from app.core.config import settings
from app.core.database import close_pool


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await close_pool()


app = FastAPI(
    title="PropDesk OS — API",
    description=(
        "Sistema SaaS interno para gestão de Prop Firm.\n\n"
        "Funcionalidades:\n"
        "- Gerenciamento de traders e contas\n"
        "- Contratos de avaliação (Fase 1 / Fase 2)\n"
        "- Monitoramento de drawdown e violações\n"
        "- Solicitações de payout\n"
        "- Processamento inteligente de e-mails com IA\n"
        "- Agenda de tarefas com priorização de mercado\n"
        "- Dashboard e alertas em tempo real\n"
        "- Autenticação JWT com controle de acesso por roles"
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        settings.frontend_url,
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Rotas ──────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(traders.router)
app.include_router(contracts.router)
app.include_router(payouts.router)
app.include_router(violations.router)
app.include_router(tasks.router)
app.include_router(emails.router)
app.include_router(dashboard.router)


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "PropDesk OS"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
