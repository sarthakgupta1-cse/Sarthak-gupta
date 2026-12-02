# Setup — what you need to do once (≈ 20 minutes)

The code, schedules and tests are in place. Three things need **your** accounts: a Google
authorisation, a few GitHub secrets, and merging the pull request so the schedules go live.

## 1. Google authorisation (Drive + Sheets + Gmail)

You may already have an OAuth client from the Reddketing engine (`GMAIL_CLIENT_ID`). You can reuse
that *client*, but you need a **new refresh token** with the Drive scope.

1. Open <https://console.cloud.google.com/> → select (or create) a project.
2. **APIs & Services → Library**: enable **Google Drive API**, **Google Sheets API**, **Gmail API**.
3. **APIs & Services → OAuth consent screen**: User type *External*; add your Gmail address as a test user.
   Then click **Publish app → In production**. (Apps left in *Testing* get refresh tokens that
   **expire after 7 days** and the daily job would stop. Publishing a personal app does not need
   Google verification; you will just see an "unverified app" warning once — click *Advanced → Continue*.)
4. **APIs & Services → Credentials → Create credentials → OAuth client ID → Desktop app**.
   Copy the client ID and client secret.
5. On your computer, in this folder:
   ```bash
   python scripts/google_auth.py --client-id YOUR_ID.apps.googleusercontent.com --client-secret YOUR_SECRET
   ```
   Sign in with the Google account that should own the Drive folder, approve, and copy the printed refresh token.

Scopes requested: `drive.file` (the engine can only see files **it created** — it cannot read or delete
anything else in your Drive) and `gmail.send` (send only; it cannot read your email).

## 2. GitHub secrets

Repository → **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Value | Required |
|---|---|---|
| `REZENIT_GEMINI_API_KEY` | **Recommended:** a Gemini key created in a *separate* Google Cloud project (<https://aistudio.google.com/app/apikey> → Create API key → new project). Free-tier quotas are per project, and the Reddketing engine already uses `GEMINI_API_KEY` at almost the same time each morning. If this secret is missing, the workflows fall back to `GEMINI_API_KEY`. | recommended |
| `GEMINI_API_KEY` | Existing shared key (fallback) | already exists |
| `REZENIT_GOOGLE_CLIENT_ID` | from step 1.4 | yes |
| `REZENIT_GOOGLE_CLIENT_SECRET` | from step 1.4 | yes |
| `REZENIT_GOOGLE_REFRESH_TOKEN` | from step 1.5 | yes |
| `REZENIT_REPORT_RECIPIENT` | the address that should receive reports | yes |
| `BRAVE_SEARCH_API_KEY` | Brave Search API key | recommended (may already exist) |
| `YOUTUBE_API_KEY` | Google Cloud API key with YouTube Data API v3 enabled | optional |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | only if you want the Postgres mirror | optional |

The recipient is a secret (not in config) because this repository is public.

## 3. Go live

1. Merge the pull request into the default branch — GitHub only runs schedules from the default branch.
2. **Actions → Rezenit health check → Run workflow** (tick *notify*). You should get an email; every line should be `OK`.
3. **Actions → Rezenit trend research → Run workflow** (builds the first trend DB).
4. **Actions → Rezenit daily generation → Run workflow**. In ~30–45 minutes you get the report email and
   `REZENIT DAILY CAROUSELS` appears in your Drive with the Sheets dashboard inside it.
5. Optional but recommended: run the cleanup rehearsal against real Drive from your computer
   (`python -m rezenit.cli sandbox-test` with the `.env` filled in). It creates and removes test folders
   inside a separate `REZENIT TEST SANDBOX` folder only.

## 4. Retire the old sync

The earlier Apps Script (`rezenit-carousels/drive-sync/Code.gs`) copies folders into
"Rezenit TikTok Carousel". Once the new engine has delivered a day successfully, disable that
script's hourly trigger in <https://script.google.com/> so you don't get two parallel systems.
The engine never touches that folder.
