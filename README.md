# PropDesk OS — Backend

FastAPI + AI backend for email processing and management of a proprietary trading firm (Prop Firm).

**Stack:** Python 3.11 · FastAPI · PostgreSQL (asyncpg) · Anthropic Claude API

## Project Structure

```
app/
├── main.py              # FastAPI app entry point, lifespan, CORS
├── config.py            # Centralized env vars and client singletons
├── models.py            # Pydantic schemas and enums
├── constants.py         # Business rules (MESA_RULES) and AI prompts
├── routes/
│   ├── emails.py        # /api/v1/emails/* endpoints
│   ├── dashboard.py     # /api/v1/dashboard/* endpoints
│   └── tasks.py         # /api/v1/tasks/* endpoints
├── services/
│   ├── email_service.py # Email sending + DB status update
│   ├── task_service.py  # Task creation from email analysis
│   └── trader_service.py# Trader lookup + context formatting
└── utils/
    ├── db_helpers.py    # Connection pool, get_db dependency, records_to_dicts
    ├── ai_helpers.py    # AI API calls, JSON parsing, code-fence stripping
    └── query_helpers.py # Shared SQL fragments (priority ordering)
```

## Quick Start

```bash
pip install -r requirements.txt

# Required environment variables
export DATABASE_URL="postgresql://user:pass@localhost/propdesk"
export ANTHROPIC_API_KEY="sk-..."

# Optional
export SMTP_USER="..."
export SMTP_PASS="..."
export FRONTEND_URL="http://localhost:3000"

# Run
uvicorn app.main:app --reload --port 8000
```

## Database

Apply the schema:

```bash
psql $DATABASE_URL < "schema(1).sql"
```
