"""SQLite store. The engine keeps two files: research.sqlite (trends) and engine.sqlite
(batches, carousels, memory). Both use the same schema so code stays uniform."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from ..config import ROOT
from ..util.timeutil import iso

MIGRATIONS = ROOT / "migrations" / "sqlite"
JSON_COLUMNS = {
    "engagement_metrics", "suggested_angles", "source_metadata", "notes", "plan", "trend_references", "content",
    "hashtags", "research_sources", "trend_refs", "qc_report", "drive_files", "details", "date_folder_ids",
}


class Store:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path), timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.migrate()

    # ---------------------------------------------------------------- schema
    def migrate(self) -> None:
        self.conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT)")
        done = {r[0] for r in self.conn.execute("SELECT name FROM schema_migrations")}
        for f in sorted(MIGRATIONS.glob("*.sql")):
            if f.name in done:
                continue
            self.conn.executescript(f.read_text())
            self.conn.execute("INSERT INTO schema_migrations VALUES (?, ?)", (f.name, iso()))
        self.conn.commit()

    # ---------------------------------------------------------------- basics
    @staticmethod
    def _enc(row: dict) -> dict:
        return {k: (json.dumps(v, ensure_ascii=False, default=str) if k in JSON_COLUMNS and not isinstance(v, str) and v is not None else v)
                for k, v in row.items()}

    @staticmethod
    def _dec(row: sqlite3.Row | None) -> dict | None:
        if row is None:
            return None
        out = dict(row)
        for k in JSON_COLUMNS & out.keys():
            if isinstance(out[k], str):
                try:
                    out[k] = json.loads(out[k])
                except json.JSONDecodeError:
                    pass
        return out

    def q(self, sql: str, params: Iterable[Any] = ()) -> list[dict]:
        return [self._dec(r) for r in self.conn.execute(sql, tuple(params)).fetchall()]

    def one(self, sql: str, params: Iterable[Any] = ()) -> dict | None:
        return self._dec(self.conn.execute(sql, tuple(params)).fetchone())

    def x(self, sql: str, params: Iterable[Any] = ()) -> int:
        cur = self.conn.execute(sql, tuple(params))
        self.conn.commit()
        return cur.lastrowid

    def insert(self, table: str, row: dict, ignore: bool = False) -> int:
        row = self._enc(row)
        cols = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        verb = "INSERT OR IGNORE" if ignore else "INSERT"
        return self.x(f"{verb} INTO {table} ({cols}) VALUES ({marks})", row.values())

    def upsert(self, table: str, row: dict, conflict: list[str]) -> None:
        row = self._enc(row)
        cols = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        updates = ", ".join(f"{c}=excluded.{c}" for c in row if c not in conflict) or f"{conflict[0]}=excluded.{conflict[0]}"
        self.x(f"INSERT INTO {table} ({cols}) VALUES ({marks}) ON CONFLICT ({', '.join(conflict)}) DO UPDATE SET {updates}",
               row.values())

    def update(self, table: str, key: dict, values: dict) -> None:
        values = self._enc(values)
        sets = ", ".join(f"{c}=?" for c in values)
        where = " AND ".join(f"{c}=?" for c in key)
        self.x(f"UPDATE {table} SET {sets} WHERE {where}", [*values.values(), *key.values()])

    # ---------------------------------------------------------------- kv
    def get_kv(self, key: str, default: str | None = None) -> str | None:
        r = self.one("SELECT value FROM kv WHERE key=?", (key,))
        return r["value"] if r else default

    def set_kv(self, key: str, value: str) -> None:
        self.upsert("kv", {"key": key, "value": value, "updated_at": iso()}, ["key"])

    # ---------------------------------------------------------------- usage budgets
    def usage(self, provider: str, period: str) -> int:
        r = self.one("SELECT count FROM api_usage WHERE provider=? AND period=?", (provider, period))
        return int(r["count"]) if r else 0

    def bump_usage(self, provider: str, period: str, n: int = 1) -> None:
        self.x("INSERT INTO api_usage (provider, period, count) VALUES (?, ?, ?) "
               "ON CONFLICT (provider, period) DO UPDATE SET count = count + excluded.count", (provider, period, n))

    # ---------------------------------------------------------------- jobs
    def start_job(self, job: str, run_key: str) -> int:
        return self.insert("job_runs", {"job": job, "run_key": run_key, "status": "running", "started_at": iso()})

    def finish_job(self, job_id: int, status: str, details: dict | None = None, error: str | None = None) -> None:
        self.update("job_runs", {"id": job_id}, {"status": status, "finished_at": iso(),
                                                 "details": details or {}, "error": error})

    def close(self) -> None:
        self.conn.close()
