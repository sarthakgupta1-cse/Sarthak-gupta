"""Google Sheets v4 over REST (works with the drive.file scope for spreadsheets the app created)."""
from __future__ import annotations

from urllib.parse import quote

from ..util.http import request
from .google_auth import GoogleAuth

API = "https://sheets.googleapis.com/v4/spreadsheets"


class GoogleSheets:
    def __init__(self, auth: GoogleAuth):
        self.auth = auth

    def _h(self):
        return self.auth.headers()

    def meta(self, sid: str) -> dict:
        return request("GET", f"{API}/{sid}", params={"fields": "sheets.properties"}, headers=self._h()).json()

    def ensure_tabs(self, sid: str, titles: list[str]) -> dict[str, int]:
        existing = {s["properties"]["title"]: s["properties"]["sheetId"] for s in self.meta(sid).get("sheets", [])}
        reqs = [{"addSheet": {"properties": {"title": t, "gridProperties": {"frozenRowCount": 1}}}}
                for t in titles if t not in existing]
        if reqs:
            request("POST", f"{API}/{sid}:batchUpdate", headers=self._h(), json={"requests": reqs})
            existing = {s["properties"]["title"]: s["properties"]["sheetId"] for s in self.meta(sid).get("sheets", [])}
        # Remove the default "Sheet1" once our tabs exist.
        if "Sheet1" in existing and "Sheet1" not in titles and len(existing) > 1:
            request("POST", f"{API}/{sid}:batchUpdate", headers=self._h(),
                    json={"requests": [{"deleteSheet": {"sheetId": existing.pop("Sheet1")}}]})
        return existing

    def get(self, sid: str, rng: str) -> list[list]:
        return request("GET", f"{API}/{sid}/values/{quote(rng)}", headers=self._h()).json().get("values", [])

    def replace(self, sid: str, tab: str, rows: list[list]) -> None:
        request("POST", f"{API}/{sid}/values/{quote(tab)}:clear", headers=self._h(), json={})
        if rows:
            request("PUT", f"{API}/{sid}/values/{quote(tab + '!A1')}", params={"valueInputOption": "USER_ENTERED"},
                    headers=self._h(), json={"values": rows})

    def format_header(self, sid: str, sheet_ids: dict[str, int], color: dict) -> None:
        reqs = []
        for sheet_id in sheet_ids.values():
            reqs.append({"repeatCell": {"range": {"sheetId": sheet_id, "startRowIndex": 0, "endRowIndex": 1},
                                        "cell": {"userEnteredFormat": {"textFormat": {"bold": True, "foregroundColor": {"red": 1, "green": 1, "blue": 1}},
                                                                       "backgroundColor": color}},
                                        "fields": "userEnteredFormat(textFormat,backgroundColor)"}})
            reqs.append({"updateSheetProperties": {"properties": {"sheetId": sheet_id, "gridProperties": {"frozenRowCount": 1}},
                                                   "fields": "gridProperties.frozenRowCount"}})
        request("POST", f"{API}/{sid}:batchUpdate", headers=self._h(), json={"requests": reqs})


class FakeSheets:
    def __init__(self):
        self.data: dict[str, list[list]] = {}

    def ensure_tabs(self, sid, titles):
        for t in titles:
            self.data.setdefault(t, [])
        return {t: i for i, t in enumerate(self.data)}

    def get(self, sid, rng):
        return self.data.get(rng.split("!")[0], [])

    def replace(self, sid, tab, rows):
        self.data[tab] = [list(r) for r in rows]

    def format_header(self, sid, sheet_ids, color):
        pass
