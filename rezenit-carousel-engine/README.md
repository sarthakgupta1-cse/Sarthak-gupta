# Rezenit Carousel Intelligence Engine

Every day, in the cloud, with no laptop involved:

1. **Researches** what resonates across 8 platforms (every 6 h), scores and clusters trends.
2. **Plans** a balanced portfolio of 25 carousels — 5 each for **Tanmay**, **Yash**, **Shalini** (illustrated),
   **Sarthak** (blunt text notes, TikTok) and **Shalini 2** (chat / Q&A / letters, Instagram).
3. **Writes** original copy with Gemini (free tier), grounded in a verified evidence bank, then **fact-checks** it twice
   (deterministic rules + an LLM editor) and rewrites anything that fails.
4. **Renders** 5–7 PNG slides per carousel at 1080×1350 in three permanent visual identities, and
   **validates** every slide (bounds, clipping, text size, overlap, contrast, fonts, numbering, palette, no promo wording or images).
5. **Uploads** to Google Drive (`REZENIT DAILY CAROUSELS/<CREATOR>/<YYYY-MM-DD>/<YYYY-MM-DD_NN_TOPIC>/`),
   **updates** a Google Sheets dashboard and **emails** a report with contact sheets.
6. **Deletes** the previous day's carousels at 11:00 IST — only those, verified by Drive IDs + metadata.

**It never publishes anything.** Output is for manual review and posting.

```
14:11 IST  write-ahead ──▶ tomorrow's carousels written on the fresh Gemini quota day (no upload)
08:00 IST  generate  ──▶ renders + uploads, retries anything unwritten ──▶ Drive + Sheets + email
11:00 IST  cleanup   ──▶ every past day's folders → Drive Trash (also swept at the end of
                          the afternoon generate / write-ahead runs, since GitHub starts crons late)
every 6 h  research  ──▶ trend database
18:37 IST  health    ──▶ email only if something is wrong
```

## Quick start

```bash
cd rezenit-carousel-engine
pip install -r requirements.txt && python -m playwright install chromium
cp .env.example .env                       # add GEMINI_API_KEY at minimum
python -m rezenit.cli research --local     # build a trend DB
python -m rezenit.cli generate --local     # full batch into ./output (no Google calls)
python -m pytest -q tests                  # 47 tests incl. full fake batches, AI-outage and visual-variety checks
```

Cloud setup (Google authorisation + GitHub secrets): **[docs/SETUP.md](docs/SETUP.md)**.
Operating, logs and recovery: **[docs/RUNBOOK.md](docs/RUNBOOK.md)**.
How it works and the DB schema: **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.
Costs and limits: **[FREE_RESOURCES.md](FREE_RESOURCES.md)**.

## Commands

| Command | Purpose |
|---|---|
| `python -m rezenit.cli generate [--date D] [--force] [--local]` | Build (or resume) a day's batch |
| `python -m rezenit.cli cleanup [--date D] [--sweep] [--manual]` | Delete a past day's batch from Drive (`--sweep`: every past day still there) |
| `python -m rezenit.cli research [--local] [--no-llm]` | Refresh trends |
| `python -m rezenit.cli health [--notify]` | Check credentials, APIs and last runs |
| `python -m rezenit.cli sandbox-test [--fake]` | Rehearse cleanup in an isolated Drive sandbox |
| `python -m rezenit.cli verify-sources` | Re-check every evidence DOI/URL |
| `python -m rezenit.cli verify-brand` | Re-check store links and features on rezenit.com |
| `python -m rezenit.cli status` | Latest batches and job runs |

## Where things live

```
config/      settings, brand facts (verified), evidence bank, creators, creative taxonomy, research, reserve library
design/      tanmay.json · yash.json · shalini.json (permanent identities), fonts (OFL), brand assets
rezenit/     research/ (8 adapters, scoring, clustering) · content/ (planner, writer, QC, fact-check, memory)
             rendering/ (layouts, SVG illustrations, renderer, validation) · integrations/ (Drive, Sheets, Gmail)
             automation/ (generate, cleanup, research, health, sandbox) · reporting/ (email, dashboard, contact sheets)
migrations/  sqlite + postgres (Supabase) schema
tests/       unit + end-to-end tests
```

## Content rules the engine enforces

