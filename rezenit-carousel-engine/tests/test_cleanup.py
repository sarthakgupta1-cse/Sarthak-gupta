from datetime import datetime, timezone
from pathlib import Path

from rezenit.automation import cleanup_batch, sandbox_test
from rezenit.automation.context import open_context
from rezenit.integrations.drive_layout import APP, ensure_date_folder
from rezenit.integrations.uploader import upload_carousel
from rezenit.util.timeutil import iso

NOON_IST = datetime(2026, 12, 1, 6, 30, tzinfo=timezone.utc)     # 12:00 IST on 1 Dec
EARLY_IST = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)     # 08:30 IST


def seed(ctx, day, tmp: Path, n=2, record=True):
    bid = f"BATCH-{day}"
    if record:
        ctx.engine.insert("carousel_batches", {"id": bid, "batch_date": day, "status": "completed", "total_expected": n},
                          ignore=True)
    for creator in ctx.settings.creator_ids:
        dfid = ensure_date_folder(ctx.drive, ctx.layout, creator, day, bid)
        for seq in range(1, n + 1):
            car = {"id": f"{day}-{creator}-{seq:02d}", "batch_id": bid, "batch_date": day, "creator": creator,
                   "sequence_number": seq, "topic_slug": "T"}
            f = tmp / f"{car['id']}.png"
            f.write_bytes(b"x" * 10)
            upload_carousel(ctx.drive, ctx.layout, car, [f], dfid)
            if record:
                ctx.engine.insert("carousels", {"id": car["id"], "batch_id": bid, "batch_date": day, "creator": creator,
                                                "sequence_number": seq, "status": "uploaded", "created_at": iso(),
                                                "updated_at": iso()}, ignore=True)


def live_dates(ctx):
    return sorted({f["appProperties"]["rezenit_batch_date"] for fid in ctx.layout.creator_ids.values()
                   for f in ctx.drive.find(parent=fid, props={APP: "date"})})


def test_deletes_only_yesterday(tmp_path):
    ctx = open_context(fake=True, stores=("engine",))
    seed(ctx, "2026-11-30", tmp_path)
    seed(ctx, "2026-12-01", tmp_path)
    unrelated = ctx.drive.create_folder("2026-11-30", None, {})          # same name, not ours, outside root
    res = cleanup_batch.run(ctx, now=NOON_IST, sleep=lambda s: None)
    assert res["status"] == "ok" and len(res["deleted"]) == len(ctx.settings.creator_ids)
    assert live_dates(ctx) == ["2026-12-01"]
    assert not ctx.drive.get(unrelated["id"])["trashed"]
    assert ctx.engine.one("SELECT deletion_status FROM carousels WHERE id='2026-11-30-yash-01'")["deletion_status"] == "deleted"
    again = cleanup_batch.run(ctx, now=NOON_IST, sleep=lambda s: None)
    assert again["status"] == "nothing_to_delete"


def test_refuses_before_11_ist(tmp_path):
    ctx = open_context(fake=True, stores=("engine",))
    seed(ctx, "2026-11-30", tmp_path)
    res = cleanup_batch.run(ctx, now=EARLY_IST, sleep=lambda s: None)
    assert res["status"] == "aborted" and live_dates(ctx) == ["2026-11-30"]


def test_refuses_today_even_when_asked(tmp_path):
    ctx = open_context(fake=True, stores=("engine",))
    seed(ctx, "2026-12-01", tmp_path)
    res = cleanup_batch.run(ctx, target_date="2026-12-01", now=NOON_IST, scheduled=False, sleep=lambda s: None)
    assert res["status"] == "aborted" and live_dates(ctx) == ["2026-12-01"]


def test_aborts_without_db_batch(tmp_path):
    ctx = open_context(fake=True, stores=("engine",))
    seed(ctx, "2026-11-30", tmp_path, record=False)
    res = cleanup_batch.run(ctx, now=NOON_IST, sleep=lambda s: None)
    assert res["status"] == "aborted" and "no batch record" in res["reason"]
    assert live_dates(ctx) == ["2026-11-30"]


def test_aborts_on_unexpected_child(tmp_path):
    ctx = open_context(fake=True, stores=("engine",))
    seed(ctx, "2026-11-30", tmp_path)
    dfid = ctx.drive.find(parent=ctx.layout.creator_ids["yash"], props={APP: "date"})[0]["id"]
    ctx.drive.create_folder("my personal notes", dfid, {})
    res = cleanup_batch.run(ctx, now=NOON_IST, sleep=lambda s: None)
    assert res["status"] == "aborted" and live_dates(ctx) == ["2026-11-30"]


def test_retries_then_reports_failure(tmp_path):
    ctx = open_context(fake=True, stores=("engine",))
    seed(ctx, "2026-11-30", tmp_path)
    bad = ctx.drive.find(parent=ctx.layout.creator_ids["shalini"], props={APP: "date"})[0]["id"]
    ctx.drive.fail_ids.add(bad)
    res = cleanup_batch.run(ctx, now=NOON_IST, sleep=lambda s: None)
    assert res["status"] == "partial" and len(res["failed"]) == 1
    assert sum(1 for c in ctx.drive.calls if c == ("trash", bad)) == 4          # retried with backoff
    assert any("failures" in m["subject"] for m in ctx.sent_mail)               # user notified


def test_upload_adopts_instead_of_duplicating(tmp_path):
    ctx = open_context(fake=True, stores=("engine",))
    seed(ctx, "2026-12-01", tmp_path, n=1)
    dfid = ctx.drive.find(parent=ctx.layout.creator_ids["tanmay"], props={APP: "date"})[0]["id"]
    car = {"id": "2026-12-01-tanmay-01", "batch_id": "BATCH-2026-12-01", "batch_date": "2026-12-01", "creator": "tanmay",
           "sequence_number": 1, "topic_slug": "T"}
    up = upload_carousel(ctx.drive, ctx.layout, car, [tmp_path / "2026-12-01-tanmay-01.png"], dfid)
    assert up["adopted"] is True
    assert len(ctx.drive.find(parent=dfid, folders_only=True)) == 1


def test_sandbox_rehearsal():
    assert sandbox_test.run(fake=True)["ok"] is True


def test_sweep_cleans_every_past_day_but_not_today(tmp_path):
    ctx = open_context(fake=True, stores=("engine",))
    for d in ("2026-11-27", "2026-11-29", "2026-11-30", "2026-12-01"):
        seed(ctx, d, tmp_path)
    res = cleanup_batch.sweep(ctx, now=NOON_IST, sleep=lambda s: None)
    assert res["status"] == "ok" and set(res["dates"]) == {"2026-11-27", "2026-11-29", "2026-11-30"}
    assert live_dates(ctx) == ["2026-12-01"]
    assert cleanup_batch.sweep(ctx, now=NOON_IST, sleep=lambda s: None)["status"] == "nothing_to_delete"


def test_sweep_waits_until_11_ist_and_keeps_safety_checks(tmp_path):
    ctx = open_context(fake=True, stores=("engine",))
    seed(ctx, "2026-11-29", tmp_path, record=False)        # no batch record -> must not be deleted
    seed(ctx, "2026-11-30", tmp_path)
    early = cleanup_batch.sweep(ctx, now=EARLY_IST, sleep=lambda s: None)
    assert early["status"] == "skipped" and live_dates(ctx) == ["2026-11-29", "2026-11-30"]
    res = cleanup_batch.sweep(ctx, now=NOON_IST, sleep=lambda s: None)
    assert res["status"] == "partial" and res["dates"]["2026-11-29"] == "aborted"
    assert live_dates(ctx) == ["2026-11-29"]
