# Runbook — operating, logs, recovery

## Trigger a batch manually

GitHub → **Actions → Rezenit daily generation → Run workflow**.
* Leave *date* empty for today (IST), or enter `YYYY-MM-DD` to build a specific day.
* Tick *force* only to rebuild a day that already completed and was emailed (uploads are still not duplicated).

From a terminal with the GitHub CLI:

```bash
gh workflow run rezenit-daily-generation.yml -f date=2026-12-02
```

## Write-ahead (afternoon)

*Rezenit write-ahead* runs at 14:11 and 14:59 IST, just after the Gemini free quota resets (13:30 IST; 12:30 IST
during US summer time), and writes **tomorrow's** carousels with Gemini only — no rendering, upload, email or
reserve. The next 08:00 run falls in the same quota day: it renders, writes any open slots with the quota that is
left, and only then uses the reserve library. Avoid starting a manual write-ahead *and* a manual replace on the
same quota day: they share the 120-request cap. Run it by hand from
**Actions → Rezenit write-ahead → Run workflow**.

## Where to look

| What | Where |
|---|---|
| Run logs | GitHub → Actions → the workflow run → job log |
| Rendered PNGs of a run (3 days) | the run's **Artifacts** section (`rezenit-output-<run id>`) |
| Batch status, per-carousel status, errors | Sheets dashboard → *Daily Overview*, *Carousel Inventory*, *Errors and Job Logs* |
| Why a carousel was rejected/rewritten | `carousel_metadata.json` → `qc_warnings`, and the job log (`attempt N rejected: …`) |
| Cleanup decisions | dashboard → *Errors and Job Logs* → cleanup section |
| Everything (SQL) | `REZENIT DAILY CAROUSELS/_ENGINE_STATE/engine.sqlite` and `research.sqlite` (download and open with any SQLite viewer) |

## Recovering from failures

| Situation | What happens automatically | What you do |
|---|---|---|
| Run failed halfway (API outage, timeout) | Backup runs at 09:17 and 09:49 IST resume from the last checkpoint | Nothing, or *Run workflow* to resume now |
| Some carousels failed QC repeatedly | Single-carousel rewrites, then the reserve library fill the slot; the email shows how many came from the reserve | Nothing. If the subject ever says `[PARTIAL]`, the run itself was cut short — re-run (only missing slots are regenerated) |
| Gemini down all day, over quota, or the daily request cap hit | All 25 slots are filled from the 38-carousel reserve library (18 shared + 10 each for Sarthak and Shalini 2) (unused first, then least-recently-used repeats, flagged in the email) | Check quota at https://aistudio.google.com/ — consider a separate key in its own project |
| Why was a draft rejected? | The last 4 rejected drafts per slot are kept in the carousel's QC report (`qc_report.rejected_drafts` in `engine.sqlite`) with the exact problems | Use them to tune rules or the prompt |
| Upload failed | Carousel stays `validated` locally; next run re-uploads; staging copies are replaced, never duplicated | Re-run |
| Email says `invalid_grant` | Refresh token revoked/expired | Repeat SETUP step 1.5 and update `REZENIT_GOOGLE_REFRESH_TOKEN` |
| Cleanup "stopped without deleting anything" | Nothing was deleted; email explains why (e.g. unknown file inside a date folder) | Remove/move the unexpected item, then *Run workflow* on cleanup (tick *manual*) |
| Cleanup partial failure | Retries with exponential backoff, then emails | Re-run cleanup; already-deleted folders are skipped |
| `state file is leased by run …` | Another run is using the state; the lease expires after 90 min | Wait, or re-run after the other run finishes |
| Scheduled runs stop appearing in Actions (manual runs still work) | — | Actions → each Rezenit workflow → **⋯ → Disable workflow**, then **Enable workflow** (re-registers the schedule under your account). Never re-enable workflows from inside a workflow with the automatic token. GitHub also pauses schedules after 60 days without commits; the same Enable button resumes them. |
| Old days still in Drive | GitHub often starts the 11:00 cleanup cron hours late | Nothing to do: the afternoon generate and write-ahead runs end with `cleanup --sweep`, which removes every past day that passes the safety checks. To force it: *Run workflow* on cleanup (tick *manual*) |
| Monid research "skipped" / "budget reached" | `MONID_API_KEY` secret missing, or the engine's 40-calls/day cap was hit | Add the secret, or lower `monid.per_run` in `config/research.yaml` |
| Need a deleted batch back | Cleanup uses Drive **Trash** (30 days) | Restore from Drive Trash |

## Changing things

* **AI models / quota**: `config/settings.yaml` → `llm.models` (per task: write, review, annotate) and
  `llm.daily_call_budget`. `python -m rezenit.cli health` lists which configured models your key can see.
* **Schedules**: `.github/workflows/rezenit-*.yml` (cron is UTC; IST = UTC + 5:30).
* **Story look (paintings / gym photos / plain colours)**: `config/story.yaml` — `creators.<id>.art` and
  `.photo` are the shares of painting and gym-photo carousels, `palettes` the plain colours. To add a gym photo:
  pick a Commons file that is public domain, CC0 or CC BY (no share-alike), with no recognisable face, add
  `commons:<file name>` with `license`, `credit` and moods, run `python tools/bundle_art.py`, commit `design/photos/`. To add a painting: pick an Open Access object on
  metmuseum.org, check it by eye, add `met:<objectID>` with moods, run `python tools/bundle_art.py`, commit `design/art/`.
* **Creators' looks**: `design/<creator>.json` (palette/fonts) — the validator checks slides against it.
* **Evidence**: add entries to `config/evidence.yaml` with a DOI or URL, then `python -m rezenit.cli verify-sources`.
* **Brand facts**: `config/brand.yaml` — only features listed on rezenit.com; run `verify-brand` after edits.
* **Learning from real results**: fill *Views/Likes/Comments/Shares/Saves* in the dashboard's
  *Performance Tracking* tab after you post. The next run imports them and weights categories, design
  styles and hook styles by real engagement (with shrinkage, so a few posts can't dominate).
