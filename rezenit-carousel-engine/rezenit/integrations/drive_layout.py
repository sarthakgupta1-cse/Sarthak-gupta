"""The engine's Drive folder tree, addressed by folder IDs + appProperties.

REZENIT DAILY CAROUSELS/             role=root
  _ENGINE_STATE/                     role=state       (SQLite state files)
  _STAGING/                          role=staging     (uploads land here first)
  TANMAY/ YASH/ SHALINI/             role=creator
    YYYY-MM-DD/                      role=date
      YYYY-MM-DD_01_TOPIC_SLUG/      role=carousel   (slides + caption + metadata)
"""
from __future__ import annotations

from dataclasses import dataclass

from .google_drive import DriveClient

APP = "rezenit_role"


@dataclass
class Layout:
    root_id: str
    state_id: str
    staging_id: str
    creator_ids: dict[str, str]


class DriveLayoutError(RuntimeError):
    pass


def _single(items: list[dict], what: str) -> dict | None:
    if len(items) > 1:
        raise DriveLayoutError(f"Found {len(items)} Drive folders for {what}; refusing to guess. "
                               f"Remove the duplicates (they all carry the engine's metadata).")
    return items[0] if items else None


def ensure_child(drive: DriveClient, parent: str, name: str, props: dict) -> dict:
    found = _single(drive.find(parent=parent, props=props, folders_only=True), f"{name} in {parent}")
    return found or drive.create_folder(name, parent, props)


def ensure_layout(drive: DriveClient, settings, sandbox: bool = False) -> Layout:
    dcfg = settings.section("drive")
    role = "sandbox_root" if sandbox else "root"
    name = dcfg["sandbox_root_folder_name"] if sandbox else dcfg["root_folder_name"]
    root = _single(drive.find(props={APP: role}, folders_only=True), "the Rezenit root")
    if root is None:
        root = drive.create_folder(name, None, {APP: role})
    rid = root["id"]
    state = ensure_child(drive, rid, dcfg["state_folder_name"], {APP: "state"})
    staging = ensure_child(drive, rid, dcfg["staging_folder_name"], {APP: "staging"})
    creators = {}
    for cid in settings.creator_ids:
        f = ensure_child(drive, rid, dcfg["creator_folder_names"][cid], {APP: "creator", "rezenit_creator": cid})
        creators[cid] = f["id"]
    return Layout(rid, state["id"], staging["id"], creators)


def ensure_date_folder(drive: DriveClient, layout: Layout, creator: str, batch_date: str, batch_id: str) -> str:
    props = {APP: "date", "rezenit_creator": creator, "rezenit_batch_date": batch_date, "rezenit_batch_id": batch_id}
    return ensure_child(drive, layout.creator_ids[creator], batch_date, props)["id"]
