# Free resources & cost report

Principle: nothing paid is integrated. Every critical dependency has a fallback. Limits below
were checked on **2026-11-30**; providers change free tiers, so re-check the "Where to verify"
column a few times a year. **No service in this project was upgraded or given a payment method by the engine.**

| Service | Purpose | Free tier | Limits that matter here | Credentials | Status | Fallback / alternative |
|---|---|---|---|---|---|---|
| **GitHub Actions** | Scheduler + compute for all jobs | Unlimited minutes for **public** repos; 2,000 min/month for private | ~70 min/day used (gen ≈ 40, research 4×≈5, cleanup ≈ 2, health ≈ 3). On a *private* repo this would hit ~2,100 min/month — keep the repo public or trim research to 2 runs/day. Scheduled runs can be delayed/dropped → backup slots. Cron is disabled after 60 days without commits → the health job re-enables workflows. | built-in `GITHUB_TOKEN` | ✅ configured (workflows in this PR) | Cloudflare Cron Triggers could call `workflow_dispatch` if GitHub schedules ever prove unreliable |
| **Gemini API** (Google AI Studio) | Writing, fact-check review, trend annotation | Free tier, no card required | Checked 2026-12-02: the newest Flash models often return "high demand" (503) and gemini-4/pro models are not available on the free tier (429), so the chain is 3.8-flash → 3-flash-preview → flash-latest → 3.5-flash → Lite. Each model has its own daily quota. The first live batch used ≈ 150 requests; the engine stops at **120 requests per Gemini quota day** (free tier: over-quota requests are refused, never billed). If the key is shared with another project (e.g. Reddketing), both draw on the same quota — use a separate key in its own Google Cloud project as `REZENIT_GEMINI_API_KEY`. | `GEMINI_API_KEY` (or `REZENIT_GEMINI_API_KEY`) | ✅ key verified; models tested 2026-12-02 | Reserve library of 38 pre-checked carousels (`config/reserve.yaml`; 18 shared + 10 each for Sarthak and Shalini 2, each tested to render): if Gemini is down or over quota, every empty slot is filled from it, so 25 are always delivered |
| **Google Drive API** | Final carousel storage + private state DB | Included with the Google account (15 GB shared with Gmail/Photos) | ~30–40 MB/day of PNGs. Cleanup moves to Trash (kept 30 days ≈ 1 GB). Set `drive.cleanup_mode: delete` to free space immediately. | OAuth (`drive.file` scope) | ⏳ needs your one-time authorisation | Rendered output is also kept 3 days as a GitHub Actions artifact |
| **Google Sheets API** | Dashboard | Free | 300 read/write requests per minute per project — we use ~20 per run | same OAuth token | ⏳ needs authorisation | Email report contains the same data |
| **Gmail API** | Daily report email | Free | Consumer accounts: 500 recipients/day — we send 1–3 emails/day | OAuth (`gmail.send` scope) | ⏳ needs authorisation | `output/<date>/report.html` artifact |
| **Arctic Shift** (`arctic-shift.photon-reddit.com`) | Reddit research (posts + scores) | Free, no key | Community-run, rate-limited (returns HTTP 422 "slow down"); no SLA. Engine pauses 2 s between subreddits and backs off. | none | ✅ verified working | Official Reddit API adapter (needs an approved app — Reddit requires approval for new apps) |
| **Monid free tools** (`api.monid.ai`, provider "sft") | TikTok search **with metrics** (likes, comments, shares, views), Reddit search, YouTube search, Instagram account posts (no free Instagram search — reads the accounts in `research.yaml: monid.instagram_handles`) | Free endpoints only (wallet $0; the adapter refuses any endpoint that reports a price) | Free tier: 50/hour, 200/day shared by the social tools, per workspace. Engine cap: 40 calls/day (9 per research run, run in parallel — each call takes 1–4 min). A 404 means "nothing found" and is not counted. Explicit words are filtered ("quit porn" finds nothing), so queries use niche-safe phrasing. | `MONID_API_KEY` | ✅ verified working 2026-12-09 | Without the key the Monid adapters report "skipped"; Brave/Arctic Shift still run |
| **Brave Search API** | Search-index discovery for Instagram, TikTok, X, Facebook, Pinterest, Threads, YouTube | Free monthly credit (plan terms change; activation may ask for a card) | Engine budget: 900 queries/month (≈ 840 used: 7 per run × 4 runs/day). Tracked in the research DB; stops at the cap. | `BRAVE_SEARCH_API_KEY` | ✅ verified working | Without it those six platforms are reported "unavailable" — Reddit still works |
| **YouTube Data API v3** | Real view/like/comment counts for YouTube | Free, 10,000 units/day | 2 searches/run × 100 units + video lookups ≈ 900 units/day | `YOUTUBE_API_KEY` (Google Cloud API key) | ⚪ optional, not configured | YouTube via search index (no metrics) |
| **LanguageTool public API** | Grammar/spelling check | Free | 20 requests/min, 20 KB per request — we send 1 per carousel | none | ✅ verified reachable | If unreachable: warning in the report + the LLM reviewer still checks grammar |
| **Crossref / doi.org** | Verifies every evidence-bank DOI | Free | Polite use | none | ✅ 25 of 26 DOIs/URLs verified automatically; the HHS PDF (E23) blocks automated clients (HTTP 403) and is flagged "blocked", not failed | — |
| **Playwright + Chromium** | Rendering PNGs | Open source (Apache-2.0 / BSD) | — | none | ✅ | — |
| **Google Fonts (OFL)** | Typography — 19 families: Inter, Anton, Bebas Neue, Space Grotesk, JetBrains Mono, Fraunces, DM Serif Display, Bangers, Caveat, Archivo Black, Playfair Display, Syne, Oswald, Manrope, Bricolage Grotesque, Instrument Serif, Big Shoulders Display, DM Sans, Sora | Free, commercial use allowed under SIL OFL 1.1 | Licences are committed next to the fonts in `design/fonts/` | none | ✅ | — |
| **The Met Open Access (CC0)** | Painting backgrounds for story carousels — 52 hand-checked works bundled in `design/art/` | Free, public domain (CC0), no attribution required | Object IDs listed in `config/story.yaml` | none | ✅ | — |
| **Wikimedia Commons** | Gym photo backgrounds for story carousels — 43 hand-checked photos (no faces) bundled in `design/photos/` | Free; only public domain, CC0 or CC BY (attribution) — no share-alike, NC or ND | CC BY photographers credited automatically in the caption; licence per file in `config/story.yaml` | none | ✅ | — |
| **TikTok Sans (OFL)** | Story carousel typeface | Free, SIL OFL 1.1 | Licence in `design/fonts/OFL-tiktoksans.txt` | none | ✅ | — |
| **Supabase** | Optional queryable Postgres mirror | Free: 500 MB DB, 2 projects; pauses after 7 days of inactivity (daily writes keep it awake) | Not required — SQLite state lives privately in Drive | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | ⚪ optional, not configured | SQLite in Drive (default) |

