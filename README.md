# AI Knowledge Management System

Long-term memory, error memory and learning engine for AI agents. It manages
what the system knows, what it learned, and what went wrong, so mistakes are
not repeated, context stays small and every change is auditable.

## Architecture (six layers)
1. Interfaces: agents/apps via API, human review console
2. Orchestration / context builder
3. Domain modules: knowledge, decisions, errors, learning
4. Governance gate: the single write path (versioning, approvals, audit)
5. Storage: PostgreSQL + pgvector
6. Evaluation and observability

## Project layout
```
app/
  main.py            API entry point
  config.py          settings from .env
  db.py              database engine and sessions
  orchestration/     context builder (Stage 2)
  modules/           knowledge, decisions, errors, learning
  governance/        single write path (Stage 1)
  evaluation/        KPIs and baselines (Stage 5)
tests/
scripts/init_db.sql  enables pgvector on first start
docs/adr/            architecture decision records
```

## Setup on Windows 11 (PowerShell, inside VS Code)

1. Copy the env file and set a password and your OpenAI key:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Start the database (Docker Desktop must be running):
   ```powershell
   docker compose up -d
   docker compose ps
   ```
   Wait until the `db` service shows `healthy`.
3. Create and activate a virtual environment, then install packages:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   If activation is blocked, run once:
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
4. Run the API:
   ```powershell
   uvicorn app.main:app --reload
   ```
   Open http://127.0.0.1:8000/health and http://127.0.0.1:8000/docs
5. Create the tables (first time, and after pulling new migrations):
   ```powershell
   alembic upgrade head
   ```
6. Run the tests (they use a separate `kms_test` database, your data is untouched):
   ```powershell
   pytest -v
   ```

## Records API (Stage 1)
| Method | Path | What it does |
|---|---|---|
| POST | /records | Create a record (starts as `captured`, version 1) |
| GET | /records/{id} | Current control record |
| PATCH | /records/{id} | Update, creating a new version |
| POST | /records/{id}/transition | Move lifecycle state (rules enforced) |
| POST | /records/{id}/supersede | Replace with a new record, linked both ways |
| POST | /records/{id}/rollback | Restore an earlier version as a new version |
| GET | /records/{id}/history | All versions |
| GET | /records/{id}/audit | Audit trail |
| POST/GET | /records/{id}/relations | Link records (e.g. lesson derived_from error) |

Needs `approved_by`: making a rule active, editing an active rule, deleting, restoring from archive, rollback.

## Roadmap
- [x] Step A: environment setup
- [x] Stage 1: control records and governance write path
- [ ] Step 0: baseline golden set
- [ ] Stage 2: ingestion and context builder
- [ ] Stage 3: episodes and error memory
- [ ] Stage 4: learning and review console
- [ ] Stage 5: evaluation dashboard
