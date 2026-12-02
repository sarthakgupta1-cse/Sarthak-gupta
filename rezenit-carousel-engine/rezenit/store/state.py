"""Persist the SQLite state files between stateless GitHub Actions runs.

Backends
  drive : files live in REZENIT DAILY CAROUSELS/_ENGINE_STATE (private, the default once Google is configured)
  local : files stay in ./data (development, tests)

A soft lease (appProperties on the state file) stops two runs that touch the same
file from overwriting each other. GitHub Actions concurrency groups are the first
line of defence; the lease is the second.
"""
from __future__ import annotations

import os
import time
import uuid
from datetime import datetime, timedelta, timezone

from ..integrations.drive_layout import Layout
from ..integrations.google_drive import DriveClient
from ..util.log import get_logger
from .db import Store

log = get_logger("state")
LEASE_MINUTES = 90


class StateLockedError(RuntimeError):
    pass


class StateManager:
    def __init__(self, settings, drive: DriveClient | None = None, layout: Layout | None = None):
        self.settings = settings
        self.drive = drive
        self.layout = layout
        self.backend = "drive" if (drive is not None and layout is not None) else "local"
        self.owner = os.environ.get("GITHUB_RUN_ID") or f"local-{uuid.uuid4().hex[:8]}"
        self._file_ids: dict[str, str] = {}
        self._stores: dict[str, Store] = {}

    def _path(self, name: str):
        return self.settings.data_dir / f"{name}.sqlite"

    def _remote(self, name: str) -> dict | None:
        files = self.drive.find(parent=self.layout.state_id, props={"rezenit_role": "state_file", "rezenit_state": name})
        if len(files) > 1:  # keep the newest-created, never guess silently
            files.sort(key=lambda f: f.get("createdTime", ""))
            log.warning("multiple state files for %s; using the newest", name)
        return files[-1] if files else None

    def open(self, name: str, lock: bool = True) -> Store:
        """Download (if remote) and open a state DB. With lock=True a lease is taken."""
        path = self._path(name)
        if self.backend == "drive":
            remote = self._remote(name)
            if remote:
                if lock:
                    self._acquire(remote)
                self.drive.download(remote["id"], path)
                self._file_ids[name] = remote["id"]
                log.info("state %s pulled from Drive", name)
            else:
                log.info("state %s does not exist in Drive yet; starting fresh", name)
                if path.exists():
                    path.unlink()
        store = Store(path)
        self._stores[name] = store
        return store

    def _acquire(self, remote: dict) -> None:
        props = remote.get("appProperties") or {}
        holder, expires = props.get("lock_owner"), props.get("lock_expires")
        now = datetime.now(timezone.utc)
        if holder and holder != self.owner and expires and datetime.fromisoformat(expires) > now:
            raise StateLockedError(f"state file is leased by run {holder} until {expires}")
        self.drive.set_props(remote["id"], {"lock_owner": self.owner,
                                            "lock_expires": (now + timedelta(minutes=LEASE_MINUTES)).isoformat()})

    def save(self, name: str, release: bool = False) -> None:
        """Checkpoint: push the DB file to Drive (no-op locally)."""
        if self.backend != "drive":
            return
        store = self._stores[name]
        store.conn.commit()
        path = self._path(name)
        fid = self._file_ids.get(name)
        for attempt in range(4):
            try:
                if fid:
                    self.drive.update_file_content(fid, path, "application/x-sqlite3")
                else:
                    f = self.drive.upload(path, self.layout.state_id,
                                          {"rezenit_role": "state_file", "rezenit_state": name, "lock_owner": self.owner},
                                          name=f"{name}.sqlite", mime="application/x-sqlite3")
                    fid = self._file_ids[name] = f["id"]
                if release:
                    self.drive.set_props(fid, {"lock_owner": "", "lock_expires": ""})
                return
            except Exception as exc:  # noqa: BLE001
                if attempt == 3:
                    raise
                log.warning("state save failed (%s); retrying", exc)
                time.sleep(2 * (attempt + 1))

    def close(self, name: str, save: bool = True) -> None:
        if save:
            self.save(name, release=True)
        store = self._stores.pop(name, None)
        if store:
            store.close()