## Platforms with no free authorised search (documented limitation)

| Platform | Why there is no free authorised path | What the engine does |
|---|---|---|
| Instagram | Graph API hashtag search needs a Business account + an approved Meta app, and returns no metrics for others' posts | Search-index discovery (`site:instagram.com`), marked **limited** |
| TikTok | Research API is restricted to approved academic researchers | Search-index discovery, **limited** |
| Facebook | Public-content search (Meta Content Library) is restricted to approved researchers | Search-index discovery, **limited** |
| Pinterest | Search/Trends endpoints need an approved app | Search-index discovery, **limited** |
| X | Search is not in the free tier (paid plans only) | Search-index discovery; official adapter ready if you add `X_BEARER_TOKEN` |
| Threads | Keyword search needs an approved app with `threads_keyword_search` | Search-index discovery; official adapter ready if you add `THREADS_ACCESS_TOKEN` |

The engine never logs in, scrapes, bypasses CAPTCHAs or uses browser automation against these platforms.

## Considered but not integrated

| Service | Why not |
|---|---|
| AI image generation (Cloudflare Workers AI, Hugging Face, Gemini image models) | Not needed: every visual is an original SVG/CSS illustration rendered with the text, so there is no dependency on a free GPU tier that can disappear, and no risk of garbled AI text. Cloudflare Workers AI (10,000 free "neurons"/day) is the best candidate if atmospheric backgrounds are wanted later. |
| Stock photos (Unsplash, Pexels, Openverse, Wikimedia) | Pexels/Unsplash need API keys (Pexels unavailable); Wikimedia rate-limits. Public-domain paintings from The Met and hand-checked Wikimedia Commons gym photos are bundled instead. Stock photos add licensing/attribution tracking and risks off-brand or inappropriate imagery for this topic. |
| Paid search (SerpAPI, Apify), paid X API | Paid — would need your approval. |
