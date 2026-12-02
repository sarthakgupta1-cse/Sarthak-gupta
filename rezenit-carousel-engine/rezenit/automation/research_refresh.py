"""Periodic research job (every 6 hours). Writes only research.sqlite."""
from __future__ import annotations

import traceback

from ..research.refresh import run_refresh
from ..store import supabase_mirror
from ..util.log import get_logger
from .context import Context

log = get_logger("research_job")


def run(ctx: Context, use_llm: bool = True) -> dict:
    res = ctx.research
    job = res.start_job("research", "refresh")
    try:
        summary = run_refresh(ctx.settings, res, use_llm=use_llm)
        statuses = {p: v["status"] for p, v in summary["platforms"].items()}
        status = "ok" if any(v == "ok" for v in statuses.values()) else "partial"
        res.finish_job(job, status, {"platforms": statuses, "annotated": summary["annotated"],
                                     "brave_remaining": summary["brave_remaining_this_month"]})
        # Prune old, low-value rows to keep the state file small.
        res.x("DELETE FROM trends WHERE last_seen_at < date('now', '-90 days') AND COALESCE(trend_score, 0) < 60")
        if supabase_mirror.enabled():
            supabase_mirror.mirror(res, ["trends", "research_jobs"])
        return summary
    except Exception as exc:  # noqa: BLE001
        res.finish_job(job, "failed", error=traceback.format_exc()[-4000:])
        log.error("research refresh failed: %s", exc)
        raise
