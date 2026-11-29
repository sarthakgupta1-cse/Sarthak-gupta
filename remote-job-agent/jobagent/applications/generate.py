"""Tailored CV and cover letter per qualified job (DOCX + PDF).

Truthfulness by construction: every sentence of experience comes verbatim from
profile/profile.yaml, which is written from the user's own resume. Tailoring
only selects and reorders. Nothing is reworded into new claims.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from ..config import ROOT
from ..skills import extract_skills

PROFILE = ROOT / "profile" / "profile.yaml"
OUT = ROOT / "out"


def _safe(s: str) -> str:
    return re.sub(r"[^\w\-]+", "_", s).strip("_")[:60] or "Unknown"


def _kw(job: dict) -> set[str]:
    raw = job["raw"]
    words = {w.strip().lower() for w in extract_skills(raw["description"] + " " + raw["title"], limit=40).split(",") if w.strip()}
    words |= {job["ev"]["category"].lower()}
    return words


def _score(text: str, tags: list[str], kws: set[str]) -> int:
    t = text.lower()
    return sum(2 for k in kws if k in {x.lower() for x in tags}) + sum(1 for k in kws if k in t)


def tailor(profile: dict, job: dict) -> dict:
    kws = _kw(job)
    cat = job["ev"]["category"]
    summary = (profile.get("summaries") or {}).get(cat) or profile.get("summary", "")
    skills = sorted(profile.get("skills", []), key=lambda s: (s.lower() not in kws and not any(s.lower() in k for k in kws)))
    exp = []
    for role in profile.get("experience", []):
        bullets = sorted(role.get("bullets", []), key=lambda b: -_score(b["text"], b.get("tags", []), kws))
        exp.append({**role, "bullets": [b["text"] for b in bullets]})
    projects = sorted(profile.get("projects", []), key=lambda p: -_score(p.get("description", ""), p.get("tags", []), kws))
    matched = [s for s in skills if s.lower() in kws or any(s.lower() in k for k in kws)]
    # the most job-relevant lines across all roles, for the cover letter (stable order on ties)
    flat = [(b["text"], _score(b["text"], b.get("tags", []), kws), i)
            for i, b in enumerate(x for role in profile.get("experience", []) for x in role.get("bullets", []))]
    best = [t for t, sc, i in sorted(flat, key=lambda x: (-x[1], x[2]))]
    return {"summary": summary, "skills": skills[:12], "experience": exp, "projects": projects[:3],
            "matched": matched, "best_bullets": best}


def cover_letter_text(profile: dict, job: dict, t: dict, custom: str | None = None) -> str:
    """Short, specific letter built only from profile facts plus the job's own wording."""
    if custom:
        return custom
    raw, cat = job["raw"], job["ev"]["category"]
    cl = profile.get("cover_letter") or {}
    intro = ((cl.get("by_category") or {}).get(cat) or cl.get("intro") or profile.get("summary", "")).strip()
    generic = {"fluent english", "editing", "proofreading", "research", "fact-checking"}
    matched = [m for m in t["matched"] if m.lower() not in generic][:3]
    if len(matched) < 2:          # one weak keyword reads oddly; use a neutral lead-in instead
        matched = []
    top = t.get("best_bullets", [])[:2] or [b for r in t["experience"] for b in r["bullets"][:1]][:2]
    p1 = f"I'm applying for the {raw['title']} role at {raw['company']}. {intro}"
    p2 = ""
    if matched:
        p2 = (f"Your posting asks for {', '.join(matched[:-1]) + ' and ' + matched[-1] if len(matched) > 1 else matched[0]}"
              ". Some of my recent work that fits:\n" + "\n".join(f"• {b}" for b in top))
    elif top:
        p2 = "A few things from my recent work that relate to this role:\n" + "\n".join(f"• {b}" for b in top)
    p3 = (cl.get("closing") or "I'd be glad to talk about how I could help your team.").strip()
    return "\n\n".join(x for x in ["Dear Hiring Team,", p1, p2, p3, f"Kind regards,\n{profile['name']}"] if x)


