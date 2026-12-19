"""Spreadsheet backends: Google Sheets (gspread) for production, in-memory for tests/dry runs.

All writes use RAW value input so scraped text can never be evaluated as a formula.
"""
from __future__ import annotations

import base64
import json
import logging
import time
from typing import Any, Protocol

from ..config import env
from ..research import social_links
from .schema import COLUMNS, HIDDEN_TABS, LINK_SOURCE_COLUMNS, REMOVED_COLUMNS, TAB_ORDER

logger = logging.getLogger(__name__)
MAX_CELL = 45_000  # Google Sheets hard limit is 50,000 characters per cell


class SheetsError(Exception):
    pass


def _cell(value: Any) -> str | int | float:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, (list, tuple, set)):
        value = "\n".join(str(v) for v in value if v not in (None, ""))
    text = str(value)
    return text if len(text) <= MAX_CELL else text[: MAX_CELL - 20] + " …[truncated]"


class SheetsBackend(Protocol):
    def ensure_schema(self) -> None: ...
    def read_records(self, tab: str) -> list[dict[str, str]]: ...
    def append_rows(self, tab: str, rows: list[dict[str, Any]]) -> int: ...
    def update_where(self, tab: str, key_col: str, key_value: str, updates: dict[str, Any]) -> bool: ...
    @property
    def url(self) -> str: ...


def moved_links(header: list[str], rows: list[list[Any]]) -> list[dict[str, str]]:
    """Per data row, the per-platform link columns built from the row's links (old columns included)."""
    out = []
    for r in rows:
        rec = {h: (r[i] if i < len(r) else "") for i, h in enumerate(header)}
        urls = social_links.merge(social_links.from_row(rec), *(str(rec.get(c) or "") for c in LINK_SOURCE_COLUMNS))
        out.append(social_links.to_columns(urls))
    return out


class MemorySheets:
    """Same contract as GoogleSheets, stored in memory (optionally failing on demand for tests)."""

    def __init__(self):
        self.tabs: dict[str, list[list[Any]]] = {}
        self.fail_on: set[str] = set()

    @property
    def url(self) -> str:
        return "memory://reddketing"

    def _check(self, op: str):
        if op in self.fail_on:
            raise SheetsError(f"simulated failure on {op}")

    def ensure_schema(self) -> None:
        self._check("ensure_schema")
        for tab in TAB_ORDER:
            rows = self.tabs.setdefault(tab, [list(COLUMNS[tab])])
            if tab not in HIDDEN_TABS and any(c in rows[0] for c in LINK_SOURCE_COLUMNS):
                moved = moved_links(rows[0], rows[1:])
                self._add_link_columns(tab, [k for m in moved for k in m])
                for r, m in zip(rows[1:], moved):
                    for k, v in m.items():
                        r[rows[0].index(k)] = v
            if tab not in HIDDEN_TABS:  # same column clean-up as the Google backend
                keep = [i for i, h in enumerate(rows[0]) if h not in REMOVED_COLUMNS]
                rows[:] = [[r[i] if i < len(r) else "" for i in keep] for r in rows]
            for col in COLUMNS[tab]:
                if col not in rows[0]:
                    rows[0].append(col)
                    for r in rows[1:]:
                        r.append("")

    def read_records(self, tab: str) -> list[dict[str, str]]:
        self._check("read")
        rows = self.tabs.get(tab, [])
        if not rows:
            return []
        header = rows[0]
        return [{h: (r[i] if i < len(r) else "") for i, h in enumerate(header)} for r in rows[1:]]

    def _add_link_columns(self, tab: str, needed: list[str]) -> None:
        table = self.tabs[tab]
        for idx, name in social_links.place_columns(table[0], needed):
            table[0].insert(idx, name)
            for r in table[1:]:
                r.insert(idx, "")

    def ensure_link_columns(self, tab: str, needed: list[str]) -> None:
        self._add_link_columns(tab, needed)

    def write_cells(self, tab: str, key_col: str, updates: dict[str, dict[str, Any]]) -> int:
        header = self.tabs[tab][0]
        k, n = header.index(key_col), 0
        for r in self.tabs[tab][1:]:
            if r[k] in updates:
                for col, val in updates[r[k]].items():
                    r[header.index(col)] = _cell(val)
                n += 1
        return n

    def drop_empty_link_columns(self, tab: str) -> list[str]:
        table = self.tabs[tab]
        empty = [i for i, h in enumerate(table[0]) if social_links.is_social_column(h)
                 and not any(i < len(r) and r[i] for r in table[1:])]
        names = [table[0][i] for i in empty]
        for i in reversed(empty):
            for r in table:
                if i < len(r):
                    del r[i]
        return names

    def append_rows(self, tab: str, rows: list[dict[str, Any]]) -> int:
        self._check("append")
        self._add_link_columns(tab, [k for row in rows for k in row if social_links.is_social_column(k)])
        header = self.tabs[tab][0]
        for row in rows:
            self.tabs[tab].append([_cell(row.get(h)) for h in header])
        return len(rows)

    def write_column(self, tab: str, key_col: str, column: str, values: dict[str, Any]) -> int:
        header = self.tabs[tab][0]
        k, c = header.index(key_col), header.index(column)
        n = 0
        for r in self.tabs[tab][1:]:
            if r[k] in values:
                r[c] = _cell(values[r[k]])
                n += 1
        return n

    def update_where(self, tab: str, key_col: str, key_value: str, updates: dict[str, Any]) -> bool:
        self._check("update")
        header = self.tabs[tab][0]
        k = header.index(key_col)
        for r in self.tabs[tab][1:]:
            if str(r[k]) == str(key_value):
                for col, val in updates.items():
                    r[header.index(col)] = _cell(val)
                return True
        return False


