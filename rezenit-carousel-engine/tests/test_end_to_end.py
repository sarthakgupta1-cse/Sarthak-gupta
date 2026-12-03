"""Full batch with fake LLM + fake Google (real rendering via Chromium)."""
import os

import pytest
from PIL import Image

from conftest import FakeLLM
from rezenit.automation import generate_batch
from rezenit.automation.context import open_context
from rezenit.integrations.drive_layout import APP

pytestmark = pytest.mark.skipif(os.environ.get("REZENIT_SKIP_RENDER") == "1", reason="rendering disabled")


def test_full_batch_is_complete_valid_and_idempotent(isolated_env):
    ctx = open_context(fake=True)
    out = generate_batch.run(ctx, "2026-12-01", llm=FakeLLM())
    assert out["status"] == "completed", out
    assert out["uploaded"] == 15
    drive = ctx.drive
    for creator, fid in ctx.layout.creator_ids.items():
        date_folders = drive.find(parent=fid, props={APP: "date"})
        assert [d["name"] for d in date_folders] == ["2026-12-01"]
        cars = sorted(drive.find(parent=date_folders[0]["id"], folders_only=True), key=lambda f: f["name"])
        assert len(cars) == 5
        assert [c["name"][:13] for c in cars] == [f"2026-12-01_{i:02d}" for i in range(1, 6)]
        for c in cars:
            names = {f["name"] for f in drive.find(parent=c["id"])}
            slides = sorted(n for n in names if n.startswith("slide-"))
            assert 5 <= len(slides) <= 7
            assert {"caption.txt", "hashtags.txt", "research.json", "carousel_metadata.json"} <= names
    # Local PNGs are exact size.
    for png in (isolated_env.output_dir / "2026-12-01").rglob("slide-*.png"):
        with Image.open(png) as im:
            assert im.size == (1080, 1350) and im.format == "PNG"
    assert ctx.sent_mail and ctx.sent_mail[-1]["subject"] == "Rezenit Daily Carousel Report – 2026-12-01"
    # Staging is empty after a clean run.
    assert drive.find(parent=ctx.layout.staging_id) == []
    # Re-run: nothing duplicated, nothing re-sent.
    n_files = len(drive.files)
    again = generate_batch.run(ctx, "2026-12-01", llm=FakeLLM(seed=9))
    assert again["status"] == "skipped"
    assert len(drive.files) == n_files
    # Forced re-run resumes without duplicating uploads.
    forced = generate_batch.run(ctx, "2026-12-01", force=True, skip_email=True, llm=FakeLLM(seed=9))
    assert forced["status"] == "completed"
    assert len(drive.files) == n_files


def test_replace_trashes_old_batch_and_delivers_a_new_one(isolated_env):
    ctx = open_context(fake=True)
    first = generate_batch.run(ctx, "2026-12-01", llm=FakeLLM())
    assert first["uploaded"] == 15
    drive = ctx.drive
    old_ids = {r["folder_id"] for r in ctx.engine.q("SELECT folder_id FROM carousels")}
    unrelated = drive.create_folder("my own notes", ctx.layout.root_id, {})
    out = generate_batch.run(ctx, "2026-12-01", llm=FakeLLM(seed=5), replace=True)
    assert out["status"] == "completed" and out["uploaded"] == 15
    assert len(out["replaced"]["trashed"]) == 15
    assert all(drive.get(i)["trashed"] for i in old_ids)
    assert not drive.get(unrelated["id"])["trashed"]
    for fid in ctx.layout.creator_ids.values():
        day = drive.find(parent=fid, props={APP: "date"})
        live = [f for f in drive.find(parent=day[0]["id"], folders_only=True)]
        assert len(live) == 5
    new_ids = {r["folder_id"] for r in ctx.engine.q("SELECT folder_id FROM carousels")}
    assert not (new_ids & old_ids)
    assert len(ctx.sent_mail) == 2      # a fresh report for the new batch
