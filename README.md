# 🛡️ Sentinel — Transaction Data Validation & Processing Platform

> Upload messy transaction CSVs → get back **cleaned, normalised, country‑validated data**, a **rejected‑rows report with reasons**, and **auto‑split chunks** — all through a friendly web app.
>
> Built for the **Xeno Implementation / TAM** assignment (Part 4 – *AI Empowerment*). The whole product ships as **one deployable artifact**: a FastAPI service that serves both the JSON API and a zero‑build single‑page UI.

---

## ✨ What it does

| Requirement (from the brief) | How Sentinel delivers it |
|---|---|
| Accept order / product / payment datasets | 4 built‑in dataset templates (**Customers, Orders, Products, Payments**), each a declarative schema |
| **Phone validation by country**, configurable codes | Rules live in [`countries.json`](backend/app/data/countries.json) — India = 10 digits, Singapore = 8, +16 more. Per‑row *or* default country |
| Date & time validation vs predefined formats | Multi‑format parsing → normalised to ISO‑8601, with future‑date / range checks |
| General integrity & format checks | Required, unique/duplicate, numeric ranges, enums, emails, ISO‑4217 currency, regex |
| Cleaned output for download | Streamed `cleaned.csv`, per‑chunk files, `rejected_rows.csv`, JSON report, and a `.zip` bundle |
| **Auto‑split large CSVs into chunks** | Streaming pipeline writes rolling N‑row parts — **bounded memory, any file size** |
| Scalable, user‑friendly, international | ~9k rows/sec single‑thread, drag‑drop UI, 18 countries / 17 currencies out of the box |

**Verified at scale:** a 200,000‑row / 13 MB file validates in **~22 s (~8,900 rows/sec)**, emitting **4 × 50k‑row chunks** with flat memory usage.

---

## 🚀 Quick start

### Option A — Docker (one command)
```bash
docker compose up --build
# open http://localhost:8000
```

### Option B — Local (Python 3.11+)
```bash
cd backend
python -m venv .venv && . .venv/Scripts/activate     # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
# open http://localhost:8000   ·   API docs at http://localhost:8000/docs
```

Then click **“Load matching sample data” → “Validate & process”** to see the full flow in seconds.
Generate a big file for the chunking demo:
```bash
python scripts/generate_sample_data.py --large 200000
```

---

## 🏗️ System architecture

```mermaid
flowchart LR
  subgraph Client
    FE["Single-page UI<br/>(upload · config · dashboard)"]
  end
  subgraph Server["FastAPI service (one container)"]
    API["REST API<br/>/api/*"]
    W["Background worker<br/>(streaming pipeline)"]
    ENG["Config-driven<br/>validation engine"]
    API --> W --> ENG
  end
  CFG[["countries.json<br/>currencies.json<br/>dataset_templates.json"]]
  DB[("Job metadata<br/>SQLite → Postgres")]
  ST[("Object storage<br/>local FS → S3")]

  FE -- "POST /api/uploads (CSV)" --> API
  API -- "create job" --> DB
  API -- "save upload" --> ST
  ENG -. "reads rules" .- CFG
  W -- "valid → chunked CSV / rejected → CSV / report.json" --> ST
  W -- "counts + summary" --> DB
  FE -- "poll /api/jobs/:id" --> API
  FE -- "download cleaned · chunks · bundle" --> API
```

### Processing pipeline (per upload)
```mermaid
flowchart TD
  A["Stream CSV row by row<br/>(csv.DictReader, utf-8-sig)"] --> B{Header has all<br/>required columns?}
  B -- no --> F["Fail fast with a clear message"]
  B -- yes --> C["Validate + clean each row<br/>against the template"]
  C --> D{ERROR-level<br/>issue?}
  D -- yes --> R["Write to rejected_rows.csv<br/>+ reason"]
  D -- no --> V["Write to rolling chunk<br/>(part_001, part_002, …)"]
  R --> S["Aggregate counts, severities,<br/>per-column & per-rule stats"]
  V --> S
  S --> Z["Write validation_report.json<br/>+ bundle.zip"]
```

Memory stays **O(unique keys + capped preview)** regardless of input size — only de‑duplication key sets grow, and even those have a documented Bloom‑filter upgrade path.

---

## 🧰 Tech stack & why

| Layer | Choice | Rationale |
|---|---|---|
| **Frontend** | Vanilla JS + hand‑rolled CSS (no build, no CDN) | Zero‑build = trivial deploy & **works offline during the demo**; no framework overhead for a focused tool |
| **Backend** | **FastAPI** (Python 3.11+) | Async, auto OpenAPI docs, Python’s data‑wrangling ergonomics; stdlib `csv` for true streaming (no pandas) |
| **Validation** | Custom config‑driven engine | Rules are **data, not code** — add a country or dataset by editing JSON |
| **Database** | SQLAlchemy → **SQLite** (dev) / **Postgres** (prod) | Zero‑config locally, one env var to scale |
| **Storage** | Local FS abstraction → S3‑ready | `LocalStorage` class has the same surface an S3 impl would |
| **Jobs** | FastAPI `BackgroundTasks` → Celery/RQ‑ready | No broker needed for the demo; signature is broker‑agnostic |
| **Packaging** | Docker (single image) | Render / Railway / Fly / any container host |

