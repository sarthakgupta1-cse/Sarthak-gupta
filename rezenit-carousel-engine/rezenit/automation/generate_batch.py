"""Daily generation job (08:00 IST).

Checkpointed and idempotent:
  plan (carousel_ideas) → write (carousels.status=written) → render+validate (validated)
  → upload (uploaded, with Drive folder id) → dashboard → email.
A re-run (manual, retry, or duplicate cron firing) resumes from the first unfinished step,
never re-plans a planned day, and never uploads a carousel twice (deterministic ids +
Drive metadata adoption). A completed + reported batch is a no-op unless --force.
"""
from __future__ import annotations

import json
import shutil
import traceback
from pathlib import Path

from ..content.engine import day_level_problems, produce, reserve_carousel
from ..content.memory import ContentMemory
from ..content.planner import plan_batch
from ..integrations.drive_layout import ensure_date_folder
from ..integrations.uploader import upload_carousel
from ..llm import LLMClient
from ..rendering import story
from ..rendering.look import apply_look, choose_look
from ..rendering.renderer import Renderer
from ..rendering.validation import blocking_render_issues
from ..reporting import dashboard, email_report
from ..store import supabase_mirror
from ..util.log import get_logger
from ..util.timeutil import iso, today_ist
from .context import Context

log = get_logger("generate")


def batch_id_for(date: str) -> str:
    return f"BATCH-{date}"


def _carousel_rows(eng, batch_id: str) -> dict[tuple[str, int], dict]:
    return {(r["creator"], r["sequence_number"]): r for r in eng.q("SELECT * FROM carousels WHERE batch_id=?", (batch_id,))}


def _save_carousel(eng, car: dict) -> None:
    row = {k: car.get(k) for k in (
        "id", "batch_id", "batch_date", "creator", "sequence_number", "topic", "topic_slug", "hook", "category",
        "design_style", "hook_style", "topic_family", "feature", "primary_cta", "secondary_cta", "secondary_cta_type",
        "slide_count", "content", "caption", "hashtags", "research_sources", "trend_refs", "source_kind", "status",
        "qc_report", "folder_id", "folder_url", "drive_files", "attempts", "last_error", "uploaded_at", "upload_status")}
    row = {k: v for k, v in row.items() if v is not None}
    row.setdefault("created_at", iso())
    row["updated_at"] = iso()
    eng.upsert("carousels", row, ["id"])


