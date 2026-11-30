"""Cleanup rehearsal in an isolated Drive root ("REZENIT TEST SANDBOX").

Creates a fake "yesterday" batch and a "today" batch (tiny placeholder files) plus a decoy
folder with a look-alike name, runs the real cleanup against them, and verifies that only
yesterday's carousels were removed. Uses a separate local state DB, so production state is
never touched. Works with real Google Drive (when configured) or the in-memory fake.
"""
from __future__ import annotations

import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..integrations.drive_layout import APP, ensure_date_folder
from ..integrations.uploader import upload_carousel
from ..util.timeutil import IST, iso
from . import cleanup_batch
from .context import open_context


def _seed(ctx, day: str, tmp: Path) -> None:
    eng = ctx.engine
    bid = f"BATCH-{day}"
    eng.insert("carousel_batches", {"id": bid, "batch_date": day, "status": "completed", "total_expected": 2,
                                    "started_at": iso()}, ignore=True)
    for creator in ctx.settings.creator_ids:
        dfid = ensure_date_folder(ctx.drive, ctx.layout, creator, day, bid)
        for seq in (1, 2):
            car = {"id": f"{day}-{creator}-{seq:02d}", "batch_id": bid, "batch_date": day, "creator": creator,
                   "sequence_number": seq, "topic_slug": f"SANDBOX_TEST_{seq}"}
            f = tmp / f"{car['id']}.txt"
            f.write_text("sandbox placeholder")
            up = upload_carousel(ctx.drive, ctx.layout, car, [f], dfid)
            eng.insert("carousels", {"id": car["id"], "batch_id": bid, "batch_date": day, "creator": creator,
                                     "sequence_number": seq, "status": "uploaded", "folder_id": up["folder_id"],
                                     "upload_status": "uploaded", "created_at": iso(), "updated_at": iso()}, ignore=True)


def run(fake: bool = False) -> dict:
    with tempfile.TemporaryDirectory() as td:
        import os
        os.environ["REZENIT_DATA_DIR"] = td
        from ..config import load_settings
        load_settings.cache_clear()
        ctx = open_context(fake=fake, sandbox=True, stores=("engine",))
        ctx.state.backend = "local"   # sandbox state never goes to Drive
        now = datetime.now(timezone.utc).astimezone(IST).replace(hour=11, minute=5).astimezone(timezone.utc)
        today = now.astimezone(IST).date()
        yday = (today - timedelta(days=1)).isoformat()
        tmp = Path(td)
        _seed(ctx, yday, tmp)
        _seed(ctx, today.isoformat(), tmp)
        # Decoy: a folder named like yesterday's date but WITHOUT engine metadata, outside creator folders.
        decoy = ctx.drive.create_folder(yday, ctx.layout.root_id, {"note": "decoy"})
        result = cleanup_batch.run(ctx, now=now)
        # Verify.
        survivors_today = sum(len(ctx.drive.find(parent=fid, props={APP: "date", "rezenit_batch_date": today.isoformat()}))
                              for fid in ctx.layout.creator_ids.values())
        left_yday = sum(len(ctx.drive.find(parent=fid, props={APP: "date", "rezenit_batch_date": yday}))
                        for fid in ctx.layout.creator_ids.values())
        decoy_alive = not ctx.drive.get(decoy["id"]).get("trashed")
        second = cleanup_batch.run(ctx, now=now)   # idempotency
        ok = (result["status"] == "ok" and left_yday == 0 and survivors_today == len(ctx.settings.creator_ids)
              and decoy_alive and second["status"] == "nothing_to_delete")
        out = {"ok": ok, "first_run": result, "second_run": second["status"], "today_folders_kept": survivors_today,
               "yesterday_folders_left": left_yday, "decoy_untouched": decoy_alive, "mode": ctx.mode}
        # Tidy the sandbox: trash today's sandbox folders and the decoy (all inside the sandbox root only).
        for fid in ctx.layout.creator_ids.values():
            for f in ctx.drive.find(parent=fid, props={APP: "date"}):
                ctx.drive.trash(f["id"])
        ctx.drive.trash(decoy["id"])
        ctx.close(save=False)
        load_settings.cache_clear()
        return out
