"""
PropDesk OS — Backend Principal
FastAPI + IA para Processamento de E-mails da Mesa Proprietária

Stack: Python 3.11 · FastAPI · PostgreSQL (asyncpg) · Anthropic Claude API

Refactored from a single monolithic file into a modular package.
Shared utilities eliminate duplicated patterns for:
  - DB connection management (pool-based)
  - AI response parsing
  - Record-to-dict conversion
  - Priority ordering SQL
  - Trader lookup + context formatting
  - Task creation from email analysis
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import FRONTEND_URL
from app.routes import dashboard, emails, tasks
from app.utils.db_helpers import get_db_pool


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Initialize shared resources on startup, clean up on shutdown."""
    pool = await get_db_pool()
    yield
    await pool.close()


app = FastAPI(
    title="PropDesk OS — API",
    description="SaaS interno para gestão de Prop Firm",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route modules
app.include_router(emails.router)
app.include_router(dashboard.router)
app.include_router(tasks.router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