def write_files(car: dict, out_dir: Path, settings) -> list[Path]:
    """Accompanying files next to the slides."""
    links = settings.brand["links"]
    # No store links in the caption file: promotion stays subtle (links are kept in carousel_metadata.json).
    caption = car["caption"].rstrip() + "\n\n" + " ".join(car["hashtags"]) + "\n"
    (out_dir / "caption.txt").write_text(caption, encoding="utf-8")
    (out_dir / "hashtags.txt").write_text("\n".join(car["hashtags"]) + "\n", encoding="utf-8")
    research = {"evidence_sources": car["research_sources"], "trend_inspiration": car["trend_refs"],
                "inspiration_mode": car["content"].get("inspiration_mode"),
                "note": "Trend items show what resonated publicly; this carousel's wording and visuals are original."}
    (out_dir / "research.json").write_text(json.dumps(research, indent=2, ensure_ascii=False), encoding="utf-8")
    meta = {k: car.get(k) for k in ("id", "batch_id", "batch_date", "creator", "sequence_number", "topic", "hook",
                                    "category", "design_style", "hook_style", "topic_family", "feature", "primary_cta",
                                    "secondary_cta", "secondary_cta_type", "slide_count", "source_kind")}
    meta.update({"brand_mention": car.get("primary_cta"), "store_links_for_reference": links,
                 "created_at": iso(), "concept": car["content"].get("concept"), "metaphor": car["content"].get("metaphor"),
                 "qc_warnings": [i["msg"] for i in car.get("qc_report", {}).get("issues", []) if i["severity"] == "warn"],
                 "slides": [{k: s.get(k) for k in ("index", "role", "kicker", "headline", "body", "bullets", "citations")}
                            for s in car["content"]["slides"]], "publishing": "manual review only — never auto-published"})
    (out_dir / "carousel_metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    slides = sorted(out_dir.glob("slide-*.png"))
    return slides + [out_dir / n for n in ("caption.txt", "hashtags.txt", "research.json", "carousel_metadata.json")]


def replace_existing(ctx: Context, date: str, bid: str) -> dict:
    """Throw away a day's batch so it can be generated again: move its carousel folders to Drive Trash
    (only folders whose metadata matches this batch and carousel), then clear its rows and plan.
    The old carousels stay in content memory, so the new ones get different topics and hooks."""
    eng = ctx.engine
    rows = eng.q("SELECT * FROM carousels WHERE batch_id=?", (bid,))
    trashed, skipped = [], []
    for r in rows:
        fid = r.get("folder_id")
        if not (ctx.google and fid):
            continue
        try:
            f = ctx.drive.get(fid)
        except Exception as exc:  # noqa: BLE001
            skipped.append(f"{r['id']}: not found ({exc})")
            continue
        props = f.get("appProperties") or {}
        if f.get("trashed") or props.get("rezenit_carousel_id") != r["id"] or props.get("rezenit_batch_id") != bid:
            skipped.append(f"{r['id']}: metadata mismatch or already trashed")
            continue
        ctx.drive.trash(fid)
        trashed.append(f["name"])
        eng.insert("cleanup_log", {"run_at": iso(), "target_date": date, "carousel_id": r["id"], "folder_id": fid,
                                   "action": "trash", "status": "ok", "detail": f"replaced: {f['name']}"})
    eng.x("DELETE FROM design_experiments WHERE carousel_id IN (SELECT id FROM carousels WHERE batch_id=?)", (bid,))
    eng.x("DELETE FROM carousels WHERE batch_id=?", (bid,))
    eng.x("DELETE FROM carousel_ideas WHERE batch_id=?", (bid,))
    n = int(eng.get_kv(f"replace_count:{date}", "0")) + 1
    eng.set_kv(f"replace_count:{date}", str(n))
    if eng.one("SELECT id FROM carousel_batches WHERE id=?", (bid,)):
        eng.update("carousel_batches", {"id": bid}, {"status": "planning", "total_completed": 0, "total_uploaded": 0,
                                                     "email_status": None, "sheets_status": None,
                                                     "notes": {"replaced": n, "trashed": len(trashed)}})
    ctx.save()
    log.info("replaced batch %s: %d folders moved to Trash, %d skipped", date, len(trashed), len(skipped))
    return {"trashed": trashed, "skipped": skipped, "replace_count": n}


def run(ctx: Context, batch_date: str | None = None, force: bool = False, skip_email: bool = False,
        llm: LLMClient | None = None, replace: bool = False, write_only: bool = False) -> dict:
    """write_only=True is the midday write-ahead for TOMORROW's batch: plan + write with Gemini only
    (no reserve fallback, no rendering, upload or email). The 08:00 run then renders what is ready
    and retries anything still unwritten on a fresh Gemini quota day before using the reserve library."""
    s = ctx.settings
    eng = ctx.engine
    date = batch_date or today_ist().isoformat()
    bid = batch_id_for(date)
    job_id = eng.start_job("write_ahead" if write_only else "generate", date)
    summary: dict = {"date": date, "batch_id": bid, "errors": []}
    try:
        memory = ContentMemory(eng)
        memory.seed_legacy()
        if replace:
            summary["replaced"] = replace_existing(ctx, date, bid)
        batch = eng.one("SELECT * FROM carousel_batches WHERE batch_date=?", (date,))
        if batch and batch["status"] == "completed" and batch["email_status"] == "sent" and not force:
            log.info("batch %s already completed and reported — nothing to do", date)
            eng.finish_job(job_id, "skipped", {"reason": "already completed"})
            return {**summary, "status": "skipped"}
        expected = len(s.creator_ids) * s.batch["carousels_per_creator"]
        if not batch:
            eng.insert("carousel_batches", {"id": bid, "batch_date": date, "status": "planning", "total_expected": expected,
                                            "started_at": iso()})
        eng.x("UPDATE carousel_batches SET run_attempts = run_attempts + 1, status = CASE WHEN status='completed' "
              "THEN status ELSE 'in_progress' END WHERE id=?", (bid,))

        # ---------------------------------------------------------------- 1. plan (once per day)
        ideas = eng.q("SELECT * FROM carousel_ideas WHERE batch_id=? ORDER BY creator, sequence_number", (bid,))
        if not ideas:
            salt = eng.get_kv(f"replace_count:{date}", "")
            for p in plan_batch(s, eng, ctx.stores.get("research"), date, salt=salt):
                d = p.to_dict()
                eng.insert("carousel_ideas", {"id": f"{date}-{p.creator}-{p.sequence_number:02d}", "batch_id": bid,
                                              "creator": p.creator, "sequence_number": p.sequence_number, "plan": d,
                                              "trend_references": [t["id"] for t in p.trend_seeds], "created_at": iso(),
                                              "status": "planned"})
            ctx.save()
            ideas = eng.q("SELECT * FROM carousel_ideas WHERE batch_id=? ORDER BY creator, sequence_number", (bid,))
        plans = {(i["creator"], i["sequence_number"]): i["plan"] for i in ideas}

        # ---------------------------------------------------------------- 2. write
        llm = llm or LLMClient(s, eng)
        reserve_used: set[str] = set()      # reserve keys used in this run
        rows = _carousel_rows(eng, bid)
        produced = 0                        # carousels written in THIS run (0 = all written at midday)
        for creator in s.creator_ids:
            todo = [plans[k] for k in sorted(plans) if k[0] == creator and
                    (k not in rows or rows[k]["status"] in ("planned", "failed"))]
            if not todo:
                continue
            taken = [r["topic"] for r in _carousel_rows(eng, bid).values() if r.get("topic")]
            results = produce(s, llm, memory, creator, todo, bid, date, taken, reserve_used,
                              allow_reserve=not write_only)
            produced += sum(1 for c in results.values() if c.get("status") == "written")
            for seq, car in results.items():
                if car.get("status") == "failed":
                    plan = plans[(creator, seq)]
                    _save_carousel(eng, {"id": f"{date}-{creator}-{seq:02d}", "batch_id": bid, "batch_date": date,
                                         "creator": creator, "sequence_number": seq, "status": "failed",
                                         "design_style": plan["design_style"], "category": plan["category"],
                                         "last_error": car["last_error"], "upload_status": "pending"})
                    summary["errors"].append(f"{creator} #{seq}: content failed — {car['last_error'][:200]}")
                else:
                    _save_carousel(eng, car)
            ctx.save()

        # ---------------------------------------------------------------- 2b. day-level diversity
        # Skipped when nothing new was written (the write-ahead already balanced the day): saves quota.
        written = [r for r in _carousel_rows(eng, bid).values() if r["status"] == "written"]
        problems = day_level_problems(s, written) if produced else {}
        for cid, msgs in problems.items():
            row = next(r for r in written if r["id"] == cid)
            plan = plans[(row["creator"], row["sequence_number"])]
            taken = [r["topic"] for r in written if r["id"] != cid]
            # allow_reserve=False: if the rewrite fails we keep the (good) original, never swap in a reserve.
            res = produce(s, llm, memory, row["creator"], [plan], bid, date, taken, reserve_used,
                          initial_feedback={row["sequence_number"]: msgs}, allow_reserve=False)
            car = res.get(row["sequence_number"])
            if car and car.get("status") == "written":
                _save_carousel(eng, car)
            else:
                log.warning("diversity rewrite failed for %s; keeping original (%s)", cid, msgs)
        ctx.save()
        if write_only:
            rows = list(_carousel_rows(eng, bid).values())
            ready = sum(1 for r in rows if r["status"] == "written")
            summary.update(status="prewritten", written=ready, expected=expected, llm_calls=llm.calls,
                           llm_models=getattr(llm, "model_counts", {}), llm_failures=getattr(llm, "failures", {}))
            log.info("write-ahead for %s: %d/%d carousels written by Gemini; the 08:00 run does the rest",
                     date, ready, expected)
            eng.finish_job(job_id, "ok", summary)
            ctx.save()
            return summary

        # ---------------------------------------------------------------- 3. render, validate, upload
        out_root = s.output_dir / date
        with Renderer() as renderer:
            for key in sorted(plans):
                creator, seq = key
                row = _carousel_rows(eng, bid).get(key)
                if not row or row["status"] not in ("written", "validated"):
                    continue
                if row["upload_status"] in ("uploaded", "not_configured") and row["status"] == "validated" and \
                        (out_root / creator / row["id"]).exists():
                    continue
                if row["upload_status"] == "uploaded":
                    continue
                car = row
                base_design = s.designs[creator]

                def looks_today():
                    return [r["content"].get("look") for r in _carousel_rows(eng, bid).values()
                            if r["creator"] == creator and r["id"] != car["id"] and (r.get("content") or {}).get("look")]
                ok, render_issues = False, []
                taken_today = {r["topic"] for r in _carousel_rows(eng, bid).values() if r.get("topic")}
                # Render ladder: 2 layouts → shorter rewrite → up to 3 reserve carousels. The folder name is
                # recomputed every time because a replacement carousel has a different topic slug.
                for attempt in range(6):
                    # Each carousel keeps one look (stored with it); a layout failure tries a fresh look first.
                    use_story = story.enabled(s)
                    stale = bool(car["content"].get("look")) and (car["content"]["look"].get("format") == "story") != use_story
                    if not car["content"].get("look") or stale or attempt in (1, 3):
                        if use_story:
                            car["content"]["look"] = story.choose_story_look(s, memory, creator, car, date, looks_today(),
                                                                             attempt)
                        else:
                            car["content"]["look"] = choose_look(base_design, memory, creator, car["id"], date,
                                                                 looks_today(), attempt)
                        _save_carousel(eng, car)
                    if use_story:
                        try:
                            design = story.story_design(s, base_design, car["content"]["look"])
                        except Exception as exc:  # noqa: BLE001 — images not bundled: plain colour instead
                            log.warning("%s: background images unavailable (%s); using a plain background", car["id"], exc)
                            car["content"]["look"] = story.choose_story_look(s, memory, creator, car, date, [], 0)
                            car["content"]["look"].update(mode="plain", frame="story-plain", art=[],
                                                          palette=(s.story["creators"].get(creator, {}).get("palettes")
                                                                   or ["Black"])[0])
                            design = story.story_design(s, base_design, car["content"]["look"])
                    else:
                        design = apply_look(base_design, car["content"]["look"])
                    out_dir = out_root / creator / f"{date}_{seq:02d}_{car['topic_slug']}"
                    if out_dir.exists():
                        shutil.rmtree(out_dir)
                    results = renderer.render_carousel(car, design, out_dir)
                    render_issues = blocking_render_issues(results)
                    if not render_issues:
                        ok = True
                        if use_story:                     # CC BY gym photos are credited in the caption
                            car["caption"] = story.caption_with_credits(car.get("caption") or "", s,
                                                                        car["content"]["look"])
                        break
                    log.warning("%s render attempt %d failed: %s", car["id"], attempt + 1, render_issues[:4])
                    shutil.rmtree(out_dir, ignore_errors=True)
                    new = None
                    if attempt == 1 and car.get("source_kind") == "llm":   # shorter rewrite of the same idea
                        res = produce(s, llm, memory, creator, [plans[key]], bid, date, sorted(taken_today),
                                      reserve_used, allow_reserve=False,
                                      initial_feedback={seq: [f"Layout check failed ({'; '.join(render_issues[:3])}). "
                                                              "Shorten every slide's text by about 30%."]})
                        new = res.get(seq) if res.get(seq, {}).get("status") == "written" else None
                    elif attempt >= 2:                                      # fall back to the reserve library
                        new = reserve_carousel(s, memory, plans[key], bid, date, reserve_used, taken_today)
                        if new:
                            new["content"]["look"] = car["content"].get("look")
                    if new:
                        new["qc_report"].setdefault("issues", []).append(
                            {"severity": "warn", "code": "render_replaced", "slide": None,
                             "msg": f"replaced after layout failure: {'; '.join(render_issues[:2])}"})
                        _save_carousel(eng, new)
                        car = _carousel_rows(eng, bid)[key]
                if not ok:
                    _save_carousel(eng, {**car, "status": "failed", "last_error": "render validation: " + "; ".join(render_issues[:6])})
                    summary["errors"].append(f"{car['id']}: failed visual validation — {render_issues[:3]}")
                    ctx.save()
                    continue
                shutil.rmtree(out_dir / "_html", ignore_errors=True)
                files = write_files(car, out_dir, s)
                car["status"] = "validated"
                if ctx.google:
                    try:
                        date_fid = ensure_date_folder(ctx.drive, ctx.layout, creator, date, bid)
                        up = upload_carousel(ctx.drive, ctx.layout, car, files, date_fid)
                        car.update(folder_id=up["folder_id"], folder_url=up["folder_url"],
                                   drive_files=up.get("files", {}), upload_status="uploaded", uploaded_at=iso(),
                                   status="uploaded")
                        folders = eng.one("SELECT date_folder_ids FROM carousel_batches WHERE id=?",
                                          (bid,))["date_folder_ids"] or {}
                        folders[creator] = date_fid
                        eng.update("carousel_batches", {"id": bid}, {"date_folder_ids": folders})
                    except Exception as exc:  # noqa: BLE001
                        car.update(upload_status="failed", last_error=f"upload: {exc}")
                        summary["errors"].append(f"{car['id']}: upload failed — {exc}")
                else:
                    car["upload_status"] = "not_configured"
                _save_carousel(eng, car)
                if car["status"] in ("uploaded", "validated"):
                    memory.remember(car)
                    eng.insert("design_experiments", {
                        "carousel_id": car["id"], "creator": creator, "design_style": car["design_style"],
                        "palette": car["content"]["look"]["palette"],
                        "layout": f"{car['design_style']} · frame {car['content']['look']['frame']} · {car['content']['look']['fonts']}"
                                  f" · hl {car['content']['look'].get('highlight', '-')}"
                                  + (f" · cta {car['content']['look']['cta']['variant']}" if car['content']['look'].get('cta') else ""),
                        "category": car["category"], "hook_style": car["hook_style"],
                        "experiment_notes": f"{car['content'].get('inspiration_mode')} · {car['content'].get('visual_concept', '')}"[:300],
                        "created_at": iso()}, ignore=True)
                ctx.save()

        # ---------------------------------------------------------------- 4. finalize batch status
        rows = list(_carousel_rows(eng, bid).values())
        done_ok = [r for r in rows if r["status"] in ("validated", "uploaded")]
        uploaded = [r for r in rows if r["upload_status"] == "uploaded"]
        target_ok = uploaded if ctx.google else done_ok
        status = "completed" if len(target_ok) == expected else ("partial" if target_ok else "failed")
        eng.update("carousel_batches", {"id": bid}, {"status": status, "total_completed": len(done_ok),
                                                     "total_uploaded": len(uploaded), "completed_at": iso()})
        summary.update(status=status, completed=len(done_ok), uploaded=len(uploaded), expected=expected,
                       llm_calls=llm.calls, llm_models=getattr(llm, "model_counts", {}),
                       llm_failures=getattr(llm, "failures", {}),
                       from_reserve=sum(1 for r in rows if r["source_kind"] == "reserve" and r in done_ok),
                       reserve_repeats=sum(1 for r in rows if any(i.get("code") == "reserve_repeat" for i in
                                                                  (r["qc_report"] or {}).get("issues", []))))
        ctx.save()

        # ---------------------------------------------------------------- 5. dashboard + email
        if ctx.google:
            try:
                dashboard.update(ctx)
                eng.update("carousel_batches", {"id": bid}, {"sheets_status": "updated"})
            except Exception as exc:  # noqa: BLE001
                eng.update("carousel_batches", {"id": bid}, {"sheets_status": f"failed: {exc}"[:300]})
                summary["errors"].append(f"Sheets update failed: {exc}")
        batch = eng.one("SELECT * FROM carousel_batches WHERE id=?", (bid,))
        if not skip_email:
            email_status = email_report.send_daily(ctx, date, summary)
            eng.update("carousel_batches", {"id": bid}, {"email_status": email_status})
            summary["email"] = email_status
        if supabase_mirror.enabled():
            try:
                supabase_mirror.mirror(eng, ["carousel_batches", "carousels", "carousel_ideas", "design_experiments", "job_runs"])
            except Exception as exc:  # noqa: BLE001
                summary["errors"].append(f"Supabase mirror failed: {exc}")
        eng.finish_job(job_id, "ok" if status == "completed" else status, summary)
        return summary
    except Exception as exc:  # noqa: BLE001
        tb = traceback.format_exc()
        log.error("generation crashed: %s\n%s", exc, tb)
        eng.finish_job(job_id, "failed", summary, error=tb[-4000:])
        try:
            ctx.save()
            email_report.send_error(ctx, f"Generation job crashed for {date}", tb)
        except Exception:  # noqa: BLE001
            pass
        raise
