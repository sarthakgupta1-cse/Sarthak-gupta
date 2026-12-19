"""One-off sheet migration (owner request, 2026-12-13).

1. Copies the columns the owner removed (schema.REMOVED_COLUMNS) into the hidden _LeadDetails tab,
   so nothing is lost and the email can still show scores and revenue for older dates.
2. Deletes those columns from every visible tab and adds the "Outreach Message" column.
3. Writes an outreach message for every existing lead that has none.

Safe to run more than once: rows already backed up or already holding a message are skipped.
"""
from __future__ import annotations

import json
import logging
import re
import time
from datetime import date, timedelta

from ..research.outreach import biggest_subreddit, competitor_seen, first_name, outreach_message, split_names
from . import schema

logger = logging.getLogger(__name__)

BACKUP_TABS = {schema.DAILY: "Record ID", schema.FUNDED: "Record ID",
               schema.MASTER: "Company Key", schema.REJECTED: "Record ID"}


def _detail_key(tab: str, key: str) -> str:
    # Daily/Funded use the plain Record ID (what the email looks up); others are prefixed.
    return key if tab in (schema.DAILY, schema.FUNDED) else f"{tab}:{key}"


def backup_removed_columns(sheets) -> int:
    have = {r.get("Record ID") for r in sheets.read_records(schema.LEAD_DETAILS)}
    rows = []
    for tab, key_col in BACKUP_TABS.items():
        for r in sheets.read_records(tab):
            keep = {k: v for k, v in r.items() if k in schema.REMOVED_COLUMNS and v not in ("", None)}
            key = _detail_key(tab, r.get(key_col, ""))
            if keep and r.get(key_col) and key not in have:
                rows.append({"Record ID": key, "Tab": tab, "Details (JSON)": json.dumps(keep)})
                have.add(key)
    sheets.append_rows(schema.LEAD_DETAILS, rows)
    return len(rows)


def message_for_row(row: dict, arctic, settings, today: date, cache: dict, deadline: float | None) -> str:
    cfg = settings.get("reddit_signals", {}) or {}
    subs = [re.sub(r"\s*\(.*?\)", "", s).strip() for s in str(row.get("Relevant Subreddits", "")).split(";")]
    subs = [s for s in subs if s.lower().startswith("r/")][: int(cfg.get("outreach_subreddits", 3))]
    comps = split_names(row.get("Top Competitors", ""))[: int(cfg.get("outreach_competitors", 3))]
    sub, members = biggest_subreddit(arctic, subs, cache) if subs else ("", None)
    comp = ""
    if sub and comps and (deadline is None or time.monotonic() < deadline):
        after = today - timedelta(days=int(cfg.get("presence_lookback_days", 365)))
        comp, _ = competitor_seen(arctic, comps, sub, after)
    names = ", ".join(filter(None, [row.get("Founder Names", ""), row.get("Founders", ""),
                                    row.get("Decision-Maker Names", "")]))
    presence = str(row.get("Reddit Presence", ""))
    absent = presence.startswith("No Reddit mentions in the last") and "could not search" not in presence
    return outreach_message(row.get("Company Name", ""), first_name(names),
                            {"subreddit": sub, "members": members, "competitor": comp}, absent_from_reddit=absent)


