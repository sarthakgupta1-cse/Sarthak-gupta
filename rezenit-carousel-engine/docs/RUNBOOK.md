# Runbook — operating, logs, recovery

## Trigger a batch manually

GitHub → **Actions → Rezenit daily generation → Run workflow**.
* Leave *date* empty for today (IST), or enter `YYYY-MM-DD` to build a specific day.
* Tick *force* only to rebuild a day that already completed and was emailed (uploads are still not duplicated).

From a terminal with the GitHub CLI:

```bash
gh workflow run rezenit-daily-generation.yml -f date=2026-12-02
```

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
| Some carousels failed QC repeatedly | Reserve library fills the slot if possible; report subject says `[PARTIAL]` | Re-run the workflow later (only missing slots are regenerated) |
| Gemini down all day | Reserve carousels are used (each once per 60 days) | Check the Gemini key/quota in AI Studio |
| Upload failed | Carousel stays `validated` locally; next run re-uploads; staging copies are replaced, never duplicated | Re-run |
| Email says `invalid_grant` | Refresh token revoked/expired | Repeat SETUP step 1.5 and update `REZENIT_GOOGLE_REFRESH_TOKEN` |
| Cleanup "stopped without deleting anything" | Nothing was deleted; email explains why (e.g. unknown file inside a date folder) | Remove/move the unexpected item, then *Run workflow* on cleanup (tick *manual*) |
| Cleanup partial failure | Retries with exponential backoff, then emails | Re-run cleanup; already-deleted folders are skipped |
| `state file is leased by run …` | Another run is using the state; the lease expires after 90 min | Wait, or re-run after the other run finishes |
| Need a deleted batch back | Cleanup uses Drive **Trash** (30 days) | Restore from Drive Trash |

## Changing things

* **Schedules**: `.github/workflows/rezenit-*.yml` (cron is UTC; IST = UTC + 5:30).
* **Creators' looks**: `design/<creator>.json` (palette/fonts) — the validator checks slides against it.
* **Evidence**: add entries to `config/evidence.yaml` with a DOI or URL, then `python -m rezenit.cli verify-sources`.
* **Brand facts**: `config/brand.yaml` — only features listed on rezenit.com; run `verify-brand` after edits.
* **Learning from real results**: fill *Views/Likes/Comments/Shares/Saves* in the dashboard's
  *Performance Tracking* tab after you post. The next run imports them and weights categories, design
  styles and hook styles by real engagement (with shrinkage, so a few posts can't dominate).
