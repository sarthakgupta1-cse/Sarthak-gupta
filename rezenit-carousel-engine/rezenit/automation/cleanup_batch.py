"""Daily cleanup (11:00 IST): delete the PREVIOUS calendar day's carousel folders — and nothing else.

Safety rules (all must hold, otherwise the job aborts without deleting and emails an error):
  1. Target date = yesterday in Asia/Kolkata (or an explicit past --date). Today/future are refused.
  2. Scheduled runs refuse to act before 11:00 IST.
  3. Candidates are found by Drive appProperties (role=date, batch_date=target) INSIDE the three
     creator folders, whose IDs come from the engine's own root folder — never by name.
  4. Each date folder's parent must be its creator folder; each creator folder's parent must be
     the Rezenit root; the folder name must equal the target date.
  5. The batch must exist in the engine DB with the same batch id as the folder metadata.
  6. Every child folder must be a carousel folder carrying the same batch id/date; any unknown
     child aborts the run (someone may have put something there by hand).
`sweep()` applies the same per-date checks to EVERY past date that still has engine date folders,
so a late or dropped GitHub cron never leaves old carousels behind; generation and write-ahead
runs call it at the end (it refuses quietly before 11:00 IST).
Deletion moves folders to Drive Trash by default (recoverable 30 days). Retries use exponential
backoff. Running twice is harmless: already-trashed folders are no longer found.
"""
from __future__ import annotations

import time
import traceback
from datetime import date, datetime

from ..integrations.drive_layout import APP
from ..reporting import email_report
from ..util.log import get_logger
from ..util.timeutil import IST, iso, now_utc, today_ist
from .context import Context

log = get_logger("cleanup")


class CleanupAbort(RuntimeError):
    pass


def _retry(fn, attempts: int = 4, base: float = 2.0, sleep=time.sleep):
    for i in range(attempts):
        try:
            return fn()
        except Exception:  # noqa: BLE001
            if i == attempts - 1:
                raise
            sleep(base * (2 ** i))


def find_targets(ctx: Context, target: str, batch: dict | None) -> list[dict]:
    """Return verified deletion targets: [{creator, date_folder, carousels: [folder...]}]. Raises CleanupAbort."""
    drive, layout = ctx.drive, ctx.layout
    targets = []
    for creator, creator_fid in layout.creator_ids.items():
        cf = drive.get(creator_fid)
        if layout.root_id not in (cf.get("parents") or []):
            raise CleanupAbort(f"creator folder {creator} is not inside the Rezenit root")
        if (cf.get("appProperties") or {}).get(APP) != "creator":
            raise CleanupAbort(f"creator folder {creator} lost its engine metadata")
        found = drive.find(parent=creator_fid, props={APP: "date", "rezenit_batch_date": target}, folders_only=True)
        if len(found) > 1:
            raise CleanupAbort(f"{len(found)} date folders for {creator}/{target}; expected at most one")
        for df in found:
            props = df.get("appProperties") or {}
            if df["name"] != target:
                raise CleanupAbort(f"date folder name '{df['name']}' != target '{target}'")
            if creator_fid not in (df.get("parents") or []):
                raise CleanupAbort("date folder parent mismatch")
            if props.get("rezenit_creator") != creator:
                raise CleanupAbort(f"date folder creator metadata mismatch for {creator}")
            if batch is None:
                raise CleanupAbort(f"Drive has a {target} folder for {creator} but the engine has no batch record "
                                   f"for that date — refusing to delete without a confident match")
            if props.get("rezenit_batch_id") != batch["id"]:
                raise CleanupAbort(f"batch id mismatch for {creator}/{target}: {props.get('rezenit_batch_id')} != {batch['id']}")
            children = drive.find(parent=df["id"])
            carousels = []
            for ch in children:
                cp = ch.get("appProperties") or {}
                if cp.get(APP) != "carousel" or cp.get("rezenit_batch_id") != batch["id"] or cp.get("rezenit_batch_date") != target:
                    raise CleanupAbort(f"unexpected item '{ch['name']}' inside {creator}/{target}; refusing to delete")
                carousels.append(ch)
            targets.append({"creator": creator, "date_folder": df, "carousels": carousels})
    return targets


