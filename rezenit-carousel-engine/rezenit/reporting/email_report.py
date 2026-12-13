"""Daily report email + error emails. The subject/summary always reflect the real batch status."""
from __future__ import annotations

import html
from datetime import date, timedelta
from pathlib import Path

from ..integrations import gmail
from ..util.log import get_logger
from . import contact_sheet

log = get_logger("email")
esc = html.escape


def _status_badge(status: str) -> str:
    color = {"completed": "#1E9E5A", "partial": "#D98A00", "failed": "#C62828"}.get(status, "#555")
    return f'<span style="background:{color};color:#fff;padding:3px 10px;border-radius:12px;font-weight:700">{esc(status.upper())}</span>'


def build_contact_sheets(ctx, date_str: str) -> dict[str, Path]:
    s = ctx.settings
    out = {}
    for creator in s.creator_ids:
        rows = []
        for r in ctx.engine.q("SELECT * FROM carousels WHERE batch_date=? AND creator=? ORDER BY sequence_number",
                              (date_str, creator)):
            d = s.output_dir / date_str / creator / f"{date_str}_{r['sequence_number']:02d}_{r['topic_slug']}"
            slides = sorted(d.glob("slide-*.png")) if d.exists() else []
            if slides:
                rows.append({"label": f"#{r['sequence_number']} · {r['design_style']} · {r['topic']}", "slides": slides})
        if rows:
            p = s.designs[creator]["palette"]
            out[creator] = contact_sheet.build(rows, s.output_dir / date_str / f"contact_{creator}.jpg",
                                               f"{s.creators[creator]['display_name']} — {date_str}",
                                               bg=p["bg"], fg=p["text"], accent=p["accent"])
    return out


def research_insights(ctx, date_str: str) -> dict:
    res = ctx.stores.get("research")
    if res is None:
        return {}
    since = (date.fromisoformat(date_str) - timedelta(days=3)).isoformat()
    top = res.q("""SELECT platform, access_method, source_url, title, topic, community, trend_score, confidence,
                          engagement_metrics, hook_type, content_format, main_takeaway, source_metadata
                   FROM trends WHERE last_seen_at >= ? ORDER BY trend_score DESC LIMIT 10""", (since,))
    formats = res.q("""SELECT content_format, COUNT(*) n, ROUND(AVG(trend_score),1) avg FROM trends
                       WHERE last_seen_at >= ? AND content_format IS NOT NULL GROUP BY content_format
                       HAVING n >= 2 ORDER BY avg DESC LIMIT 6""", (since,))
    emerging = res.q("""SELECT topic_family, COUNT(DISTINCT platform) platforms, COUNT(*) n FROM trends
                        WHERE discovered_at >= ? GROUP BY topic_family ORDER BY platforms DESC, n DESC LIMIT 6""", (since,))
    jobs = res.q("""SELECT platform, access_method, status, items_found, error FROM research_jobs
                    WHERE id IN (SELECT MAX(id) FROM research_jobs GROUP BY platform, access_method)""")
    return {"top": top, "formats": formats, "emerging": emerging, "jobs": jobs}