---

## 📁 Project structure

```
.
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app factory (API + serves SPA)
│   │   ├── config.py            # env-driven settings (12-factor)
│   │   ├── database.py          # SQLAlchemy engine/session
│   │   ├── models.py            # Job table (audit trail)
│   │   ├── schemas.py           # Pydantic response models
│   │   ├── storage.py           # storage abstraction (local → S3)
│   │   ├── countries.py         # country & currency registry loaders
│   │   ├── templates.py         # dataset template loader (typed)
│   │   ├── services.py          # run_job() background task
│   │   ├── sample_data.py       # curated dirty samples for instant demo
│   │   ├── data/                # ── the "config not code" layer ──
│   │   │   ├── countries.json        # configurable phone rules (IN, SG, …)
│   │   │   ├── currencies.json       # ISO-4217 set
│   │   │   └── dataset_templates.json# field schemas + rules
│   │   ├── validation/
│   │   │   ├── validators.py    # phone/email/date/number/enum/code validators
│   │   │   ├── engine.py        # per-row orchestration, dedup, country resolution
│   │   │   └── issues.py        # Issue/Severity/RowResult types
│   │   ├── processing/
│   │   │   ├── pipeline.py      # streaming validate → chunk → report
│   │   │   └── chunking.py      # ChunkedCsvWriter + zip bundling
│   │   └── routers/             # health · config · uploads · jobs
│   ├── tests/                   # 38 pytest tests (validators→API)
│   └── requirements*.txt
├── frontend/
│   ├── index.html               # app shell
│   └── assets/{styles.css, app.js}
├── scripts/generate_sample_data.py
├── sample_data/                 # dirty CSVs + large file generator output
├── docs/{ARCHITECTURE,API,VALIDATION_RULES}.md
├── Dockerfile · docker-compose.yml · render.yaml · Procfile
└── README.md
```

---

## 🔍 Validation rules & algorithms

Full reference: [`docs/VALIDATION_RULES.md`](docs/VALIDATION_RULES.md). Highlights:

**Phone (country‑driven)** — the headline feature:
1. Detect a leading `+`, strip all non‑digits.
2. Remove the country dialing code when explicitly international *or* when doing so yields a valid national length.
3. Remove a national trunk prefix (e.g. leading `0`) under the same guard.
4. Check the result against the country’s **acceptable length(s)** and **regex**.
5. Emit normalised **E.164** (`+919876543210`). Country comes from a per‑row column (e.g. Orders `country`) or the upload’s default — both configurable.

```
"9876543210"        (IN) → +919876543210     ✓
"+91 98765 43210"   (IN) → +919876543210     ✓ (normalised)
"09834699453"       (IN) → +919834699453     ✓ (trunk 0 stripped)
"91234567"          (SG) → +6591234567       ✓ (8-digit rule)
"12345"             (IN) → ERROR phone.length (needs 10)
```

**Dates** — try each predefined `strptime` format → normalise to ISO‑8601; reject unparseable values and (optionally) future dates / out‑of‑range.
**Numbers** — strip currency symbols & thousands separators, parse, range‑check, quantise decimals.
**Enums / currency / country** — case‑insensitive membership against configurable sets, normalised to canonical form.
**Integrity** — `required` (missing values), `unique`/primary‑key **duplicate detection** in a single streaming pass, regex, length bounds.

Each issue carries `{row, column, rule, severity, message, value}`. **Severity decides fate:** `error` → row rejected; `warning` → kept & flagged; `info` → auto‑normalised. A row is “valid” iff it has **no error‑level issue**.

---

## ✂️ CSV chunking strategy

- **Input** is never fully loaded — `csv.DictReader` yields one row at a time.
- **Output** valid rows stream into a `ChunkedCsvWriter` that opens a fresh `cleaned_part_NNN.csv` every `chunk_size` rows (default 50,000, configurable per upload). Files are created **lazily**, so an exact multiple never leaves an empty trailing part.
- Download options: each chunk individually, the **concatenated** `cleaned.csv` (single header, streamed), or a **`.zip` bundle** (chunks + rejects + report).
- **Why split?** Smaller files are easier to load into downstream systems (Excel row limits, bulk importers, parallel workers) and make retries cheap. Same code path handles 100 rows or 100 GB.

---

## 🔌 API endpoints