* **One clear CTA, kept out of the content.** The content slides stay promotion-free (no app name, "download",
  store names or "link in bio"). After them comes one **CTA slide** about the RezenIt app — headline matched to
  the carousel's feature, what the app does, "On the App Store and Google Play", "Link in bio" — on one of two
  backgrounds that are A/B tested (alternating within each creator's day; `cta A`/`cta B` in the dashboard's
  Design tab): **A** the home-screen "Quit P*rn" folder screenshot with the RezenIt icon (`design/cta/folder.jpg`,
  folder title censored), **B** a designed dark background with the icon drawn in vector. The caption gets one
  matching CTA line ("… link in bio") before Sources. Copy lives in `config/story.yaml: cta`.
* Every carousel has a save/share line; wording varies across the day.
* Every statistic or research/brain claim must cite an evidence-bank entry, and only that entry's numbers may appear.
* No shame, no cure promises, no "dopamine detox", no brain-damage claims, no fake testimonials, "p*rn" always censored.
* No repeats: hooks/topics are compared with 60 days of history (including the earlier hand-made carousels).
* **Proven hook formats.** Slide 1 of every carousel follows one of 15 hook formats that currently over-perform on
  TikTok/Instagram (POV, before/after, day N of, if you… know this, ranking, I did this, why do people, nobody tells
  you, how to, for under $, warning, versus, numbered list, curiosity, direct address), weighted by their reported
  reach multiplier. 5 different formats per creator, at most 2 of a format per day, and formats used in the last
  few days are down-weighted (`config/creative.yaml: hook_formats`). The format is shown in the email and dashboard.
* **Story carousels (default, `config/story.yaml`).** The photo-carousel look of the big TikTok/Instagram
  accounts: one full-bleed background per slide and centred white or dark text in TikTok Sans — no name, no
  counter, no footer, no decoration. Each carousel is either *art* (a different public-domain painting from The
  Met on every slide, picked by the mood the writer gives that slide, darkened just enough for the text),
  *photo* (a dark gym photo per slide — equipment, hands, chalk, stairs, no faces — from Wikimedia Commons, public
  domain / CC0 / CC BY only; CC BY photographers are credited in the caption). **Every carousel has image
  backgrounds** — a plain colour is only a last resort if the bundled images are missing. The art/photo mix is
  set per creator (Tanmay and Yash half gym photos, Sarthak mostly paintings, Shalini and Shalini 2 paintings);
  no image repeats within a creator's day. 168 paintings and 77 photos are bundled. Sources go in the caption. Images are bundled in
  `design/art/` and `design/photos/` (add more with `tools/bundle_art.py`), so rendering needs no network and no
  API key. Set
  `enabled: false` to go back to the designed formats below.
* **Clean design.** One typographic grid for every slide: a quiet top line (creator name + page counter), big
  type, generous margins, solid backgrounds, a single accent colour and flat diagrams. No grain, glows, stickers,
  tilted tiles, icons or cartoon characters (`rezenit/rendering/layouts.py`, `templates/base.css`).
* **No two carousels look alike.** Each carousel gets its own look: one of 6 palettes from the creator's
  palette family, one of 6 font pairings (19 OFL fonts), alignment, vertical position, highlight style
  (accent colour or underline), counter style and hook slide (plain or on the accent colour). No palette or font pairing repeats within a creator's day, the least-recently-used
  options come back first, and no full combination repeats within 30 days (`rezenit/rendering/look.py`).
* **Two text-first formats** (`rezenit/rendering/formats.py`), each with 5 layouts so every carousel of the day
  looks different: Sarthak — notes · thread · typewriter · bold · index card; Shalini 2 — chat · Q&A · letter ·
  sticky notes · quote card. Both use light "paper" and pastel palettes, unlike the three dark illustrated
  identities, and follow the same rules (citations, no shame, brand named once, no download wording).
* **Free, and 25 every day.** Gemini's free tier is never billed. Each creator's 5 carousels are written in one
  request and reviewed in one; the afternoon write-ahead writes tomorrow's batch right after the quota resets, so the morning run only renders; the engine stops
  at 120 requests per quota day. Each slot falls back step by step: the creator's batch (3 rounds) → a focused single-carousel
  rewrite (2 rounds) → an unused reserve carousel → the least-recently-used reserve carousel. A slide that fails
  layout validation gets a different layout, then a shorter rewrite, then a reserve carousel.