def run(ctx: Context, target_date: str | None = None, now: datetime | None = None, scheduled: bool = True,
        sleep=time.sleep) -> dict:
    s = ctx.settings
    eng = ctx.engine
    now = now or now_utc()
    today = today_ist(now)
    target = target_date or (today.fromordinal(today.toordinal() - 1)).isoformat()
    job_id = eng.start_job("cleanup", target)
    result = {"target_date": target, "deleted": [], "failed": [], "status": "ok"}
    try:
        if not ctx.google:
            raise CleanupAbort("Google Drive is not configured; nothing can be cleaned")
        if date.fromisoformat(target) >= today:
            raise CleanupAbort(f"refusing to delete {target}: it is not before today ({today}) in IST")
        local_hour = now.astimezone(IST).hour
        if scheduled and local_hour < s.section("drive").get("cleanup_earliest_hour_ist", 11):
            raise CleanupAbort(f"scheduled cleanup refused at {now.astimezone(IST):%H:%M} IST (earliest 11:00)")
        batch = eng.one("SELECT * FROM carousel_batches WHERE batch_date=?", (target,))
        targets = find_targets(ctx, target, batch)
        if not targets:
            log.info("no folders for %s — already clean", target)
            result["status"] = "nothing_to_delete"
            if batch:
                eng.update("carousel_batches", {"id": batch["id"]}, {"cleanup_status": "clean", "cleanup_at": iso()})
            eng.finish_job(job_id, "ok", result)
            return result
        mode = s.section("drive").get("cleanup_mode", "trash")
        for t in targets:
            df = t["date_folder"]
            try:
                _retry(lambda: ctx.drive.trash(df["id"]) if mode == "trash" else ctx.drive.delete(df["id"]), sleep=sleep)
                for ch in t["carousels"]:
                    cid = (ch.get("appProperties") or {}).get("rezenit_carousel_id")
                    eng.insert("cleanup_log", {"run_at": iso(), "target_date": target, "carousel_id": cid,
                                               "folder_id": ch["id"], "action": mode, "status": "ok", "detail": ch["name"]})
                    if cid:
                        eng.update("carousels", {"id": cid}, {"deletion_status": "deleted", "deleted_at": iso()})
                eng.insert("cleanup_log", {"run_at": iso(), "target_date": target, "folder_id": df["id"], "action": mode,
                                           "status": "ok", "detail": f"{t['creator']}/{df['name']} ({len(t['carousels'])} carousels)"})
                result["deleted"].append(f"{t['creator']}/{df['name']} ({len(t['carousels'])} carousels)")
            except Exception as exc:  # noqa: BLE001
                eng.insert("cleanup_log", {"run_at": iso(), "target_date": target, "folder_id": df["id"], "action": mode,
                                           "status": "failed", "detail": str(exc)[:500]})
                for ch in t["carousels"]:
                    cid = (ch.get("appProperties") or {}).get("rezenit_carousel_id")
                    if cid:
                        eng.update("carousels", {"id": cid}, {"deletion_status": "failed"})
                result["failed"].append(f"{t['creator']}/{df['name']}: {exc}")
        result["status"] = "ok" if not result["failed"] else ("partial" if result["deleted"] else "failed")
        if batch:
            eng.update("carousel_batches", {"id": batch["id"]}, {
                "cleanup_status": {"ok": "deleted", "partial": "partially_deleted", "failed": "delete_failed"}[result["status"]],
                "cleanup_at": iso(), **({"status": "deleted"} if result["status"] == "ok" else {})})
        eng.finish_job(job_id, result["status"], result)
        if result["failed"]:
            email_report.send_error(ctx, f"Cleanup for {target} had failures", "\n".join(result["failed"]))
        return result
    except CleanupAbort as exc:
        log.error("cleanup aborted: %s", exc)
        result.update(status="aborted", reason=str(exc))
        eng.insert("cleanup_log", {"run_at": iso(), "target_date": target, "action": "abort", "status": "skipped",
                                   "detail": str(exc)[:500]})
        eng.finish_job(job_id, "failed", result, error=str(exc))
        if ctx.google and "earliest 11:00" not in str(exc):
            email_report.send_error(ctx, f"Cleanup for {target} stopped without deleting anything", str(exc))
        return result
    except Exception as exc:  # noqa: BLE001
        tb = traceback.format_exc()
        result.update(status="failed", reason=str(exc))
        eng.finish_job(job_id, "failed", result, error=tb[-4000:])
        email_report.send_error(ctx, f"Cleanup for {target} crashed", tb)
        return result


def past_dates(ctx: Context, today: date) -> list[str]:
    """Every date before `today` that still has an engine date folder inside a creator folder."""
    dates = set()
    for creator_fid in ctx.layout.creator_ids.values():
        for df in ctx.drive.find(parent=creator_fid, props={APP: "date"}, folders_only=True):
            d = (df.get("appProperties") or {}).get("rezenit_batch_date", "")
            try:
                if date.fromisoformat(d) < today:
                    dates.add(d)
            except ValueError:
                continue
    return sorted(dates)


def sweep(ctx: Context, now: datetime | None = None, scheduled: bool = True, sleep=time.sleep) -> dict:
    """Clean every past date still on Drive (each with the full single-date safety checks)."""
    now = now or now_utc()
    today = today_ist(now)
    out = {"mode": "sweep", "dates": {}, "deleted": [], "failed": [], "status": "nothing_to_delete"}
    if not ctx.google:
        out.update(status="aborted", reason="Google Drive is not configured; nothing can be cleaned")
        return out
    if scheduled and now.astimezone(IST).hour < ctx.settings.section("drive").get("cleanup_earliest_hour_ist", 11):
        out.update(status="skipped", reason=f"sweep waits until 11:00 IST (now {now.astimezone(IST):%H:%M})")
        return out
    try:
        dates = past_dates(ctx, today)
    except Exception as exc:  # noqa: BLE001
        out.update(status="failed", reason=f"could not list Drive folders: {exc}")
        return out
    for d in dates:
        r = run(ctx, d, now=now, scheduled=scheduled, sleep=sleep)
        out["dates"][d] = r["status"]
        out["deleted"] += r["deleted"]
        out["failed"] += r["failed"] + ([f"{d}: {r.get('reason')}"] if r["status"] in ("aborted", "failed") else [])
    if out["failed"]:
        out["status"] = "partial" if out["deleted"] else "failed"
    elif out["deleted"]:
        out["status"] = "ok"
    return out