def migrate(sheets, arctic, settings, today: date, max_minutes: float = 110, redo: bool = False) -> dict:
    """redo=True rewrites every outreach message (funded leads first, then the newest daily leads)."""
    # Read lead rows before the columns go (names live partly in "Founders").
    before = {tab: sheets.read_records(tab) for tab in (schema.FUNDED, schema.DAILY)}
    # The details tab must exist before the backup; ensure_schema would create it but also delete
    # the columns, so first only add missing tabs.
    _add_missing_tabs(sheets)
    backed_up = backup_removed_columns(sheets)
    sheets.ensure_schema()  # deletes the removed columns, adds Outreach Message, hides _LeadDetails
    names = {}  # founder names survive in the hidden details ("Founders" column of the funded tab)
    for d in sheets.read_records(schema.LEAD_DETAILS):
        try:
            names[d.get("Record ID")] = json.loads(d.get("Details (JSON)") or "{}").get("Founders", "")
        except ValueError:
            pass
    deadline = time.monotonic() + 60 * max_minutes
    if arctic is not None:
        arctic.set_deadline(None)  # member counts are cached and quick; only competitor checks are capped
    cache: dict = {}
    written = 0
    for tab, rows in before.items():
        current = {r.get("Record ID"): r for r in sheets.read_records(tab)}
        msgs = {}
        for r in sorted(rows, key=lambda r: r.get("Discovery Date", ""), reverse=True):
            rid = r.get("Record ID")
            if not rid or rid not in current or (current[rid].get("Outreach Message") and not redo):
                continue
            row = {**r, "Founders": r.get("Founders") or names.get(rid, "")}
            try:
                msgs[rid] = message_for_row(row, arctic, settings, today, cache, deadline)
            except Exception as exc:  # noqa: BLE001
                logger.warning("message failed for %s: %s", r.get("Company Name"), exc)
        written += sheets.write_column(tab, "Record ID", "Outreach Message", msgs)
        logger.info("outreach messages written for %s: %d", tab, len(msgs))
    return {"backed_up": backed_up, "messages": written}


def _add_missing_tabs(sheets) -> None:
    """Creates any missing tab (here: _LeadDetails) without touching existing ones."""
    if hasattr(sheets, "add_missing_tabs"):
        sheets.add_missing_tabs()
    else:  # MemorySheets
        sheets.tabs.setdefault(schema.LEAD_DETAILS, [list(schema.COLUMNS[schema.LEAD_DETAILS])])


LINK_TABS = {schema.DAILY: "Record ID", schema.FUNDED: "Record ID", schema.MASTER: "Company Key"}


def backfill_socials(sheets, http, free, *, max_minutes: float = 60) -> dict:
    """Owner request (2026-12-19): each lead's links, one per cell, with the company's own profiles.

    Reads each company's homepage once (shared across tabs). Links that also appear on the homepage
    are re-chosen: only the company's own profile per platform is kept (company_profiles), so
    testimonial authors, investors and single videos linked from the page are removed. Every other
    link in the row (people's LinkedIn and X found earlier) stays. Discord invites must pass
    Discord's check. Rows are rewritten in one batch per tab, then unused link columns are deleted.
    Safe to run again."""
    from ..research import social_links
    from ..research.discord import describe
    sheets.ensure_schema()  # also moves links out of the old LinkedIn URLs / X / Discord columns
    deadline = time.monotonic() + max_minutes * 60
    page: dict[str, list[str]] = {}
    own: dict[str, list[str]] = {}
    report = {}
    for tab, key_col in LINK_TABS.items():
        updates: dict[str, dict[str, str]] = {}
        records = sheets.read_records(tab)
        for r in records:
            key, domain = r.get(key_col, ""), (r.get("Official Domain") or "").strip()
            if not key or not domain:
                continue
            if domain not in page:
                if time.monotonic() > deadline:
                    break
                res = http.get_text(r.get("Website") or f"https://{domain}")
                links = social_links.find_social_links(res.html) if res.ok else []
                invites = [u for u in links if "discord" in u.lower()]
                ok = describe(free, invites).split(" (")[0] if invites else ""
                page[domain] = links
                own[domain] = social_links.company_profiles(
                    [u for u in links if "discord" not in u.lower() or u == ok], r.get("Company Name", ""), domain)
            current = social_links.from_row(r)
            on_page = {u.lower() for u in page[domain]}
            kept = [u for u in current if u.lower() not in on_page or u in own[domain]]
            want = social_links.to_columns(social_links.merge(kept, own[domain]))
            cols = {c for c in r if social_links.is_social_column(c)} | set(want)
            change = {c: want.get(c, "") for c in cols if (r.get(c) or "") != want.get(c, "")}
            if change:
                updates[key] = change
        if updates:
            sheets.ensure_link_columns(tab, [c for u in updates.values() for c in u])
            sheets.write_cells(tab, key_col, updates)
        dropped = sheets.drop_empty_link_columns(tab)
        report[tab] = {"rows_changed": len(updates), "columns_removed": len(dropped)}
        logger.info("links refreshed on %s: %s", tab, report[tab])
    with_links = sum(1 for v in own.values() if v)
    return {"companies_checked": len(page), "with_company_profiles": with_links, "tabs": report}
