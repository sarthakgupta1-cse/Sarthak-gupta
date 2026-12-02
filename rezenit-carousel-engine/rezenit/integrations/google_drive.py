"""Google Drive v3 over REST, plus an in-memory fake with the same interface for tests.

Every folder/file the engine creates carries appProperties so that the cleanup job
can identify its own batches by ID and metadata — never by name alone:
  rezenit_role   root | creator | date | carousel | staging | state | sandbox_root
  rezenit_creator, rezenit_batch_id, rezenit_batch_date, rezenit_carousel_id
"""
from __future__ import annotations

import json
import mimetypes
import uuid
from pathlib import Path
from typing import Protocol

from ..util.http import request
from .google_auth import GoogleAuth

FOLDER_MIME = "application/vnd.google-apps.folder"
API = "https://www.googleapis.com/drive/v3"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
FIELDS = "id,name,mimeType,parents,appProperties,trashed,createdTime,size,webViewLink"


class DriveClient(Protocol):
    def create_folder(self, name: str, parent: str | None, props: dict) -> dict: ...
    def find(self, *, parent: str | None = None, props: dict | None = None, name: str | None = None,
             folders_only: bool = False, include_trashed: bool = False) -> list[dict]: ...
    def get(self, file_id: str) -> dict: ...
    def upload(self, path: Path, parent: str, props: dict | None = None, name: str | None = None,
               mime: str | None = None) -> dict: ...
    def update_file_content(self, file_id: str, path: Path, mime: str | None = None) -> dict: ...
    def download(self, file_id: str, dest: Path) -> Path: ...
    def move(self, file_id: str, new_parent: str, old_parent: str) -> dict: ...
    def set_props(self, file_id: str, props: dict) -> dict: ...
    def trash(self, file_id: str) -> dict: ...
    def delete(self, file_id: str) -> None: ...
    def rename(self, file_id: str, name: str) -> dict: ...


def _q_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\\'")


def folder_url(folder_id: str) -> str:
    return f"https://drive.google.com/drive/folders/{folder_id}"


class GoogleDrive:
    def __init__(self, auth: GoogleAuth):
        self.auth = auth

    def _h(self) -> dict:
        return self.auth.headers()

    def create_folder(self, name, parent, props):
        body = {"name": name, "mimeType": FOLDER_MIME, "appProperties": props}
        if parent:
            body["parents"] = [parent]
        r = request("POST", f"{API}/files", params={"fields": FIELDS}, headers=self._h(), json=body)
        return r.json()

    def find(self, *, parent=None, props=None, name=None, folders_only=False, include_trashed=False):
        clauses = []
        if parent:
            clauses.append(f"'{_q_escape(parent)}' in parents")
        for k, v in (props or {}).items():
            clauses.append(f"appProperties has {{ key='{_q_escape(k)}' and value='{_q_escape(str(v))}' }}")
        if name:
            clauses.append(f"name = '{_q_escape(name)}'")
        if folders_only:
            clauses.append(f"mimeType = '{FOLDER_MIME}'")
        if not include_trashed:
            clauses.append("trashed = false")
        out, token = [], None
        while True:
            params = {"q": " and ".join(clauses), "fields": f"nextPageToken,files({FIELDS})", "pageSize": 200,
                      "spaces": "drive"}
            if token:
                params["pageToken"] = token
            data = request("GET", f"{API}/files", params=params, headers=self._h()).json()
            out.extend(data.get("files", []))
            token = data.get("nextPageToken")
            if not token:
                return out

    def get(self, file_id):
        return request("GET", f"{API}/files/{file_id}", params={"fields": FIELDS}, headers=self._h()).json()

    def upload(self, path, parent, props=None, name=None, mime=None):
        path = Path(path)
        mime = mime or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        meta = {"name": name or path.name, "parents": [parent], "appProperties": props or {}}
        boundary = f"rezenit-{uuid.uuid4().hex}"
        body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
                f"--{boundary}\r\nContent-Type: {mime}\r\n\r\n").encode() + path.read_bytes() + f"\r\n--{boundary}--".encode()
        r = request("POST", UPLOAD, params={"uploadType": "multipart", "fields": FIELDS},
                    headers={**self._h(), "Content-Type": f"multipart/related; boundary={boundary}"}, data=body,
                    timeout=180)
        return r.json()

    def update_file_content(self, file_id, path, mime=None):
        path = Path(path)
        mime = mime or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        r = request("PATCH", f"{UPLOAD}/{file_id}", params={"uploadType": "media", "fields": FIELDS},
                    headers={**self._h(), "Content-Type": mime}, data=path.read_bytes(), timeout=180)
        return r.json()

    def download(self, file_id, dest):
        r = request("GET", f"{API}/files/{file_id}", params={"alt": "media"}, headers=self._h(), timeout=180)
        Path(dest).write_bytes(r.content)
        return Path(dest)

    def move(self, file_id, new_parent, old_parent):
        r = request("PATCH", f"{API}/files/{file_id}", params={"addParents": new_parent, "removeParents": old_parent,
                                                                "fields": FIELDS}, headers=self._h(), json={})
        return r.json()

    def set_props(self, file_id, props):
        return request("PATCH", f"{API}/files/{file_id}", params={"fields": FIELDS}, headers=self._h(),
                       json={"appProperties": props}).json()

    def rename(self, file_id, name):
        return request("PATCH", f"{API}/files/{file_id}", params={"fields": FIELDS}, headers=self._h(),
                       json={"name": name}).json()

    def trash(self, file_id):
        return request("PATCH", f"{API}/files/{file_id}", params={"fields": FIELDS}, headers=self._h(),
                       json={"trashed": True}).json()

    def delete(self, file_id):
        request("DELETE", f"{API}/files/{file_id}", headers=self._h())


