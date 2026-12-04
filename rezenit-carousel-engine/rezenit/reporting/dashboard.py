"""Google Sheets dashboard. The engine DB is the source of truth; tabs are rebuilt from it each run,
except the manual columns of "Performance Tracking", which are read back first and preserved."""
from __future__ import annotations

from datetime import timedelta

from ..integrations.drive_layout import APP
from ..util.log import get_logger
from ..util.timeutil import iso, today_ist

log = get_logger("dashboard")

TABS = ["Daily Overview", "Carousel Inventory", "Trend Research", "Research Sources", "Content Ideas",
        "Design Experiments", "Performance Tracking", "Errors and Job Logs"]
PERF_HEADER = ["Carousel ID", "Date", "Creator", "Topic", "Design style", "Category", "Published on (platform)",
               "Views", "Likes", "Comments", "Shares", "Saves", "Engagement rate", "Notes"]
MANUAL_COLS = ["Published on (platform)", "Views", "Likes", "Comments", "Shares", "Saves", "Notes"]


def ensure_spreadsheet(ctx) -> str:
    eng = ctx.engine
    sid = eng.get_kv("spreadsheet_id")
    if sid:
        return sid
    found = ctx.drive.find(parent=ctx.layout.root_id, props={APP: "dashboard"})
    if found:
        sid = found[0]["id"]
    elif ctx.mode == "fake":
        sid = ctx.drive.create_folder(ctx.settings.section("sheets")["spreadsheet_title"], ctx.layout.root_id,
                                      {APP: "dashboard"})["id"]
    else:
        from ..util.http import request
        meta = {"name": ctx.settings.section("sheets")["spreadsheet_title"], "parents": [ctx.layout.root_id],
                "mimeType": "application/vnd.google-apps.spreadsheet", "appProperties": {APP: "dashboard"}}
        sid = request("POST", "https://www.googleapis.com/drive/v3/files", headers=ctx.auth.headers(), json=meta).json()["id"]
    eng.set_kv("spreadsheet_id", sid)
    return sid


def _num(v):
    try:
        return int(str(v).replace(",", "")) if str(v).strip() != "" else None
    except ValueError:
        return None


def import_manual_performance(ctx, sid: str) -> int:
    """Read user-entered numbers from the Performance Tracking tab into performance_observations."""
    rows = ctx.sheets.get(sid, "Performance Tracking!A1:N2000")
    if not rows:
        return 0
    header = rows[0]
    idx = {h: i for i, h in enumerate(header)}
    n = 0
    for r in rows[1:]:
        get = lambda col: r[idx[col]] if col in idx and idx[col] < len(r) else ""  # noqa: E731
        cid, views = get("Carousel ID"), _num(get("Views"))
        if not cid or views is None:
            continue
        ctx.engine.upsert("performance_observations", {
            "carousel_id": cid, "platform": get("Published on (platform)") or "unspecified", "views": views,
            "likes": _num(get("Likes")), "comments": _num(get("Comments")), "shares": _num(get("Shares")),
            "saves": _num(get("Saves")), "collected_at": iso(), "data_source": "manual_sheet"},
            ["carousel_id", "platform", "data_source"])
        n += 1
    return n


