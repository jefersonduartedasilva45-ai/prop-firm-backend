# PropDesk OS — Backend

Sistema SaaS interno para controle e gerenciamento de contas de traders em mesa proprietária (Prop Firm).

## Stack

- **Python 3.11+** · **FastAPI** · **PostgreSQL** (asyncpg) · **Anthropic Claude API**
- Autenticação JWT com controle de roles (admin / manager / viewer)

## Funcionalidades

| Módulo | Descrição |
|--------|-----------|
| **Traders** | CRUD completo, busca, filtros por fase e KYC |
| **Contratos** | Avaliações Fase 1 / Fase 2, auditoria, controle de expiração |
| **Payouts** | Solicitações de saque (PIX, Wire, USDT), revisão e aprovação |
| **Drawdown** | Registro de violações de DD diário e máximo (trailing) |
| **Regras de Trading** | Motor de regras: DD diário/máximo, meta de lucro, posições fim de semana |
| **E-mails + IA** | Classificação e resposta automática via Claude (Anthropic) |
| **Tarefas** | Agenda inteligente com priorização por eventos de mercado |
| **Dashboard** | Resumo executivo, alertas críticos, contratos expirando |
| **Auth** | Registro, login JWT, roles (admin, manager, viewer) |

## Estrutura do Projeto

```
app/
├── main.py              # Ponto de entrada FastAPI
├── core/
│   ├── config.py        # Configurações / env vars
│   ├── database.py      # Pool de conexões asyncpg
│   └── security.py      # JWT + bcrypt
├── models/
│   └── schemas.py       # Schemas Pydantic (request/response)
├── api/
│   ├── deps.py          # Dependências (auth, roles)
│   ├── auth.py          # /api/v1/auth/*
│   ├── traders.py       # /api/v1/traders/*
│   ├── contracts.py     # /api/v1/contracts/*
│   ├── payouts.py       # /api/v1/payouts/*
│   ├── violations.py    # /api/v1/violations/*
│   ├── tasks.py         # /api/v1/tasks/*
│   ├── emails.py        # /api/v1/emails/*
│   └── dashboard.py     # /api/v1/dashboard/*
└── services/
    ├── rules_engine.py  # Motor de regras de trading
    └── email_ai.py      # IA para processamento de e-mails
tests/
├── conftest.py
├── test_api.py
├── test_rules_engine.py
├── test_schemas.py
└── test_security.py
schema.sql               # DDL PostgreSQL completo
```

## Setup

```bash
# Instalar dependências
pip install -r requirements.txt

# Variáveis de ambiente
export DATABASE_URL="postgresql://user:pass@localhost:5432/propdesk"
export SECRET_KEY="sua-chave-secreta"
export ANTHROPIC_API_KEY="sk-ant-..."  # opcional: para IA de e-mails

# Criar banco de dados
psql -U postgres -c "CREATE DATABASE propdesk;"
psql -U postgres -d propdesk -f schema.sql

# Rodar o servidor
uvicorn app.main:app --reload --port 8000
```

## Testes

```bash
pytest tests/ -v
```

## API Docs

Após iniciar o servidor: [http://localhost:8000/docs](http://localhost:8000/docs) (Swagger UI)

## Regras de Trading

| Regra | Fase 1 | Fase 2 |
|-------|--------|--------|
| Drawdown Diário | 5% (equity peak) | 5% (equity peak) |
| Drawdown Máximo | 10% (saldo inicial) | 10% (saldo inicial) |
| Meta de Lucro | 8% | 5% |
| Prazo | 30 dias | 60 dias |
| Posições Fim de Semana | Proibido | Proibido |

## Endpoints Principais

### Auth
- `POST /api/v1/auth/register` — Cadastrar usuário
- `POST /api/v1/auth/login` — Login (retorna JWT)

### Traders
- `GET /api/v1/traders` — Listar (paginado, filtros)
- `POST /api/v1/traders` — Criar trader
- `PUT /api/v1/traders/{id}` — Atualizar dados
- `PATCH /api/v1/traders/{id}/phase` — Alterar fase
- `PATCH /api/v1/traders/{id}/kyc` — Atualizar KYC

### Contratos
- `GET /api/v1/contracts` — Listar contratos
- `POST /api/v1/contracts` — Criar contrato
- `PATCH /api/v1/contracts/{id}/audit` — Auditar
- `PATCH /api/v1/contracts/{id}/status` — Alterar status

### Payouts
- `GET /api/v1/payouts` — Listar payouts
- `POST /api/v1/payouts` — Solicitar payout
- `PATCH /api/v1/payouts/{id}/review` — Revisar/aprovar

### Dashboard
- `GET /api/v1/dashboard/summary` — Resumo geral
- `GET /api/v1/dashboard/alerts` — Alertas críticos do dia