def render_html(ctx, date_str: str, summary: dict, sheets: dict[str, str]) -> tuple[str, str]:
    s, eng = ctx.settings, ctx.engine
    batch = eng.one("SELECT * FROM carousel_batches WHERE batch_date=?", (date_str,)) or {}
    rows = eng.q("SELECT * FROM carousels WHERE batch_date=? ORDER BY creator, sequence_number", (date_str,))
    ok = [r for r in rows if r["status"] in ("uploaded", "validated")]
    slides = sum(r["slide_count"] or 0 for r in ok)
    prev = eng.one("SELECT * FROM carousel_batches WHERE batch_date=?",
                   ((date.fromisoformat(date_str) - timedelta(days=1)).isoformat(),)) or {}
    status = batch.get("status", "failed")
    failed = [r for r in rows if r["status"] == "failed"] + [r for r in rows if r.get("upload_status") == "failed"]
    p = []
    p.append('<div style="font-family:Arial,Helvetica,sans-serif;max-width:860px;color:#1b1b1f">')
    p.append(f'<h1 style="margin:0 0 6px">Rezenit Daily Carousel Report – {esc(date_str)}</h1>')
    p.append(f'<p style="margin:0 0 18px">Batch status: {_status_badge(status)} &nbsp; '
             f'{"" if status == "completed" else "<b>This batch is NOT complete — see Errors below.</b>"}</p>')
    p.append('<h2>Executive summary</h2><table cellpadding="6" style="border-collapse:collapse">')
    for k, v in [("Carousels expected", batch.get("total_expected", 25)), ("Generated & validated", len(ok)),
                 ("Uploaded to Drive", batch.get("total_uploaded", 0)), ("Total slides", slides),
                 ("Failed carousels", len({r['id'] for r in failed})),
                 ("Written by the AI / from reserve library",
                  f"{len(ok) - summary.get('from_reserve', 0)} / {summary.get('from_reserve', 0)}"
                  + (f" ({summary['reserve_repeats']} repeated)" if summary.get("reserve_repeats") else "")),
                 ("AI models used", ", ".join(f"{m} ×{n}" for m, n in (summary.get("llm_models") or {}).items()) or "—"),
                 ("Gemini requests this batch", summary.get("llm_calls", 0)),
                 ("Yesterday's cleanup", prev.get("cleanup_status") or "scheduled for 11:00 IST today"),
                 ("Publishing", "OFF — manual review and posting only")]:
        p.append(f'<tr><td style="border-bottom:1px solid #ddd">{esc(k)}</td><td style="border-bottom:1px solid #ddd"><b>{esc(str(v))}</b></td></tr>')
    p.append("</table>")
    for creator in s.creator_ids:
        name = s.creators[creator]["display_name"]
        pal = s.designs[creator]["palette"]
        crows = [r for r in rows if r["creator"] == creator]
        p.append(f'<h2 style="border-left:8px solid {pal["accent"]};padding-left:10px;margin-top:30px">{esc(name)} '
                 f'<span style="font-size:14px;color:#666">({len([r for r in crows if r in ok])}/5 ready · {esc(s.designs[creator]["identity"])})</span></h2>')
        if creator in sheets:
            p.append(f'<img src="cid:{sheets[creator]}" style="width:100%;max-width:860px;border-radius:8px" alt="{esc(name)} contact sheet">')
        for r in crows:
            if r["status"] == "failed":
                p.append(f'<p style="color:#C62828"><b>#{r["sequence_number"]} FAILED</b> — {esc(r.get("last_error") or "")[:300]}</p>')
                continue
            sources = "; ".join(f'<a href="{esc(x["url"])}">{esc(x["short"])}</a>' if x.get("url") else esc(x["short"])
                                for x in (r["research_sources"] or [])) or "none (no factual claims)"
            inspo = "; ".join(f'<a href="{esc(t["url"])}">{esc(t["platform"])}</a>' for t in (r["trend_refs"] or [])) or "evergreen"
            link = f'<a href="{esc(r["folder_url"])}">Open in Drive</a>' if r.get("folder_url") else "<i>not uploaded</i>"
            warn = [i["msg"] for i in (r["qc_report"] or {}).get("issues", []) if i["severity"] == "warn"]
            p.append(f'''<div style="border:1px solid #e3e3e8;border-radius:10px;padding:12px 14px;margin:10px 0">
<b>#{r["sequence_number"]} · {esc(r["topic"] or "")}</b> — {link}<br>
<span style="color:#555">Hook:</span> {esc(r["hook"] or "")}{f' <span style="color:#555">(format: {esc(fmt)})</span>' if (fmt := ((r.get("content") or {}).get("hook_format") or "")) else ""}{f' <span style="color:#555">· CTA {esc(cv)}</span>' if (cv := (((r.get("content") or {}).get("look") or {}).get("cta") or {}).get("variant")) else ""}<br>
<span style="color:#555">Category / style / hook type:</span> {esc(r["category"] or "")} · {esc(r["design_style"] or "")} · {esc(r["hook_style"] or "")}
 · {r["slide_count"]} slides{" · <b>reserve library</b>" if r.get("source_kind") == "reserve" else ""}<br>
<span style="color:#555">Brand mention:</span> “{esc(r["primary_cta"] or "")}” · <span style="color:#555">Save/share:</span> {esc(r["secondary_cta"] or "")}<br>
<span style="color:#555">Caption:</span> {esc(r["caption"] or "")}<br>
<span style="color:#555">Hashtags:</span> {esc(" ".join(r["hashtags"] or []))}<br>
<span style="color:#555">Evidence:</span> {sources} · <span style="color:#555">Inspired by:</span> {inspo}
{"<br><span style='color:#B26A00'>QC notes: " + esc("; ".join(warn)[:300]) + "</span>" if warn else ""}
</div>''')
    ins = research_insights(ctx, date_str)
    if ins:
        p.append('<h2 style="margin-top:30px">Research insights</h2><p style="color:#666;font-size:13px">These metrics belong to '
                 '<b>public source posts found during research</b>, not to Rezenit\'s carousels (which are unpublished). '
                 'Search-index items have no engagement data; their scores are confidence-adjusted.</p>')
        p.append('<h3>Top discovered trends</h3><ol>')
        for t in ins["top"]:
            label = t["title"] if t["platform"] == "reddit" else (t["topic"] or t["title"])
            metrics = ", ".join(f"{k} {v}" for k, v in (t["engagement_metrics"] or {}).items()) or "metrics unavailable"
            why = (t["source_metadata"] or {}).get("why_it_works") or ""
            p.append(f'<li><a href="{esc(t["source_url"])}">{esc(label[:110])}</a> — {esc(t["platform"])} {esc(t["community"] or "")} · '
                     f'score {t["trend_score"]} (conf {t["confidence"]}) · {esc(metrics)}<br><span style="color:#555">{esc(why or t["main_takeaway"] or "")}</span></li>')
        p.append("</ol>")
        if ins["formats"]:
            p.append("<h3>Best-performing formats in research</h3><ul>" + "".join(
                f'<li>{esc(f["content_format"])}: avg score {f["avg"]} ({f["n"]} posts)</li>' for f in ins["formats"]) + "</ul>")
        if ins["emerging"]:
            p.append("<h3>Emerging topics (last 3 days)</h3><ul>" + "".join(
                f'<li>{esc(e["topic_family"])}: {e["n"]} items across {e["platforms"]} platform(s)</li>' for e in ins["emerging"]) + "</ul>")
        p.append("<h3>Recommended experiments</h3><ul>"
                 "<li>Log real post metrics in the dashboard's <i>Performance Tracking</i> tab — the planner uses them to weight categories and styles.</li>"
                 + "".join(f'<li>Try a <b>{esc(f["content_format"])}</b>-style carousel (strong in research this week).</li>' for f in ins["formats"][:2])
                 + "</ul>")
        p.append("<h3>Research platform status</h3><table cellpadding='4' style='border-collapse:collapse;font-size:13px'>")
        for j in ins["jobs"]:
            p.append(f'<tr><td>{esc(j["platform"])}</td><td>{esc(j["access_method"] or "")}</td><td><b>{esc(j["status"])}</b></td>'
                     f'<td>{j["items_found"]}</td><td style="color:#999">{esc((j["error"] or "")[:80])}</td></tr>')
        p.append("</table>")
    errs = summary.get("errors") or []
    p.append('<h2 style="margin-top:30px">Errors</h2>')
    p.append("<ul>" + "".join(f"<li>{esc(e)}</li>" for e in errs) + "</ul>" if errs else "<p>None.</p>")
    p.append('<p style="color:#888;font-size:12px;margin-top:30px">Generated automatically. Nothing was posted to any platform. '
             'Today\'s folders stay until 11:00 IST tomorrow.</p></div>')
    text = (f"Rezenit Daily Carousel Report – {date_str}\nStatus: {status}\nReady: {len(ok)}/{batch.get('total_expected', 25)} · "
            f"Uploaded: {batch.get('total_uploaded', 0)}\nErrors: {len(errs)}\n")
    return "".join(p), text


