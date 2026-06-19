# Architecture & Design Notes

## 1. Design goals (in priority order)
1. **Correctness & clarity** — every rejected row carries a human‑readable reason.
2. **Configurability** — country/phone rules, currencies and dataset schemas are *data*, so a non‑engineer (a TAM) can extend them.
3. **Scalability with bounded memory** — stream everything; never hold the whole file.
4. **Operational simplicity** — one artifact, zero‑config defaults, clear upgrade paths.

## 2. Components

| Component | File(s) | Responsibility |
|---|---|---|
| API + SPA host | `app/main.py`, `frontend/` | One FastAPI app serves `/api/*` and the static UI |
| Config registries | `app/countries.py`, `app/templates.py`, `app/data/*.json` | Load & expose the rule data |
| Validation engine | `app/validation/*` | Pure, side‑effect‑free row validation/cleaning |
| Processing pipeline | `app/processing/*` | Streaming read → validate → chunked write → report |
| Job service | `app/services.py` | Runs a job as a background task, persists results |
| Persistence | `app/database.py`, `app/models.py` | Job audit trail (SQLite/Postgres) |
| Storage | `app/storage.py` | File I/O behind a swappable interface |

The **engine** is intentionally decoupled from HTTP, DB and storage — it takes a dict + a template and returns a `RowResult`. That keeps it unit‑testable and reusable (CLI, batch, queue worker).

## 3. Request lifecycle

```mermaid
sequenceDiagram
  participant UI
  participant API as FastAPI
  participant DB
  participant ST as Storage
  participant W as Worker (BackgroundTask)
  UI->>API: POST /api/uploads (CSV + opts)
  API->>DB: INSERT job (status=queued)
  API->>ST: save input.csv
  API-->>UI: 201 {job_id, status}
  API->>W: dispatch run_job(job_id)
  W->>DB: status=processing
  loop stream rows
    W->>W: validate_row() → valid? chunk : reject
    W-->>DB: progress counters (throttled)
  end
  W->>ST: cleaned chunks, rejected.csv, report.json, bundle.zip
  W->>DB: status=completed + summary_json
  UI->>API: GET /api/jobs/{id} (poll)
  API-->>UI: status + summary
  UI->>API: GET …/download/cleaned | bundle
```

## 4. Why these choices

- **No pandas; stdlib `csv`.** Streaming is the whole point — `csv.DictReader`/`DictWriter` give O(1) row memory and zero heavy deps, which also keeps the container small and cold‑starts fast.
- **No frontend framework.** A single tool screen doesn’t need React’s weight; vanilla JS + CSS means **no build step, no CDN dependency** (the demo works offline) and nothing to go stale.
- **BackgroundTasks over Celery.** For the assignment’s scale this is reliable and dependency‑free; the `run_job(job_id)` signature is already broker‑shaped, so swapping in Celery/RQ + Redis is a localized change.
- **SQLite default.** Zero‑config for reviewers; `SENTINEL_DATABASE_URL` flips to Postgres with no code change.

## 5. Scaling path (designed‑for, not all built)

| Concern | Now | Next |
|---|---|---|
| Concurrency | In‑process background task | Celery/RQ workers behind Redis; API just enqueues |
| Throughput | ~9k rows/sec single‑thread | Partition input by byte‑range and validate chunks in parallel (engine is stateless except dedup) |
| Job metadata | SQLite | Postgres (one env var) |
| File storage | Local FS | S3/GCS via the `LocalStorage` interface |
| Duplicate detection | In‑memory key sets | Disk‑backed set or **Bloom filter** for >10⁸ rows (trades exactness for memory) |
| Very large uploads | Single request | Pre‑signed multipart upload straight to object storage, then validate |
| Multi‑tenancy | Single tenant | `org_id` on jobs + row‑level scoping + auth (JWT/OIDC) |

## 6. Failure handling
- Missing **required columns** → job fails fast with an explicit message (no partial garbage).
- Any unexpected exception in the worker → job marked `failed`, error surfaced to the UI.
- Per‑cell errors never crash the run — they’re captured as issues and the row is routed to `rejected_rows.csv`.

## 7. Security notes (for a real deployment)
- Add authentication + per‑org isolation before exposing publicly.
- Enforce upload size/time limits and a virus/columns allow‑list.
- Treat uploaded files as untrusted; we already cap CSV field size and never `eval` content.
- Serve behind TLS; set `SENTINEL_CORS_ORIGINS` to known origins.