def _docx_cv(path: Path, p: dict, t: dict, job: dict) -> None:
    from docx import Document
    from docx.shared import Pt
    d = Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10.5)
    d.add_heading(p["name"], level=0)
    d.add_paragraph(" | ".join(filter(None, [p.get("location"), p.get("email"), p.get("phone"), *p.get("links", [])])))
    if p.get("headline"):
        d.add_paragraph(p["headline"]).runs[0].bold = True
    d.add_heading("Summary", level=1)
    d.add_paragraph(t["summary"])
    d.add_heading("Skills", level=1)
    d.add_paragraph(", ".join(t["skills"]))
    d.add_heading("Experience", level=1)
    for r in t["experience"]:
        para = d.add_paragraph()
        para.add_run(f"{r['title']} — {r['company']}").bold = True
        para.add_run(f"   {r.get('start', '')} – {r.get('end', '')}  {r.get('location', '')}")
        for b in r["bullets"]:
            d.add_paragraph(b, style="List Bullet")
    if t["projects"]:
        d.add_heading("Projects", level=1)
        for pr in t["projects"]:
            para = d.add_paragraph()
            para.add_run(pr["name"] + ": ").bold = True
            para.add_run(pr.get("description", ""))
    d.add_heading("Education", level=1)
    for e in p.get("education", []):
        d.add_paragraph(f"{e.get('degree', '')} — {e.get('school', '')} ({e.get('year', '')})")
    if p.get("certifications"):
        d.add_heading("Certifications", level=1)
        for c in p["certifications"]:
            d.add_paragraph(str(c), style="List Bullet")
    d.save(path)


def _docx_letter(path: Path, text: str) -> None:
    from docx import Document
    d = Document()
    for block in text.split("\n\n"):
        d.add_paragraph(block)
    d.save(path)


def _pdf(path: Path, blocks: list[tuple[str, str]]) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    ss = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    story = []
    for kind, txt in blocks:
        esc = txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
        style = {"title": ss["Title"], "h": ss["Heading3"], "b": ss["Bullet"]}.get(kind, ss["BodyText"])
        story.append(Paragraph(("• " + esc) if kind == "b" else esc, style))
        if kind in ("p",):
            story.append(Spacer(1, 4))
    doc.build(story)


def _cv_blocks(p, t):
    b = [("title", p["name"]), ("p", " | ".join(filter(None, [p.get("location"), p.get("email"), p.get("phone"), *p.get("links", [])])))]
    if p.get("headline"):
        b.append(("p", p["headline"]))
    b += [("h", "Summary"), ("p", t["summary"]), ("h", "Skills"), ("p", ", ".join(t["skills"])), ("h", "Experience")]
    for r in t["experience"]:
        b.append(("p", f"{r['title']} — {r['company']}   {r.get('start', '')} – {r.get('end', '')}  {r.get('location', '')}"))
        b += [("b", x) for x in r["bullets"]]
    if t["projects"]:
        b.append(("h", "Projects"))
        b += [("p", f"{pr['name']}: {pr.get('description', '')}") for pr in t["projects"]]
    b.append(("h", "Education"))
    b += [("p", f"{e.get('degree', '')} — {e.get('school', '')} ({e.get('year', '')})") for e in p.get("education", [])]
    return b


def generate_one(profile: dict, job: dict, base: Path, custom_letter: str | None = None) -> Path:
    raw = job["raw"]
    d = base / _safe(raw["company"]) / _safe(raw["title"])
    d.mkdir(parents=True, exist_ok=True)
    t = tailor(profile, job)
    letter = cover_letter_text(profile, job, t, custom_letter)
    _docx_cv(d / "Customized_CV.docx", profile, t, job)
    _pdf(d / "Customized_CV.pdf", _cv_blocks(profile, t))
    _docx_letter(d / "Cover_Letter.docx", letter)
    _pdf(d / "Cover_Letter.pdf", [("p", x) for x in letter.split("\n\n")])
    if not (d / "Job_Description.txt").exists():
        (d / "Job_Description.txt").write_text(f"{raw['title']}\n{raw['company']}\n\n{raw['description']}\n", encoding="utf-8")
    return d


