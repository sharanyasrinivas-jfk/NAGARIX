# NAGARIX

**AI-powered Urban Intelligence Platform** (early MVP)

**Author:** Sharanya S

Citizens report a problem with a photo; a supervisor assigns it; a field worker uploads proof; the supervisor verifies it.

## Run (Python 3.10+)
    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    DEMO=1 uvicorn backend.app.main:app                 # PowerShell: $env:DEMO=1 first

Open http://127.0.0.1:8000 (API docs at /docs). Demo users: `citizen`, `supervisor`, `worker`; password `demo-pass-123`. Never set DEMO=1 on a public server: it creates these known accounts.

Test: `python -m unittest discover -s tests -v`
Docker (not build-tested): `docker build -t nagarix . && docker run -p 127.0.0.1:8000:8000 -e DEMO=1 nagarix`

The database is now `data/app_v2.db`; data from the first version is not migrated.

## Implemented
Login with scrypt-hashed passwords and 1-hour sessions, roles, per-tenant filtering, idempotent reports, image validation, trigram Naive Bayes categorisation (tiny synthetic training set, accuracy not evaluated), duplicate flag by distance or photo hash, deadlines by priority, map (needs internet), supervisor stats and history, login lockout, priority score (unvalidated weights; severity is citizen-entered), workflow with audit records.

## Not implemented
Defect detection from photos, evaluated language models, retrieval, forecasting, PostgreSQL/PostGIS, Redis/Celery, notifications, offline sync, user management, advanced analytics, Next.js, refresh tokens, API-wide rate limiting, deployment pipeline, backups, monitoring.

`docs/ARCHITECTURE.md` describes the **target** design, not this code. Not production-ready. MIT licensed.

## Architecture (current)
```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> C[Text classifier and photo hash]
  A --> D[(SQLite)]
  A --> F[(Photo files)]
```

## Workflow
```mermaid
stateDiagram-v2
  [*] --> submitted
  submitted --> triaged
  triaged --> assigned: supervisor
  triaged --> rejected: supervisor
  assigned --> in_progress: field worker
  in_progress --> completed: field worker + photo
  completed --> verified: supervisor
  completed --> in_progress: supervisor
```

## API example
    curl -X POST http://127.0.0.1:8000/api/v1/login -F name=citizen -F password=demo-pass-123

## Classifier evaluation
`python scripts/evaluate.py` on 15 made-up sentences written by the same author as the training data:

| class | precision | recall | F1 |
|---|---|---|---|
| pothole | 1.00 | 1.00 | 1.00 |
| garbage | 1.00 | 0.67 | 0.80 |
| water | 1.00 | 1.00 | 1.00 |
| streetlight | 0.75 | 1.00 | 0.86 |
| other | 0.67 | 0.67 | 0.67 |

Accuracy: 13/15

## Screenshots
Taken from an automated browser run. The map library could not load in that environment, so no map appears.

![Citizen view](screenshots/citizen.png)
![Supervisor view](screenshots/supervisor.png)