class GoogleSheets:
    """gspread-backed implementation authenticated with a service account (spreadsheets scope only)."""
    SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

    def __init__(self, spreadsheet_id: str | None = None, service_account_json: str | None = None):
        import gspread
        from google.oauth2.service_account import Credentials

        self._gspread = gspread
        spreadsheet_id = spreadsheet_id or env("SPREADSHEET_ID")
        raw = service_account_json or env("GOOGLE_SERVICE_ACCOUNT_JSON")
        if not spreadsheet_id or not raw:
            raise SheetsError("SPREADSHEET_ID and GOOGLE_SERVICE_ACCOUNT_JSON must be set")
        try:
            info = json.loads(raw)
        except json.JSONDecodeError:
            try:
                info = json.loads(base64.b64decode(raw).decode("utf-8"))
            except Exception as exc:  # noqa: BLE001
                raise SheetsError("GOOGLE_SERVICE_ACCOUNT_JSON is neither JSON nor base64 JSON") from exc
        creds = Credentials.from_service_account_info(info, scopes=self.SCOPES)
        self.client_email = info.get("client_email", "")
        self.gc = gspread.authorize(creds)
        try:
            self.sh = self._retry(lambda: self.gc.open_by_key(spreadsheet_id))
        except Exception as exc:  # noqa: BLE001
            raise SheetsError(f"Cannot open spreadsheet. Share it with {self.client_email} as Editor. ({exc})") from exc
        self._ws_cache: dict[str, Any] = {}
        self._header_cache: dict[str, list[str]] = {}

    @property
    def url(self) -> str:
        return f"https://docs.google.com/spreadsheets/d/{self.sh.id}/edit"

    def _retry(self, fn, attempts: int = 5):
        for i in range(attempts):
            try:
                return fn()
            except self._gspread.exceptions.APIError as exc:
                status = getattr(getattr(exc, "response", None), "status_code", 0)
                if status in (429, 500, 502, 503) and i < attempts - 1:
                    time.sleep(min(60, 2 ** i * 3))
                    continue
                raise SheetsError(f"Sheets API error {status}: {exc}") from exc
        raise SheetsError("Sheets API retries exhausted")

    def _ws(self, tab: str):
        if tab not in self._ws_cache:
            self._ws_cache[tab] = self._retry(lambda: self.sh.worksheet(tab))
        return self._ws_cache[tab]

    def ensure_schema(self) -> None:
        existing = {ws.title: ws for ws in self._retry(self.sh.worksheets)}
        for tab in TAB_ORDER:
            cols = COLUMNS[tab]
            if tab not in existing:
                ws = self._retry(lambda: self.sh.add_worksheet(title=tab, rows=1000, cols=len(cols)))
                self._retry(lambda: ws.update(range_name="A1", values=[cols], value_input_option="RAW"))
                self._retry(lambda: ws.freeze(rows=1))
            else:
                ws = existing[tab]
                header = self._retry(lambda: ws.row_values(1))
                keep: set[str] = set()
                if tab not in HIDDEN_TABS and any(c in header for c in LINK_SOURCE_COLUMNS):
                    try:
                        header = self._move_links(ws, header)
                    except Exception as exc:  # noqa: BLE001 — never lose links: keep the old columns this run
                        logger.warning("could not move links on %s (old columns kept): %s", tab, exc)
                        self._header_cache.pop(tab, None)
                        header = self._retry(lambda: ws.row_values(1))
                        keep = set(LINK_SOURCE_COLUMNS)
                header = self._remove_dropped_columns(ws, header, keep=keep)
                if header != cols[: len(header)] or len(header) < len(cols):
                    if not header:
                        self._retry(lambda: ws.update(range_name="A1", values=[cols], value_input_option="RAW"))
                    else:
                        # Append any new columns without moving existing data.
                        missing = [c for c in cols if c not in header]
                        if missing:
                            new_header = header + missing
                            if ws.col_count < len(new_header):
                                self._retry(lambda: ws.add_cols(len(new_header) - ws.col_count))
                            self._retry(lambda: ws.update(range_name="A1", values=[new_header], value_input_option="RAW"))
            self._ws_cache[tab] = ws
            if tab in HIDDEN_TABS and not getattr(ws, "isSheetHidden", False):
                try:
                    self._retry(ws.hide)
                except Exception as exc:  # noqa: BLE001 — cosmetic
                    logger.warning("could not hide %s: %s", tab, exc)
        self.apply_layout()
        # Remove the default empty "Sheet1" if it exists and is empty.
        if "Sheet1" in existing and len(existing) >= 1:
            try:
                if not self._retry(lambda: existing["Sheet1"].get_all_values()):
                    self._retry(lambda: self.sh.del_worksheet(existing["Sheet1"]))
            except SheetsError:
                pass

    def add_missing_tabs(self) -> None:
        existing = {ws.title for ws in self._retry(self.sh.worksheets)}
        for tab in TAB_ORDER:
            if tab not in existing:
                cols = COLUMNS[tab]
                ws = self._retry(lambda: self.sh.add_worksheet(title=tab, rows=1000, cols=len(cols)))
                self._retry(lambda: ws.update(range_name="A1", values=[cols], value_input_option="RAW"))
                self._retry(lambda: ws.freeze(rows=1))
                self._ws_cache[tab] = ws

    def _insert_link_columns(self, ws, header: list[str], needed: list[str]) -> list[str]:
        """Adds missing per-platform link columns (empty) and returns the new header."""
        inserts = social_links.place_columns(header, needed)
        if not inserts:
            return header
        reqs = [{"insertDimension": {"range": {"sheetId": ws.id, "dimension": "COLUMNS", "startIndex": i,
                                               "endIndex": i + 1}, "inheritFromBefore": i > 0}} for i, _ in inserts]
        self._retry(lambda: self.sh.batch_update({"requests": reqs}))
        header = list(header)
        for i, name in inserts:
            header.insert(i, name)
        data = [{"range": self._gspread.utils.rowcol_to_a1(1, i + 1), "values": [[name]]} for i, name in
                [(header.index(n), n) for _, n in inserts]]
        self._retry(lambda: ws.batch_update(data, value_input_option="RAW"))
        self._header_cache[ws.title] = header
        logger.info("added link columns to %s: %s", ws.title, [n for _, n in inserts])
        return header

    def ensure_link_columns(self, tab: str, needed: list[str]) -> None:
        self._insert_link_columns(self._ws(tab), self._header(tab), needed)

    def write_cells(self, tab: str, key_col: str, updates: dict[str, dict[str, Any]]) -> int:
        """Many cells in many rows with one read and one write (rows matched by key_col)."""
        ws = self._ws(tab)
        rows = self._retry(ws.get_all_values)
        header = rows[0]
        k = header.index(key_col)
        data, n = [], 0
        for idx, r in enumerate(rows[1:], start=2):
            if k < len(r) and r[k] in updates:
                n += 1
                for col, val in updates[r[k]].items():
                    data.append({"range": self._gspread.utils.rowcol_to_a1(idx, header.index(col) + 1),
                                 "values": [[_cell(val)]]})
        for i in range(0, len(data), 2000):
            chunk = data[i:i + 2000]
            self._retry(lambda: ws.batch_update(chunk, value_input_option="RAW"))
        return n

    def drop_empty_link_columns(self, tab: str) -> list[str]:
        """Deletes link columns that no row uses any more."""
        ws = self._ws(tab)
        rows = self._retry(ws.get_all_values)
        header = rows[0]
        empty = [i for i, h in enumerate(header) if social_links.is_social_column(h)
                 and not any(i < len(r) and r[i] for r in rows[1:])]
        if empty:
            reqs = [{"deleteDimension": {"range": {"sheetId": ws.id, "dimension": "COLUMNS", "startIndex": i,
                                                   "endIndex": i + 1}}} for i in reversed(empty)]
            self._retry(lambda: self.sh.batch_update({"requests": reqs}))
            self._header_cache.pop(tab, None)
        return [header[i] for i in empty]

    def _move_links(self, ws, header: list[str]) -> list[str]:
        """Owner request (2026-12-19): copies every URL from the old multi-link columns (LinkedIn URLs,
        X / Twitter URLs, Discord) into one-link-per-cell platform columns. The old columns are then
        deleted by _remove_dropped_columns; a failure here leaves them in place."""
        rows = self._retry(ws.get_all_values)[1:]
        moved = moved_links(header, rows)
        header = self._insert_link_columns(ws, header, [k for m in moved for k in m])
        cols = [h for h in header if social_links.is_social_column(h)]
        data = []
        for name in cols:
            c = header.index(name) + 1
            values = [[m.get(name, "")] for m in moved]
            if values:
                data.append({"range": f"{self._gspread.utils.rowcol_to_a1(2, c)}:"
                                      f"{self._gspread.utils.rowcol_to_a1(len(values) + 1, c)}", "values": values})
        if data:
            self._retry(lambda: ws.batch_update(data, value_input_option="RAW"))
        logger.info("moved links into %d columns on %s for %d rows", len(cols), ws.title, len(rows))
        return header

    def _remove_dropped_columns(self, ws, header: list[str], keep: set[str] = frozenset()) -> list[str]:
        """Deletes columns the owner removed (schema.REMOVED_COLUMNS) from a visible tab, data included."""
        if ws.title in HIDDEN_TABS:
            return header
        drop = sorted((i for i, h in enumerate(header) if h in REMOVED_COLUMNS and h not in keep), reverse=True)
        if not drop:
            return header
        reqs = [{"deleteDimension": {"range": {"sheetId": ws.id, "dimension": "COLUMNS",
                                               "startIndex": i, "endIndex": i + 1}}} for i in drop]
        self._retry(lambda: self.sh.batch_update({"requests": reqs}))
        logger.info("removed %d columns from %s", len(drop), ws.title)
        self._header_cache.pop(ws.title, None)
        return [h for h in header if h not in REMOVED_COLUMNS or h in keep]

    def apply_layout(self, tabs: list[str] | None = None) -> None:
        """One line per row, styled frozen header, frozen name column, set widths (see layout.py).

        Cosmetic only: a failure is logged and never stops a run."""
        from .layout import all_layout_requests
        try:
            meta = self._retry(lambda: self.sh.fetch_sheet_metadata())
            sheets = {s["properties"]["title"]: (s["properties"]["sheetId"],
                                                 s["properties"]["gridProperties"]["rowCount"])
                      for s in meta.get("sheets", [])
                      if tabs is None or s["properties"]["title"] in tabs}
            reqs = all_layout_requests(sheets)
            if reqs:
                self._retry(lambda: self.sh.batch_update({"requests": reqs}))
        except Exception as exc:  # noqa: BLE001
            logger.warning("sheet layout not applied: %s", exc)

    def _header(self, tab: str) -> list[str]:
        if tab not in self._header_cache:
            self._header_cache[tab] = self._retry(lambda: self._ws(tab).row_values(1))
        return self._header_cache[tab]

    def read_records(self, tab: str) -> list[dict[str, str]]:
        values = self._retry(lambda: self._ws(tab).get_all_values())
        if not values:
            return []
        header = values[0]
        self._header_cache[tab] = header
        return [{h: (r[i] if i < len(r) else "") for i, h in enumerate(header)} for r in values[1:] if any(r)]

    def append_rows(self, tab: str, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        needed = [k for row in rows for k in row if social_links.is_social_column(k)]
        header = self._insert_link_columns(self._ws(tab), self._header(tab), needed) if needed else self._header(tab)
        values = [[_cell(row.get(h)) for h in header] for row in rows]
        self._retry(lambda: self._ws(tab).append_rows(values, value_input_option="RAW",
                                                      insert_data_option="INSERT_ROWS", table_range="A1"))
        self.apply_layout([tab])  # inserted rows get the one-line height too
        return len(rows)

    def write_column(self, tab: str, key_col: str, column: str, values: dict[str, Any]) -> int:
        """Fills one column for many rows in a single write (rows matched by key_col)."""
        ws = self._ws(tab)
        rows = self._retry(ws.get_all_values)
        header = rows[0]
        k, c = header.index(key_col), header.index(column)
        col = [[_cell(values[r[k]]) if k < len(r) and r[k] in values else (r[c] if c < len(r) else "")]
               for r in rows[1:]]
        if not col:
            return 0
        a1 = self._gspread.utils.rowcol_to_a1(2, c + 1)
        self._retry(lambda: ws.update(range_name=a1, values=col, value_input_option="RAW"))
        return sum(1 for r in rows[1:] if k < len(r) and r[k] in values)

    def update_where(self, tab: str, key_col: str, key_value: str, updates: dict[str, Any]) -> bool:
        ws = self._ws(tab)
        values = self._retry(ws.get_all_values)
        header = values[0] if values else self._header(tab)
        k = header.index(key_col)
        for idx, r in enumerate(values[1:], start=2):
            if k < len(r) and str(r[k]) == str(key_value):
                data = []
                for col, val in updates.items():
                    c = header.index(col) + 1
                    data.append({"range": self._gspread.utils.rowcol_to_a1(idx, c), "values": [[_cell(val)]]})
                self._retry(lambda: ws.batch_update(data, value_input_option="RAW"))
                return True
        return False