def _sha(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


_MIME = {".pdf": "application/pdf", ".txt": "text/plain",
         ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def generate_all(limit: int = 8, profile_path: Path = PROFILE, state_path: Path | None = None,
                 cv_status_path: Path | None = None) -> dict:
    """Documents for verified jobs that don't have them yet (new, promoted, or already in All Jobs).

    Highest-paying first, capped per day so the run stays quick; the rest follow on later days.
    Writes out/docs_manifest.json for the Drive upload and the sheet update.
    """
    if not profile_path.exists():
        return {"status": "skipped", "reason": "profile/profile.yaml not found: waiting for the updated resume"}
    profile = yaml.safe_load(profile_path.read_text(encoding="utf-8"))
    state = json.loads((state_path or OUT / "state.json").read_text(encoding="utf-8"))
    done: set[str] = set()
    cv_path = cv_status_path or OUT / "cv_status.json"
    if cv_path.exists():   # 'All Jobs'!Z2:Z aligned with all_ids: rows already marked "Yes"
        d = json.loads(cv_path.read_text(encoding="utf-8") or "[]")
        vals = d.get("values", []) if isinstance(d, dict) else d
        ids = state["history"]["all_ids"]
        done = {ids[i] for i, r in enumerate(vals) if i < len(ids) and r and str(r[0]).startswith("Yes")}
    pool = state["new_jobs"] + state.get("promoted", []) + state.get("existing_all", [])
    seen, jobs = set(), []
    for j in pool:
        if j["ev"]["decision"] == "qualified" and j["job_id"] not in done and j["job_id"] not in seen:
            seen.add(j["job_id"])
            jobs.append(j)
    jobs.sort(key=lambda j: -(j["ev"].get("monthly_usd") or 0))
    pending = len(jobs) - min(len(jobs), limit) if limit else 0
    if limit:
        jobs = jobs[:limit]
    manifest = []
    for j in jobs:
        d = generate_one(profile, j, OUT / "Job_Applications")
        folder = f"{j['raw']['company']} – {j['raw']['title']}"[:120]
        files = [{"name": f.name, "path": str(f.resolve()), "sha256": _sha(f), "mime": _MIME[f.suffix]}
                 for f in sorted(d.iterdir()) if f.suffix in _MIME]
        manifest.append({"job_id": j["job_id"], "folder": folder, "files": files})
    (OUT / "docs_manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"status": "ok", "generated": len(manifest), "still_pending": pending,
            "jobs": [m["folder"] for m in manifest]}


def sheet_requests(run_date: str) -> list[dict]:
    """updateCells requests marking CV / cover letter as prepared, located by Job ID."""
    from .. import sheets as S
    manifest = json.loads((OUT / "docs_manifest.json").read_text(encoding="utf-8"))
    rows = json.loads((OUT / "row_ids_after.json").read_text(encoding="utf-8"))
    reqs = []
    cv_col = S.JOB_COLUMNS.index("CV Prepared")
    trk_cv = S.TRACKER_COLUMNS.index("CV Version")
    for m in manifest:
        jid, val = m["job_id"], f"Yes – {run_date} (Drive: Job_Applications/{m['folder']})"
        if jid in rows[S.ALL_JOBS]:
            r = rows[S.ALL_JOBS].index(jid) + 1
            reqs.append({"updateCells": {"start": {"sheetId": S.SHEET_IDS[S.ALL_JOBS], "rowIndex": r, "columnIndex": cv_col},
                                         "rows": [{"values": [{"userEnteredValue": {"stringValue": val}}] * 2}],
                                         "fields": "userEnteredValue"}})
        if jid in rows[S.TRACKER]:
            r = rows[S.TRACKER].index(jid) + 1
            reqs.append({"updateCells": {"start": {"sheetId": S.SHEET_IDS[S.TRACKER], "rowIndex": r, "columnIndex": trk_cv},
                                         "rows": [{"values": [{"userEnteredValue": {"stringValue": f"Customized_CV {run_date}"}},
                                                              {"userEnteredValue": {"stringValue": f"Cover_Letter {run_date}"}}]}],
                                         "fields": "userEnteredValue"}})
    return reqs