def update(ctx) -> dict:
    s, eng = ctx.settings, ctx.engine
    sid = ensure_spreadsheet(ctx)
    ids = ctx.sheets.ensure_tabs(sid, TABS)
    imported = import_manual_performance(ctx, sid)
    since = (today_ist() - timedelta(days=s.section("sheets").get("history_days", 60))).isoformat()

    batches = eng.q("SELECT * FROM carousel_batches WHERE batch_date >= ? ORDER BY batch_date DESC", (since,))
    per_creator = s.batch["carousels_per_creator"]
    overview = [["Date", "Expected", "Generated", "Uploaded", *[s.creators[c]["display_name"] for c in s.creator_ids],
                 "Failed carousels", "Failed uploads", "Status", "Cleanup", "Email", "Sheets"]]
    for b in batches:
        cs = eng.q("SELECT creator, status, upload_status FROM carousels WHERE batch_id=?", (b["id"],))
        per = {c: sum(1 for x in cs if x["creator"] == c and x["status"] in ("validated", "uploaded")) for c in s.creator_ids}
        overview.append([b["batch_date"], b["total_expected"], b["total_completed"], b["total_uploaded"],
                         *[f"{per[c]}/{per_creator}" for c in s.creator_ids],
                         sum(1 for x in cs if x["status"] == "failed"), sum(1 for x in cs if x["upload_status"] == "failed"),
                         b["status"], b["cleanup_status"] or "", b["email_status"] or "", b["sheets_status"] or ""])

    cars = eng.q("SELECT * FROM carousels WHERE batch_date >= ? ORDER BY batch_date DESC, creator, sequence_number", (since,))
    inventory = [["Date", "Creator", "#", "Topic", "Hook", "Slides", "Category", "Design style", "Hook style", "Hook format",
                  "Feature", "Brand mention", "Save/share CTA", "Drive folder", "Evidence", "Inspired by", "Source", "Status", "Deleted"]]
    for c in cars:
        inventory.append([c["batch_date"], c["creator"], c["sequence_number"], c["topic"] or "", c["hook"] or "",
                          c["slide_count"] or "", c["category"] or "", c["design_style"] or "", c["hook_style"] or "",
                          (c.get("content") or {}).get("hook_format") or "", c["feature"] or "", c["primary_cta"] or "", c["secondary_cta"] or "",
                          f'=HYPERLINK("{c["folder_url"]}","open")' if c.get("folder_url") else "",
                          "; ".join(x["short"] for x in (c["research_sources"] or [])),
                          " ".join(t["url"] for t in (c["trend_refs"] or [])), c["source_kind"] or "",
                          c["status"], c["deletion_status"]])

    res = ctx.stores.get("research")
    trends = [["Platform", "Access method", "Topic", "Title", "Source URL", "Metrics (source post)", "Discovered",
               "Trend score", "Confidence", "Relevance", "Hook type", "Format", "Creative opportunity"]]
    sources = [["Run", "Platform", "Access method", "Status", "Found", "Stored", "Started", "Error / notes"]]
    if res is not None:
        t_since = (today_ist() - timedelta(days=14)).isoformat()
        for t in res.q("SELECT * FROM trends WHERE last_seen_at >= ? ORDER BY trend_score DESC LIMIT 300", (t_since,)):
            title = t["title"] if t["platform"] == "reddit" else (t["topic"] or t["title"])
            trends.append([t["platform"], t["access_method"], t["topic"] or "", title[:200], t["source_url"],
                           ", ".join(f"{k}={v}" for k, v in (t["engagement_metrics"] or {}).items()) or "unavailable",
                           t["discovered_at"][:16], t["trend_score"], t["confidence"], t["relevance_score"], t["hook_type"] or "",
                           t["content_format"] or "", " | ".join(t["suggested_angles"] or [])[:300]])
        for j in res.q("SELECT * FROM research_jobs ORDER BY id DESC LIMIT 300"):
            sources.append([j["run_id"], j["platform"], j["access_method"], j["status"], j["items_found"], j["items_stored"],
                            j["started_at"][:16], (j["error"] or j["notes"] or "")[:300]])
    sources.append([])
    sources.append(["EVIDENCE BANK", "Level", "Citation", "URL"])
    for e in s.evidence:
        sources.append([e["id"], e["level"], e["citation"], e.get("url", "")])

    ideas = [["Date", "Creator", "#", "Category", "Design style", "Hook style", "Slides", "Preferred feature", "Topic family",
              "Trend seeds", "Status"]]
    for i in eng.q("SELECT * FROM carousel_ideas WHERE created_at >= ? ORDER BY created_at DESC", (since,)):
        p = i["plan"]
        ideas.append([i["id"][:10], i["creator"], i["sequence_number"], p["category"], p["design_style"], p["hook_style"],
                      p["slide_count"], p["preferred_feature"], p["topic_family"],
                      " | ".join(t.get("title", "")[:60] for t in p.get("trend_seeds", [])), i["status"]])

    design = [["Carousel ID", "Creator", "Design style", "Palette", "Layout", "Category", "Hook style", "Notes", "Observations"]]
    for d in eng.q("SELECT * FROM design_experiments WHERE created_at >= ? ORDER BY id DESC", (since,)):
        design.append([d["carousel_id"], d["creator"], d["design_style"], d["palette"], d["layout"], d["category"],
                       d["hook_style"], d["experiment_notes"] or "", d["observations"] or ""])

    # Performance: keep manual entries, add a row for every new carousel.
    existing = {r[0]: r for r in ctx.sheets.get(sid, "Performance Tracking!A1:N3000")[1:] if r}
    obs = {o["carousel_id"]: o for o in eng.q("SELECT * FROM performance_observations")}
    perf = [PERF_HEADER]
    for c in cars:
        old = existing.get(c["id"], [])
        manual = {col: (old[PERF_HEADER.index(col)] if len(old) > PERF_HEADER.index(col) else "") for col in MANUAL_COLS}
        o = obs.get(c["id"])
        rate = ""
        if o and o["views"]:
            rate = round(((o["likes"] or 0) + (o["comments"] or 0) + (o["shares"] or 0) + (o["saves"] or 0)) / o["views"], 4)
        perf.append([c["id"], c["batch_date"], c["creator"], c["topic"] or "", c["design_style"] or "", c["category"] or "",
                     manual["Published on (platform)"], manual["Views"], manual["Likes"], manual["Comments"],
                     manual["Shares"], manual["Saves"], rate, manual["Notes"]])

    logs = [["Job", "Key", "Status", "Started", "Finished", "Error / details"]]
    for j in eng.q("SELECT * FROM job_runs ORDER BY id DESC LIMIT 200"):
        detail = j["error"] or "; ".join((j["details"] or {}).get("errors", [])) or ""
        logs.append([j["job"], j["run_key"], j["status"], j["started_at"][:16], (j["finished_at"] or "")[:16], detail[:400]])
    logs.append([])
    logs.append(["Cleanup log", "Target date", "Status", "Run at", "Action", "Detail"])
    for c in eng.q("SELECT * FROM cleanup_log ORDER BY id DESC LIMIT 200"):
        logs.append(["cleanup", c["target_date"], c["status"], c["run_at"][:16], c["action"], (c["detail"] or "")[:300]])

    for tab, rows in zip(TABS, [overview, inventory, trends, sources, ideas, design, perf, logs]):
        ctx.sheets.replace(sid, tab, rows)
    ctx.sheets.format_header(sid, {t: ids[t] for t in TABS if t in ids}, {"red": 0.16, "green": 0.1, "blue": 0.3})
    log.info("dashboard updated (%d manual performance rows imported)", imported)
    return {"spreadsheet_id": sid, "imported_performance": imported}
