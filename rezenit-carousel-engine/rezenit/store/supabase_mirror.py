"""Optional one-way mirror of the SQLite state into Supabase (Postgres via PostgREST).

Enabled only when SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are set. Apply
migrations/postgres/001_init.sql in the Supabase SQL editor first. SQLite remains the
working store; Supabase gives you a queryable, durable copy.
"""
from __future__ import annotations

from ..config import env
from ..util.http import request
from ..util.log import get_logger
from .db import Store

log = get_logger("supabase")

TABLES = {
    "trends": "id", "research_jobs": "id", "carousel_batches": "id", "carousel_ideas": "id", "carousels": "id",
    "performance_observations": "id", "design_experiments": "id", "job_runs": "id", "cleanup_log": "id",
}


def enabled() -> bool:
    return bool(env("SUPABASE_URL") and env("SUPABASE_SERVICE_ROLE_KEY"))


def mirror(store: Store, tables: list[str]) -> dict:
    if not enabled():
        return {"status": "not_configured"}
    base = env("SUPABASE_URL").rstrip("/") + "/rest/v1"
    key = env("SUPABASE_SERVICE_ROLE_KEY")
    headers = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json",
               "Prefer": "resolution=merge-duplicates,return=minimal"}
    pushed = {}
    for table in tables:
        if table not in TABLES:
            continue
        rows = store.q(f"SELECT * FROM {table}")
        for i in range(0, len(rows), 200):
            chunk = rows[i:i + 200]
            request("POST", f"{base}/{table}", params={"on_conflict": TABLES[table]}, headers=headers, json=chunk)
        pushed[table] = len(rows)
    log.info("mirrored to Supabase: %s", pushed)
    return {"status": "ok", "rows": pushed}