Interactive docs are auto‑generated at **`/docs`**. Summary:

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Liveness + version |
| `GET` | `/api/config/templates` | Dataset schemas + rules (drives UI) |
| `GET` | `/api/config/countries` | Configurable phone rules |
| `GET` | `/api/config/currencies` | Supported ISO‑4217 codes |
| `GET` | `/api/config/sample/{type}` | Curated dirty sample CSV |
| `POST` | `/api/uploads` | Upload CSV → create & dispatch job |
| `GET` | `/api/jobs` | Recent jobs (history) |
| `GET` | `/api/jobs/{id}` | Job status + full summary |
| `GET` | `/api/jobs/{id}/preview` | First N cleaned rows |
| `GET` | `/api/jobs/{id}/download/cleaned` | Concatenated cleaned CSV |
| `GET` | `/api/jobs/{id}/download/chunk/{n}` | A single chunk |
| `GET` | `/api/jobs/{id}/download/rejected` | Rejected rows + reasons |
| `GET` | `/api/jobs/{id}/download/report` | `validation_report.json` |
| `GET` | `/api/jobs/{id}/download/bundle` | `.zip` of everything |
| `DELETE` | `/api/jobs/{id}` | Delete job + artifacts |

More detail & examples: [`docs/API.md`](docs/API.md).

---

## 🗄️ Database schema

A single `jobs` table is the audit trail (full per‑run report is also persisted as JSON):

```sql
CREATE TABLE jobs (
    id                 VARCHAR(32) PRIMARY KEY,   -- uuid4 hex
    filename           VARCHAR(255) NOT NULL,
    dataset_type       VARCHAR(50)  NOT NULL,     -- customers|orders|products|payments
    default_country    VARCHAR(5)   NOT NULL,     -- e.g. IN
    chunk_size         INTEGER      NOT NULL,
    status             VARCHAR(20)  NOT NULL,     -- queued|processing|completed|failed
    total_rows         INTEGER, valid_rows INTEGER, invalid_rows INTEGER,
    rows_with_warnings INTEGER, quality_score FLOAT, num_chunks INTEGER,
    error              TEXT,
    summary_json       TEXT,                      -- full report (issues, chunks, stats)
    input_path         TEXT, out_dir TEXT,
    created_at         TIMESTAMP, updated_at TIMESTAMP, completed_at TIMESTAMP
);
CREATE INDEX ix_jobs_status ON jobs (status);
```

---

## ⚙️ Configuration

All via `SENTINEL_*` env vars (see [`.env.example`](.env.example)). Everything has a working default — **zero config to run**. Key ones: `SENTINEL_DATABASE_URL` (→ Postgres), `SENTINEL_DEFAULT_CHUNK_SIZE`, `SENTINEL_STORAGE_DIR`, `SENTINEL_CORS_ORIGINS`.

**Adding a country** = append to `countries.json`. **Adding a dataset type** = append to `dataset_templates.json`. No redeploy of logic required.

---

## ☁️ Deployment

- **Render** (recommended, free): push to GitHub → *New → Blueprint* (uses [`render.yaml`](render.yaml)). Health check at `/api/health`.
- **Railway / Fly.io**: Docker‑based; `Procfile` provided for buildpack platforms.
- **Any Docker host**: `docker build -t sentinel . && docker run -p 8000:8000 sentinel`.

For production scale: set `SENTINEL_DATABASE_URL` to Postgres, mount a volume/disk at `/app/backend/storage` (or switch `storage.py` to S3), and move `run_job` onto Celery/RQ workers behind Redis.

---

## ✅ Testing

```bash
cd backend && pytest          # 38 tests: validators · engine · chunking · pipeline · API
```

---

## ⚖️ Approach, trade‑offs & what I chose not to build

> **Approach.** I built a config‑driven validation engine where country phone rules, currencies and dataset schemas are JSON, not code, behind a streaming pipeline that validates row‑by‑row and writes cleaned data into auto‑rotating chunks — so the same path handles a 12‑row sample or a 200k‑row file with flat memory.
> **Trade‑offs.** I shipped one deployable artifact (FastAPI serving a no‑build SPA) and used SQLite + in‑process background tasks for reliability/simplicity over a microservice/Celery setup; duplicate detection holds keys in memory (Bloom‑filter path noted) and processing is single‑threaded.
> **Not built (yet).** Auth/multi‑tenancy, persistent object storage by default, a true distributed queue, and per‑user rule editing in the UI — all designed for but deliberately deferred to keep the demo crisp.

---

## 🎯 Why this fits the Implementation / TAM role

- **Client data onboarding is the job** — this *is* the “get the client’s messy export clean enough to load” tool, with reasons a non‑engineer can act on.
- **Configurable, not hard‑coded** — a TAM can onboard a new country/format by editing JSON, mirroring how you’d adapt Xeno per client.
- **Communicates clearly** — quality score, severity badges, per‑column hotspots and a downloadable report make data issues a conversation, not a mystery.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the deeper design write‑up and scaling notes.