class FakeDrive:
    """In-memory Drive used by tests and dry runs. Mirrors the semantics the engine relies on."""

    def __init__(self):
        self.files: dict[str, dict] = {}
        self.blobs: dict[str, bytes] = {}
        self.calls: list[tuple] = []
        self.fail_ids: set[str] = set()       # ids whose trash/delete should fail (for retry tests)

    def _new(self, name, parent, props, mime):
        fid = uuid.uuid4().hex[:20]
        self.files[fid] = {"id": fid, "name": name, "mimeType": mime, "parents": [parent] if parent else [],
                           "appProperties": dict(props or {}), "trashed": False, "createdTime": "2026-01-01T00:00:00Z",
                           "webViewLink": f"https://drive.example/{fid}"}
        return dict(self.files[fid])

    def create_folder(self, name, parent, props):
        self.calls.append(("create_folder", name, parent))
        return self._new(name, parent, props, FOLDER_MIME)

    def find(self, *, parent=None, props=None, name=None, folders_only=False, include_trashed=False):
        out = []
        for f in self.files.values():
            if parent and parent not in f["parents"]:
                continue
            if any(f["appProperties"].get(k) != str(v) for k, v in (props or {}).items()):
                continue
            if name and f["name"] != name:
                continue
            if folders_only and f["mimeType"] != FOLDER_MIME:
                continue
            if f["trashed"] and not include_trashed:
                continue
            out.append(dict(f))
        return out

    def get(self, file_id):
        if file_id not in self.files:
            raise KeyError(file_id)
        return dict(self.files[file_id])

    def upload(self, path, parent, props=None, name=None, mime=None):
        path = Path(path)
        f = self._new(name or path.name, parent, props, mime or mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self.blobs[f["id"]] = path.read_bytes()
        self.files[f["id"]]["size"] = str(len(self.blobs[f["id"]]))
        return dict(self.files[f["id"]])

    def update_file_content(self, file_id, path, mime=None):
        self.blobs[file_id] = Path(path).read_bytes()
        self.files[file_id]["size"] = str(len(self.blobs[file_id]))
        return dict(self.files[file_id])

    def download(self, file_id, dest):
        Path(dest).write_bytes(self.blobs[file_id])
        return Path(dest)

    def move(self, file_id, new_parent, old_parent):
        f = self.files[file_id]
        f["parents"] = [p for p in f["parents"] if p != old_parent] + [new_parent]
        return dict(f)

    def set_props(self, file_id, props):
        self.files[file_id]["appProperties"].update(props)
        return dict(self.files[file_id])

    def rename(self, file_id, name):
        self.files[file_id]["name"] = name
        return dict(self.files[file_id])

    def _children(self, fid):
        return [f for f in self.files.values() if fid in f["parents"]]

    def trash(self, file_id):
        self.calls.append(("trash", file_id))
        if file_id in self.fail_ids:
            raise RuntimeError("simulated Drive failure")
        stack = [file_id]
        while stack:
            cur = stack.pop()
            self.files[cur]["trashed"] = True
            stack.extend(c["id"] for c in self._children(cur))
        return dict(self.files[file_id])

    def delete(self, file_id):
        self.calls.append(("delete", file_id))
        if file_id in self.fail_ids:
            raise RuntimeError("simulated Drive failure")
        for c in self._children(file_id):
            self.delete(c["id"])
        self.files.pop(file_id, None)
