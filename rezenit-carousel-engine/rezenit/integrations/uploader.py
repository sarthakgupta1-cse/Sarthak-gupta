"""Atomic-ish carousel upload: files go to _STAGING first, are verified, then the folder is
moved into the dated creator folder. A crashed run never leaves a half-filled final folder,
and a re-run adopts a folder that was fully uploaded but not yet recorded."""
from __future__ import annotations

from pathlib import Path

from ..util.log import get_logger
from .drive_layout import APP, Layout
from .google_drive import folder_url

log = get_logger("upload")


class UploadError(RuntimeError):
    pass


def _expected(files: list[Path]) -> dict[str, int]:
    return {f.name: f.stat().st_size for f in files}


def _complete(drive, folder_id: str, expected: dict[str, int]) -> bool:
    listed = {f["name"]: int(f.get("size") or 0) for f in drive.find(parent=folder_id)}
    return all(listed.get(n) == s for n, s in expected.items())


def upload_carousel(drive, layout: Layout, car: dict, files: list[Path], date_folder_id: str) -> dict:
    name = f"{car['batch_date']}_{car['sequence_number']:02d}_{car['topic_slug']}"
    props = {APP: "carousel", "rezenit_creator": car["creator"], "rezenit_batch_id": car["batch_id"],
             "rezenit_batch_date": car["batch_date"], "rezenit_carousel_id": car["id"]}
    expected = _expected(files)

    # 1) Already in place from an earlier (crashed) run?
    for f in drive.find(parent=date_folder_id, props={"rezenit_carousel_id": car["id"]}, folders_only=True):
        if _complete(drive, f["id"], expected):
            log.info("adopting existing complete folder for %s", car["id"])
            return {"folder_id": f["id"], "folder_url": folder_url(f["id"]), "adopted": True}
        log.warning("incomplete final folder for %s found; moving it to trash and re-uploading", car["id"])
        drive.trash(f["id"])

    # 2) Clear stale staging copies of this carousel (only our own, matched by id metadata).
    for f in drive.find(parent=layout.staging_id, props={"rezenit_carousel_id": car["id"]}, folders_only=True):
        drive.trash(f["id"])

    # 3) Stage, upload, verify.
    folder = drive.create_folder(name, layout.staging_id, {**props, "rezenit_status": "staging"})
    file_ids = {}
    for path in files:
        meta = drive.upload(path, folder["id"], {"rezenit_carousel_id": car["id"]})
        file_ids[path.name] = meta["id"]
    if not _complete(drive, folder["id"], expected):
        raise UploadError(f"verification failed for {car['id']}: Drive listing does not match local files")

    # 4) Publish into the final location.
    drive.move(folder["id"], date_folder_id, layout.staging_id)
    drive.set_props(folder["id"], {"rezenit_status": "final"})
    return {"folder_id": folder["id"], "folder_url": folder_url(folder["id"]), "files": file_ids, "adopted": False}
