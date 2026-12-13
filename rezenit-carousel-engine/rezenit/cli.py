"""Command line: python -m rezenit.cli <command>

  generate        build today's batch (resumes if partially done)
  write-ahead     midday: write tomorrow's carousels with Gemini (no render/upload/email)
  cleanup         delete yesterday's batch from Drive (11:00 IST job; --sweep = all past days)
  research        refresh trends from the 8 platform adapters
  health          configuration + API health check
  sandbox-test    rehearse cleanup in an isolated Drive sandbox
  verify-sources  check every evidence DOI/URL resolves and matches its citation
  verify-brand    re-check store links/feature text against rezenit.com
  status          print the latest batches and job runs
"""
from __future__ import annotations

import argparse
import json
import sys

from .util.log import get_logger

log = get_logger("cli")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="rezenit")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--date", help="YYYY-MM-DD (default: today in IST)")
    g.add_argument("--force", action="store_true", help="re-run even if the batch is completed and reported")
    g.add_argument("--local", action="store_true", help="no Google calls; output stays in ./output")
    g.add_argument("--skip-email", action="store_true")
    g.add_argument("--replace", action="store_true",
                   help="move this day's existing carousels to Drive Trash and generate a fresh batch")
    w = sub.add_parser("write-ahead")
    w.add_argument("--date", help="YYYY-MM-DD (default: tomorrow in IST)")
    c = sub.add_parser("cleanup")
    c.add_argument("--date", help="explicit past date to delete (manual use)")
    c.add_argument("--manual", action="store_true", help="skip the 11:00 IST time guard")
    c.add_argument("--sweep", action="store_true", help="clean EVERY past date still on Drive (not just yesterday)")
    r = sub.add_parser("research")
    r.add_argument("--local", action="store_true")
    r.add_argument("--no-llm", action="store_true")
    h = sub.add_parser("health")
    h.add_argument("--notify", action="store_true")
    st = sub.add_parser("sandbox-test")
    st.add_argument("--fake", action="store_true", help="use the in-memory Drive instead of Google Drive")
    sub.add_parser("verify-sources")
    sub.add_parser("verify-brand")
    sub.add_parser("status")
    a = ap.parse_args(argv)

    if a.cmd == "generate":
        from .automation import generate_batch
        from .automation.context import open_context
        ctx = open_context(local=a.local, stores=("engine", "research"), writable=("engine",))
        try:
            out = generate_batch.run(ctx, a.date, force=a.force, skip_email=a.skip_email, replace=a.replace)
        finally:
            ctx.close()
        print(json.dumps(out, indent=2, default=str))
        return 0 if out.get("status") in ("completed", "skipped") else 2
    if a.cmd == "write-ahead":
        from datetime import timedelta
        from .automation import generate_batch
        from .automation.context import open_context
        from .util.timeutil import today_ist
        date = a.date or (today_ist() + timedelta(days=1)).isoformat()
        ctx = open_context(stores=("engine", "research"), writable=("engine",))
        try:
            out = generate_batch.run(ctx, date, skip_email=True, write_only=True)
        finally:
            ctx.close()
        print(json.dumps(out, indent=2, default=str))
        return 0 if out.get("status") in ("prewritten", "skipped") else 2
    if a.cmd == "cleanup":
        from .automation import cleanup_batch
        from .automation.context import open_context
        ctx = open_context(stores=("engine",), writable=("engine",))
        try:
            if a.sweep and not a.date:
                out = cleanup_batch.sweep(ctx, scheduled=not a.manual)
            else:
                out = cleanup_batch.run(ctx, a.date, scheduled=not a.manual)
        finally:
            ctx.close()
        print(json.dumps(out, indent=2, default=str))
        return 0 if out["status"] in ("ok", "nothing_to_delete", "skipped") else 2
    if a.cmd == "research":
        from .automation import research_refresh
        from .automation.context import open_context
        ctx = open_context(local=a.local, stores=("research",), writable=("research",))
        try:
            out = research_refresh.run(ctx, use_llm=not a.no_llm)
        finally:
            ctx.close()
        print(json.dumps(out["platforms"], indent=2))
        return 0
    if a.cmd == "health":
        from .automation import health_check
        from .automation.context import open_context
        ctx = open_context(stores=("engine", "research"), writable=())
        try:
            out = health_check.run(ctx, notify=a.notify)
        finally:
            ctx.close(save=False)
        for chk in out["checks"]:
            print(f"[{chk['status'].upper():4}] {chk['name']}: {chk['detail']}")
        return 1 if out["failed"] else 0
    if a.cmd == "sandbox-test":
        from .automation import sandbox_test
        out = sandbox_test.run(fake=a.fake)
        print(json.dumps(out, indent=2, default=str))
        return 0 if out["ok"] else 1
    if a.cmd == "verify-sources":
        from .config import load_settings
        from .research.source_validator import verify_evidence
        rows = verify_evidence(load_settings().evidence)
        for r in rows:
            print(f"{r['id']:4} {r['status']:12} {r['short'][:50]:50} {r['detail'][:70]}")
        return 1 if any(r["status"] in ("mismatch", "unreachable", "no_identifier") for r in rows) else 0
    if a.cmd == "verify-brand":
        from .config import load_settings
        from .util.http import request
        s = load_settings()
        page = request("GET", s.brand["website"], retries=2).text
        bad = [k for k, url in s.brand["links"].items() if url not in page]
        for k, url in s.brand["links"].items():
            print(f"{'OK ' if k not in bad else 'MISSING'} {k}: {url}")
        for key, feat in s.brand["features"].items():
            words = [w for w in feat["name"].lower().replace("(", " ").replace(")", " ").split() if len(w) > 3]
            found = sum(1 for w in words if w in page.lower())
            print(f"{'OK ' if found else 'CHECK'} feature {key}: {feat['name']}")
        return 1 if bad else 0
    if a.cmd == "status":
        from .automation.context import open_context
        ctx = open_context(stores=("engine",), writable=())
        for b in ctx.engine.q("SELECT batch_date, status, total_completed, total_uploaded, email_status, cleanup_status "
                              "FROM carousel_batches ORDER BY batch_date DESC LIMIT 10"):
            print(b)
        for j in ctx.engine.q("SELECT job, run_key, status, started_at, error FROM job_runs ORDER BY id DESC LIMIT 15"):
            print({**j, "error": (j["error"] or "")[:120]})
        ctx.close(save=False)
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