def send_daily(ctx, date_str: str, summary: dict) -> str:
    to = ctx.settings.report_recipient()
    sheets = build_contact_sheets(ctx, date_str)
    cids = {c: gmail.new_cid() for c in sheets}
    html_body, text = render_html(ctx, date_str, summary, cids)
    (ctx.settings.output_dir / date_str).mkdir(parents=True, exist_ok=True)
    (ctx.settings.output_dir / date_str / "report.html").write_text(html_body, encoding="utf-8")
    batch = ctx.engine.one("SELECT status FROM carousel_batches WHERE batch_date=?", (date_str,)) or {}
    subject = ctx.settings.section("email")["subject_template"].format(date=date_str)
    if batch.get("status") != "completed":
        subject += f" [{(batch.get('status') or 'failed').upper()}]"
    if ctx.mode == "fake":
        ctx.sent_mail.append({"to": to, "subject": subject, "html": html_body})
        return "sent"
    if not (ctx.auth and to):
        log.warning("email not sent: Google OAuth or REPORT_RECIPIENT missing (report saved to output/%s/report.html)", date_str)
        return "not_configured"
    inline = {cids[c]: p for c, p in sheets.items()}
    max_mb = ctx.settings.section("email").get("max_attachment_mb", 18)
    if sum(p.stat().st_size for p in inline.values()) > max_mb * 1024 * 1024:
        inline = {}
    try:
        gmail.send(ctx.auth, gmail.build_message(to, subject, html_body, text, inline))
        return "sent"
    except Exception as exc:  # noqa: BLE001
        log.error("email failed: %s", exc)
        return f"failed: {exc}"[:200]


def send_error(ctx, subject: str, detail: str) -> str:
    to = ctx.settings.report_recipient()
    body = f"<h2>{esc(subject)}</h2><pre style='white-space:pre-wrap'>{esc(detail[-6000:])}</pre>"
    if ctx.mode == "fake":
        ctx.sent_mail.append({"to": to, "subject": f"[Rezenit engine] {subject}", "html": body})
        return "sent"
    if not (ctx.auth and to):
        log.error("ERROR (email not configured): %s\n%s", subject, detail[-2000:])
        return "not_configured"
    try:
        gmail.send(ctx.auth, gmail.build_message(to, f"[Rezenit engine] {subject}", body, f"{subject}\n\n{detail[-6000:]}"))
        return "sent"
    except Exception as exc:  # noqa: BLE001
        log.error("error email failed: %s", exc)
        return "failed"
