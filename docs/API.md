# API Reference

Base URL: `/api` · Interactive docs (Swagger UI): `/docs` · OpenAPI JSON: `/openapi.json`

All responses are JSON unless noted. Errors use `{"detail": "..."}` with the appropriate HTTP status.

---

## Health
```
GET /api/health → 200
{ "status": "ok", "app": "Sentinel", "version": "1.0.0", "environment": "production" }
```

## Config (read‑only)
```
GET /api/config/templates   → [{ key, label, description, primary_key, fields:[{name,label,type,required,unique,rules}] }]
GET /api/config/countries   → [{ iso2, name, dialing_code, national_lengths, example }]
GET /api/config/currencies  → { "INR": {name, symbol, decimals}, ... }
GET /api/config/sample/{dataset_type} → text/csv   (curated dirty sample)
```

## Upload → create a job
```
POST /api/uploads        (multipart/form-data)
  file:            <the .csv>            (required)
  dataset_type:    customers|orders|products|payments   (required)
  default_country: IN                    (default IN)
  chunk_size:      50000                 (default; clamped 1k–1M)
→ 201 { id, filename, dataset_type, default_country, chunk_size, status: "queued", ... }
```
Example:
```bash
curl -F "file=@sample_data/orders_sample_dirty.csv" \
     -F "dataset_type=orders" -F "default_country=IN" -F "chunk_size=50000" \
     http://localhost:8000/api/uploads
```

## Jobs
```
GET    /api/jobs?limit=25          → [job, ...]            (newest first)
GET    /api/jobs/{id}              → job + { summary: {...} }   (poll this)
GET    /api/jobs/{id}/preview?rows=20 → { columns:[...], rows:[{...}] }
DELETE /api/jobs/{id}              → { deleted: id }       (also removes files)
```

A completed job’s `summary` contains:
```jsonc
{
  "status": "completed",
  "totals": { "total_rows", "valid_rows", "invalid_rows", "rows_with_warnings", "quality_score" },
  "chunks": { "count", "rows_per_chunk", "files": [{ "name", "size_bytes" }] },
  "issues_by_severity": { "error", "warning", "info" },
  "issues_by_rule":     { "phone.length": 12, ... },     // top 20
  "issues_by_column":   { "phone_number": 12, ... },
  "header":             { "missing", "extra", "expected", "found" },
  "sample_issues":      [{ "row", "column", "rule", "severity", "message", "value" }],
  "outputs":            { "cleaned_chunks", "rejected_rows", "report", "bundle", "bundle_size_bytes" },
  "processing_seconds": 0.123
}
```

## Downloads (job must be `completed`)
```
GET /api/jobs/{id}/download/cleaned        → text/csv   (all chunks concatenated, single header, streamed)
GET /api/jobs/{id}/download/chunk/{n}      → text/csv   (1-based chunk index)
GET /api/jobs/{id}/download/rejected       → text/csv   (rejected rows + _row_number + _error_reasons)
GET /api/jobs/{id}/download/report         → application/json
GET /api/jobs/{id}/download/bundle         → application/zip  (chunks + rejects + report)
```

## Status codes
| Code | Meaning |
|---|---|
| 201 | Upload accepted, job created |
| 400 | Bad input (non‑CSV, unknown dataset/country) |
| 404 | Job/output not found |
| 409 | Output requested before job completed |
