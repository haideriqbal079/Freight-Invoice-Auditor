# Freight Invoice Auditor

Agentic AI product for auditing international freight invoices against agreed rates, surcharge rules, and shipment records.

## MVP Workflow
1. Upload rate agreement → extract contract rules (human reviews/confirms).
2. Upload shipment records (CSV) and invoices (PDF/image) → extract fields + line items with confidence.
3. Match invoice lines to shipments and contract rules.
4. Detect billing errors: wrong rate, wrong weight, unapproved/miscalculated surcharge, expired rate, duplicate billing, arithmetic error, shipment not found.
5. Review each finding with contract clause, invoice line, shipment record, expected vs billed amount, and explanation.
6. Draft a dispute email (never sent without human approval).
7. Track status: open, disputed, credited, rejected.

## Stack
Python 3.12, FastAPI, LangGraph, PostgreSQL, SQLAlchemy, Alembic, Pydantic, React + TypeScript + Tailwind, Docker Compose, pytest.

## Getting Started

### Prerequisites
- Docker & Docker Compose
- Python 3.12 (for local backend development)
- Node 18+ (for local frontend development)

### Run with Docker Compose
```bash
cp .env.example .env
# Edit .env with real values (especially SECRET_KEY, POSTGRES_PASSWORD, OPENAI_API_KEY)
docker compose up --build
```

- Backend API: http://localhost:8000
- API docs: http://localhost:8000/docs
- Frontend: http://localhost:5173

### Run Backend Locally
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows
# or: source .venv/bin/activate  # macOS/Linux
pip install -e .
cp ../.env.example .env
# Edit .env
alembic upgrade head
uvicorn app.main:app --reload
```

### Run Tests
```bash
cd backend
pytest
```

### Frontend (Phase 6)
Scaffolded under `./frontend`. Not wired to backend until Phase 6.

## Security
- All secrets read from environment variables only.
- No real secrets committed. `.env.example` uses placeholders.
- Per-client data isolation enforced at the repository layer.
- File uploads validated by extension + MIME magic bytes.
- LLM never performs arithmetic or matching decisions.

## Phases
See `AGENTS.md` for the phase plan and recorded decisions.