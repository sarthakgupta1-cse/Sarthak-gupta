"""Health check: configuration, credentials, API reachability, recent job outcomes.
Emails only when something needs attention (or always with --notify)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..config import env
from ..llm import LLMClient, LLMError
from ..reporting import email_report
from ..util.http import request
from ..util.timeutil import today_ist
from .context import Context


def run(ctx: Context, notify: bool = False) -> dict:
    s = ctx.settings
    checks: list[tuple[str, str, str]] = []   # (name, status ok|warn|fail, detail)

    def add(name, ok, detail="", warn=False):
        checks.append((name, "ok" if ok else ("warn" if warn else "fail"), detail))

    add("publishing disabled", s.section("publishing").get("enabled") is False, "engine never posts")
    add("Google OAuth configured", s.google_configured(), "GOOGLE_CLIENT_ID/SECRET/REFRESH_TOKEN")
    if ctx.google and ctx.auth:
        try:
            ctx.auth.token()
            add("Google token refresh", True)
            add("Drive root folder", bool(ctx.layout and ctx.layout.root_id), ctx.layout.root_id if ctx.layout else "")
        except Exception as exc:  # noqa: BLE001
            add("Google token refresh", False, str(exc)[:300])
    add("REPORT_RECIPIENT set", bool(s.report_recipient()))
    llm = LLMClient(s)
    if llm.available():
        try:   # free call: listing models uses no generation quota
            models = set(llm.list_models())
            wanted = llm.models_for("write")
            present = [m for m in wanted if m in models]
            add("Gemini key", bool(present), f"{len(present)}/{len(wanted)} configured writing models available"
                + ("" if len(present) == len(wanted) else f" (missing: {', '.join(m for m in wanted if m not in models)})"),
                warn=bool(present))
        except LLMError as exc:
            add("Gemini key", False, str(exc)[:300])
    else:
        add("Gemini key", False, "GEMINI_API_KEY missing — the reserve library will be used for every slot")
    add("Brave Search key", bool(env("BRAVE_SEARCH_API_KEY")), "6 platforms fall back to 'unavailable' without it", warn=True)
    add("YouTube Data API key", bool(env("YOUTUBE_API_KEY")), "optional — YouTube then uses the search index", warn=True)
    try:
        r = request("GET", "https://arctic-shift.photon-reddit.com/api/posts/search",
                    params={"subreddit": "pornfree", "limit": 1}, retries=1, timeout=30)
        add("Arctic Shift (Reddit)", bool(r.json().get("data") is not None))
    except Exception as exc:  # noqa: BLE001
        add("Arctic Shift (Reddit)", False, str(exc)[:200], warn=True)

    eng = ctx.engine
    today = today_ist().isoformat()
    # Tomorrow's batch may already exist (written ahead at midday): report the latest batch up to today.
    last = eng.one("SELECT * FROM carousel_batches WHERE batch_date <= ? ORDER BY batch_date DESC LIMIT 1", (today,))
    if last:
        running = last["status"] in ("planning", "in_progress")
        add("latest batch", last["status"] == "completed",
            f"{last['batch_date']}: {last['status']}" + (" (a run is in progress)" if running else ""),
            warn=running or last["batch_date"] != today)
    res = ctx.stores.get("research")
    if res is not None:
        lr = res.get_kv("last_research_run")
        fresh = bool(lr) and datetime.fromisoformat(lr) > datetime.now(timezone.utc) - timedelta(hours=14)
        add("research freshness", fresh, f"last run {lr}", warn=True)
    failed = [c for c in checks if c[1] == "fail"]
    result = {"checks": [{"name": n, "status": st, "detail": d} for n, st, d in checks], "failed": len(failed)}
    if failed or notify:
        body = "\n".join(f"[{st.upper():4}] {n}: {d}" for n, st, d in checks)
        email_report.send_error(ctx, f"Health check: {len(failed)} problem(s)" if failed else "Health check OK", body)
    return result
