# AI Knowledge Management System

Long-term memory, error memory and learning engine for AI agents. It manages
what the system knows, what it learned, and what went wrong, so mistakes are
not repeated, context stays small and every change is auditable.

**Live demo:** https://ai-kms-vijendra.streamlit.app/ (first load may take ~30 s while the app wakes up)

## Results

Built and measured on a fictional company handbook (25 documents with planted traps: outdated
policies, contradictions, VAT thresholds, buried exceptions). Every stage answered the same 40 golden
questions (3 runs each); from Stage 2 on, also 17 **holdout** questions that test the same mistake
patterns with different facts and were never used for learning.

| Stage | Golden accuracy | Holdout accuracy | Input tokens per question |
|---|---|---|---|
| Naive: whole handbook in the prompt | 72.5% | n/a | 3,658 |
| Retrieval + human-approved supersession | 84.2% | 76.5% | 611 (-83%) |
| + lessons from validated mistakes | 87.5% | 78.4% | 623 |
| + deterministic arithmetic tools | **90.8%** | **82.4%** | 1,202 |

What the numbers showed:
- **Retrieval** cut tokens by 83% and fixed every contradiction question, because outdated sections are
  superseded (with human approval) and never retrieved.
- **Lessons** fixed procedural mistakes on unseen questions (cut-off date logic), but **not** arithmetic.
  The system flagged its own failing lessons when the mistakes recurred; they were reclassified as
  model limitations.
- **Tools** fixed those limitations: golden VAT/threshold accuracy went from 25% (naive) to 75%.
  They cost about twice the tokens and have a small side effect on day-counting questions
  (documented in [ADR 0006](docs/adr/0006-arithmetic-tools.md)).
- Graded by a rule check plus an independent judge model; the judge itself was audited and corrected
  ([ADR 0003](docs/adr/0003-baseline-evaluation.md)). Regressions are reported, not hidden.

Stack: Python, FastAPI, PostgreSQL + pgvector, SQLAlchemy/Alembic, OpenAI (gpt-4o-mini, text-embedding-3-small),
Streamlit, pytest (129 tests). Design decisions are recorded in [docs/adr](docs/adr).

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

## Baseline evaluation (Step 0)
Fictional handbook in `eval/corpus/`, 40 frozen test questions in `eval/golden_set.yaml`.

```powershell
python -m app.evaluation.run_baseline --limit 3 --runs 1   # quick check (a few cents at most)
python -m app.evaluation.run_baseline                      # full baseline: 40 tasks x 3 runs
```
Results go to `eval/results/<timestamp>_naive-baseline/` (`report.md` + `results.json`).

If the grading rules change, re-grade saved answers without re-running the agent:
```powershell
python -m app.evaluation.rescore eval/results/<run-folder>
```

## Stage 2: ingestion, review and retrieval
```powershell
alembic upgrade head                                  # adds embeddings, search index, review queue
python -m app.ingestion.ingest eval/corpus            # sections -> governed records + embeddings + conflict check
python -m app.ingestion.review list                   # read each conflict candidate
python -m app.ingestion.review approve 1 --by vijendra
python -m app.ingestion.review reject 2 --by vijendra --note "different topic"
python -m app.evaluation.run_baseline --agent rag     # evaluate the retrieval agent
```
API: `GET /search?q=...`, `POST /context`, `POST /ingest`, `GET /review`, `POST /review/{id}/approve|reject`.

## Stage 3: error memory
```powershell
python -m app.evaluation.run_baseline --agent rag --set holdout          # Stage 2 baseline on the unseen holdout set
python -m app.learning.capture_cli eval/results/<golden rag run folder>  # failures -> error records (holdout refused)
python -m app.learning.review list                                       # check each proposed root cause
python -m app.learning.review edit ERR-000123 --by vijendra --root-cause "..."
python -m app.learning.review validate ERR-000123 --by vijendra
python -m app.learning.review reject ERR-000124 --by vijendra --note "..."
python -m app.learning.lessons draft                                      # lessons from validated errors
python -m app.learning.lessons list
python -m app.learning.lessons approve LES-000123 --by vijendra
python -m app.evaluation.run_baseline --agent learning --set holdout      # the real test
python -m app.evaluation.run_baseline --agent learning                    # golden set: check for regressions
python -m app.evaluation.compare eval/results/<before> eval/results/<after>
```
API: `POST /errors`, `GET /errors`, `POST /preflight`, `GET /lessons`.

## Arithmetic tools (fix for proven model limitations)
```powershell
python -m app.evaluation.run_baseline --agent tools --set holdout
python -m app.evaluation.run_baseline --agent tools
python -m app.learning.review edit ERR-000255 --by vijendra --resolution mitigated --note "..."
```

## Demo (Streamlit)
```powershell
pip install -r requirements.txt
streamlit run demo/Home.py       # run from the project folder; opens http://localhost:8501
```
- **Ask**: replay saved answers (free, no API key) or ask live; compare two agents side by side;
  see retrieved sections, lessons, tool calls, tokens and the context snapshot for every answer.
- **Journey**: accuracy and tokens per stage on the golden and holdout sets, every question and run.
- **Error memory**: errors, lessons, conflict reviews, and the audit-trail story of each mistake.
- **Record explorer**: control record, version history, audit trail and relations for any ref.

The demo never approves, rejects or edits knowledge. Live answers append context snapshots, like the agents do.
`DEMO_LIVE_LIMIT` (default 20) caps live questions per session.

**Public deployment:** see [DEPLOY.md](DEPLOY.md) (Neon Postgres + Streamlit Community Cloud).
Replay mode is free for everyone; live mode needs `DEMO_ACCESS_CODE` and stops at `DEMO_DAILY_LIMIT` per day.

## Roadmap
- [x] Step A: environment setup
- [x] Stage 1: control records and governance write path
- [x] Step 0: baseline golden set (run it, see below)
- [x] Stage 2: ingestion, conflict review, hybrid retrieval, context builder
- [x] Stage 3: error memory, lessons, pre-flight check (holdout set for fair measurement)
- [x] Demo part 1: local Streamlit app
- [ ] Demo part 2: hosted database and public deployment
- [ ] Stage 4: learning and review console
- [ ] Stage 5: evaluation dashboard
