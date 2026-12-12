# Log Continuity service

This single-tenant demonstration runs locally. The original offline CLI needs no service or database.

```mermaid
flowchart TD
    A["Prepared export"] --> B["Validate fields and policy"]
    B --> C["Reconstruct heartbeat gaps"]
    C --> D["Evidence response"]
    C --> E["Aggregate history"]
    E --> F["Compare recent imports"]
    G["Labeled history"] --> H["Time split and model evaluation"]
    H --> I["Candidate with explanation"]
```

## Start locally

From the repository root, run the following in one shell with Docker Compose installed. The initial build needs internet access.

```sh
export REVIEW_KEY=$(openssl rand -hex 32)
export REVIEW_DB_PASSWORD=$(openssl rand -hex 24)
export REVIEW_PORT=8112
docker compose up --build --wait
python3 compose_check.py
```

Keep the same database password for the lifetime of the local volume. Stop with `docker compose down`. The Compose database is for the demo only. Its credentials should be scoped down before adapting the service for production.

Open [dashboard](http://127.0.0.1:8112/demo) or [Swagger UI](http://127.0.0.1:8112/docs). The dashboard shows the synthetic scenario. Interactive API documentation may need external assets. The JSON contract is at `/openapi.json`.

```sh
base="http://127.0.0.1:$REVIEW_PORT"
curl -fsS "$base/v1/analyze" -H "X-API-Key: $REVIEW_KEY" \
  -H "Content-Type: application/json" --data-binary @example.json
curl -fsS "$base/v1/history" -H "X-API-Key: $REVIEW_KEY"
```

### SQLite alternative

Use a fresh virtual environment. Leave `DATABASE_URL` unset. Set the same API key variable as above.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements-service.txt
export REVIEW_KEY=$(openssl rand -hex 32)
python3 -m uvicorn service:app --host 127.0.0.1 --port 8112 --no-access-log
```

## Import contract

**Splunk search results for scheduled collector heartbeats.** Submit a `policy` and the `results` array shown in [example.json](example.json). This is an enriched projection. Raw provider responses need transformation before upload.

Project a Splunk search into one row per scheduled receipt. Rename its receipt timestamp to `timestamp` and format it in ISO 8601. Pass the expected cadence as a JSON integer.

Use offset-aware timestamps. The limit is 2500 records per snapshot and 1 MiB per request. Avoid splitting a related group across requests. If the snapshot is larger, use the offline scripts. Check [expected results](case-result.json) against the response metrics and evidence.

| Route | Purpose |
| --- | --- |
| GET /health | Process liveness |
| GET /demo | Synthetic scenario dashboard |
| GET /v1/example | Fictional snapshot request |
| GET /v1/model | Feature names and synthetic evaluation |
| POST /v1/analyze | Analyze an export and record its aggregate metrics |
| GET /v1/history | Last 20 distinct imports, newest first |
| GET /v1/changes | Metric differences between the last two distinct imports |
| POST /v1/forecast | Evaluate 100–2,000 labeled events and score one candidate |

Supply the key for analysis, history, changes and forecasting. Missing or invalid keys return 401, unconfigured keys 503, schema errors 422 and insufficient history 409. Send a Content-Length header. No endpoints contact vendor accounts.

## Test a forecast

```sh
python3 - <<'PY' > prediction-request.json
import json
from forecast import synthetic
rows = synthetic()
print(json.dumps(dict(history=rows[:-1], candidate=rows[-1]["x"])))
PY
curl -fsS "$base/v1/forecast" -H "X-API-Key: $REVIEW_KEY" \
  -H "Content-Type: application/json" --data-binary @prediction-request.json
```

This example reserves the last event for scoring. Its evaluation differs slightly from the [600-row model card](MODEL.md).

## Data handling

Snapshot rows pass through a temporary CSV during evaluation. History retains the project, import time, aggregate metrics and SHA-256 digest of the normalized request. Replaying the same payload does not duplicate history. Row order matters. Changes use import order, so compare equivalent scopes in chronological order. Forecast requests do not enter the history table.

Use pseudonymous identifiers. Keep exports, environment files and keys private. This local demo uses one shared key and plain HTTP on loopback. Before network deployment, add identity-based access controls, transport protection, request quotas, retention controls and a separate least-privilege database role.

[API code](service.py) · [API checks](api_checks.py) · [Container test](compose_check.py) · [CI](.github/workflows/service.yml)
