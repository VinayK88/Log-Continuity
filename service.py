"""Local, single-tenant analysis API. No vendor credentials or outbound imports."""

import csv
import hashlib
import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from case_study import evaluate_fixture
from log_continuity import FIELDS
from forecast import FEATURES, TARGET, evaluate, predict, synthetic

PROJECT = "Log-Continuity"
ROOT = Path(__file__).resolve().parent
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=192)]
Positive = Annotated[int, Field(gt=0, le=1000000)]
app = FastAPI(title=PROJECT, version="1.0.0", description="Splunk search results for scheduled collector heartbeats")
header = APIKeyHeader(name="X-API-Key", auto_error=False)


def access(key: str | None = Depends(header)):
    expected = os.environ.get("REVIEW_KEY", "")
    if len(expected) < 24:
        raise HTTPException(503, "Configure a key of at least 24 characters")
    if not key or not secrets.compare_digest(key.encode(), expected.encode()):
        raise HTTPException(401, "Key required")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Record(Strict):
    source: Text
    cadence_minutes: Positive
    timestamp: Text


class Policy(Strict):
    as_of: Text


class Snapshot(Strict):
    policy: Policy
    results: list[Record] = Field(min_length=1, max_length=2500)


class Observation(Strict):
    id: Text
    observed: Text
    known: Text
    x: dict[Text, float] = Field(min_length=4, max_length=4)
    y: int = Field(ge=0, le=1)


class Forecast(Strict):
    history: list[Observation] = Field(min_length=100, max_length=2000)
    candidate: dict[Text, float] = Field(min_length=4, max_length=4)


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "Check the request schema in /docs"})


@app.middleware("http")
async def limit(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 9 or int(size) > 1048576:
            return JSONResponse({"detail": "Send at most 1 MiB with Content-Length"}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


def history(record=None):
    """Persist aggregate results only. Never store incoming payloads or keys."""
    dsn = os.environ.get("DATABASE_URL")
    if dsn:
        import psycopg
        db = psycopg.connect(dsn, connect_timeout=5)
        marker = "%s"
    else:
        db = sqlite3.connect(os.environ.get("REVIEW_DB", "runs.sqlite3"), timeout=5)
        marker = "?"
    try:
        db.execute("CREATE TABLE IF NOT EXISTS review_runs (project TEXT, digest TEXT, "
                   "created TEXT, metrics TEXT, PRIMARY KEY (project,digest))")
        if record:
            db.execute("INSERT INTO review_runs VALUES (" + ",".join([marker]*4) +
                       ") ON CONFLICT (project,digest) DO NOTHING", (PROJECT, *record))
        result = db.execute("SELECT digest, created, metrics FROM review_runs WHERE project=" +
                            marker + " ORDER BY created DESC LIMIT 20", (PROJECT,)).fetchall()
        db.commit()
        return [dict(run_id=k, created=t, metrics=json.loads(v)) for k, t, v in result]
    finally:
        db.close()


@app.get("/health")
def health():
    return {"project": PROJECT, "status": "up"}


@app.get("/v1/example")
def example():
    """Get a fictional input matching the published case."""
    return json.loads((ROOT / "example.json").read_text(encoding="utf-8"))


@app.get("/v1/history", dependencies=[Depends(access)])
def recent():
    """Read the twenty most recent distinct snapshot summaries."""
    return history()


@app.get("/v1/changes", dependencies=[Depends(access)])
def changes():
    """Compare two most recent distinct imports by ingestion time."""
    snapshots = history()
    if len(snapshots) < 2:
        raise HTTPException(409, "Import two distinct snapshots first")
    new, old = snapshots[:2]
    diff = {}
    for key, current in new["metrics"].items():
        previous = old["metrics"].get(key)
        delta = None if None in (current, previous) else round(current-previous, 6)
        diff[key] = dict(previous=previous, current=current, delta=delta)
    return {"older": old["run_id"], "newer": new["run_id"], "changes": diff}


@app.post("/v1/analyze", dependencies=[Depends(access)])
def analyze_export(body: Snapshot):
    """Normalize a prepared export and run the case engine."""
    policy = body.policy.model_dump()
    try:
        rows = []
        for entry in body.results:
            row = dict(zip(FIELDS, entry.model_dump().values(), strict=True))

            rows.append(row)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "input.csv"
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(rows)
            result = evaluate_fixture(policy, path)

    except (ValueError, TypeError, KeyError, OverflowError, csv.Error):
        raise HTTPException(422, "Invalid records or policy") from None
    payload = json.dumps(body.model_dump(), sort_keys=True, separators=(",", ":")).encode()
    digest = hashlib.sha256(PROJECT.encode()+b":v1:"+payload).hexdigest()
    history((digest, datetime.now(timezone.utc).isoformat(), json.dumps(result["metrics"])))
    return {"run_id": digest, **result}


@app.get("/v1/model")
def model_card():
    """Read the pinned synthetic evaluation and example input."""
    return dict(target=TARGET, features=FEATURES, synthetic=True,
                example=synthetic()[0], evaluation=json.loads((ROOT/"evaluation.json").read_text()))


@app.post("/v1/forecast", dependencies=[Depends(access)])
def forecast(request: Forecast):
    """Fit only on mature training labels. Score the candidate with that frozen model."""
    try:
        run = evaluate([item.model_dump() for item in request.history])
        return dict(evaluation=run, candidate=predict(run["model"], request.candidate))
    except (ValueError, KeyError, OverflowError):
        raise HTTPException(422, "Invalid training history or candidate") from None

@app.get("/demo", response_class=HTMLResponse)
def dashboard():
    """Explore the synthetic scenario without sending any operational records."""
    from studio import build, sample, render, NOW
    return render(build(sample(), NOW, True))
