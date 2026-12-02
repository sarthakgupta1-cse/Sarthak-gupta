-- Rezenit Carousel Engine — schema v1 (SQLite). Postgres twin: migrations/postgres/001_init.sql
-- JSON columns are stored as TEXT containing JSON.

CREATE TABLE IF NOT EXISTS trends (
  id                TEXT PRIMARY KEY,           -- sha1(platform|url)[:16]
  platform          TEXT NOT NULL,              -- reddit|instagram|tiktok|x|facebook|pinterest|youtube|threads
  access_method     TEXT NOT NULL,              -- e.g. arctic_shift_api, youtube_data_api, brave_search_index
  source_url        TEXT NOT NULL,
  title             TEXT NOT NULL,
  snippet           TEXT,
  topic             TEXT,
  topic_family      TEXT,
  community         TEXT,                       -- subreddit / channel / domain (never a personal username)
  published_at      TEXT,
  discovered_at     TEXT NOT NULL,
  last_seen_at      TEXT NOT NULL,
  engagement_metrics TEXT NOT NULL DEFAULT '{}', -- only metrics actually returned by the source
  metrics_available INTEGER NOT NULL DEFAULT 0,
  trend_score       REAL,
  relevance_score   REAL,
  confidence        REAL,
  content_format    TEXT,
  hook_type         TEXT,
  visual_format     TEXT,
  emotional_angle   TEXT,
  main_takeaway     TEXT,
  suggested_angles  TEXT NOT NULL DEFAULT '[]',
  cluster_id        TEXT,
  reliability       TEXT,                       -- high|medium|low
  annotated         INTEGER NOT NULL DEFAULT 0,
  source_metadata   TEXT NOT NULL DEFAULT '{}',
  UNIQUE (platform, source_url)
);
CREATE INDEX IF NOT EXISTS idx_trends_score ON trends (trend_score DESC);
CREATE INDEX IF NOT EXISTS idx_trends_discovered ON trends (discovered_at);
CREATE INDEX IF NOT EXISTS idx_trends_cluster ON trends (cluster_id);

CREATE TABLE IF NOT EXISTS research_jobs (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id        TEXT NOT NULL,
  platform      TEXT NOT NULL,
  access_method TEXT,
  status        TEXT NOT NULL,                  -- ok|limited|unavailable|error|skipped
  items_found   INTEGER DEFAULT 0,
  items_stored  INTEGER DEFAULT 0,
  started_at    TEXT NOT NULL,
  completed_at  TEXT,
  error         TEXT,
  notes         TEXT
);
CREATE INDEX IF NOT EXISTS idx_research_jobs_run ON research_jobs (run_id);

CREATE TABLE IF NOT EXISTS api_usage (
  provider TEXT NOT NULL,
  period   TEXT NOT NULL,                       -- YYYY-MM or YYYY-MM-DD
  count    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (provider, period)
);

CREATE TABLE IF NOT EXISTS carousel_batches (
  id               TEXT PRIMARY KEY,            -- BATCH-YYYY-MM-DD (deterministic → no duplicates)
  batch_date       TEXT NOT NULL UNIQUE,
  status           TEXT NOT NULL,               -- planning|in_progress|partial|completed|failed|deleted
  total_expected   INTEGER NOT NULL,
  total_completed  INTEGER NOT NULL DEFAULT 0,
  total_uploaded   INTEGER NOT NULL DEFAULT 0,
  run_attempts     INTEGER NOT NULL DEFAULT 0,
  started_at       TEXT,
  completed_at     TEXT,
  email_status     TEXT,
  sheets_status    TEXT,
  cleanup_status   TEXT,
  cleanup_at       TEXT,
  date_folder_ids  TEXT NOT NULL DEFAULT '{}',  -- {creator: drive folder id}
  notes            TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS carousel_ideas (
  id                TEXT PRIMARY KEY,
  batch_id          TEXT NOT NULL REFERENCES carousel_batches(id),
  creator           TEXT NOT NULL,
  sequence_number   INTEGER NOT NULL,
  topic             TEXT,
  hook              TEXT,
  concept           TEXT,
  plan              TEXT NOT NULL DEFAULT '{}',
  trend_references  TEXT NOT NULL DEFAULT '[]',
  originality_score REAL,
  created_at        TEXT NOT NULL,
  status            TEXT NOT NULL,               -- planned|used|rejected
  UNIQUE (batch_id, creator, sequence_number)
);

CREATE TABLE IF NOT EXISTS carousels (
  id                 TEXT PRIMARY KEY,           -- YYYY-MM-DD-<creator>-NN
  batch_id           TEXT NOT NULL REFERENCES carousel_batches(id),
  batch_date         TEXT NOT NULL,
  creator            TEXT NOT NULL,
  sequence_number    INTEGER NOT NULL CHECK (sequence_number BETWEEN 1 AND 99),
  topic              TEXT,
  topic_slug         TEXT,
  hook               TEXT,
  category           TEXT,
  design_style       TEXT,
  hook_style         TEXT,
  topic_family       TEXT,
  feature            TEXT,
  primary_cta        TEXT,
  secondary_cta      TEXT,
  secondary_cta_type TEXT,
  slide_count        INTEGER,
  content            TEXT NOT NULL DEFAULT '{}', -- full slide JSON
  caption            TEXT,
  hashtags           TEXT NOT NULL DEFAULT '[]',
  research_sources   TEXT NOT NULL DEFAULT '[]', -- evidence ids + citations used
  trend_refs         TEXT NOT NULL DEFAULT '[]', -- trend ids + urls that inspired it
  source_kind        TEXT,                       -- llm|reserve
  status             TEXT NOT NULL,              -- planned|written|validated|uploaded|failed
  qc_report          TEXT NOT NULL DEFAULT '{}',
  folder_id          TEXT,
  folder_url         TEXT,
  drive_files        TEXT NOT NULL DEFAULT '{}',
  attempts           INTEGER NOT NULL DEFAULT 0,
  last_error         TEXT,
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL,
  uploaded_at        TEXT,
  upload_status      TEXT NOT NULL DEFAULT 'pending',   -- pending|uploaded|failed|not_configured
  deletion_status    TEXT NOT NULL DEFAULT 'active',    -- active|deleted|failed
  deleted_at         TEXT,
  UNIQUE (batch_date, creator, sequence_number)
);
CREATE INDEX IF NOT EXISTS idx_carousels_batch ON carousels (batch_id);
CREATE INDEX IF NOT EXISTS idx_carousels_date ON carousels (batch_date);

CREATE TABLE IF NOT EXISTS content_memory (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  carousel_id TEXT,
  batch_date  TEXT NOT NULL,
  creator     TEXT,
  kind        TEXT NOT NULL,                     -- topic|hook|structure|metaphor|visual|cta|feature|source|category|style
  value       TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  UNIQUE (carousel_id, kind, value)
);
CREATE INDEX IF NOT EXISTS idx_memory_kind_date ON content_memory (kind, batch_date);

CREATE TABLE IF NOT EXISTS performance_observations (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  carousel_id  TEXT NOT NULL,
  platform     TEXT NOT NULL,
  views        INTEGER,
  likes        INTEGER,
  comments     INTEGER,
  shares       INTEGER,
  saves        INTEGER,
  collected_at TEXT NOT NULL,
  data_source  TEXT NOT NULL,                    -- manual_sheet|import|legacy_manual
  UNIQUE (carousel_id, platform, data_source)
);

CREATE TABLE IF NOT EXISTS design_experiments (
  id               INTEGER PRIMARY KEY AUTOINCREMENT,
  carousel_id      TEXT UNIQUE,
  creator          TEXT NOT NULL,
  design_style     TEXT NOT NULL,
  palette          TEXT,
  layout           TEXT,
  category         TEXT,
  hook_style       TEXT,
  experiment_notes TEXT,
  observations     TEXT,
  created_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS job_runs (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  job         TEXT NOT NULL,                     -- generate|cleanup|research|health
  run_key     TEXT,                              -- e.g. batch date or GitHub run id
  status      TEXT NOT NULL,                     -- running|ok|partial|failed|skipped
  started_at  TEXT NOT NULL,
  finished_at TEXT,
  details     TEXT NOT NULL DEFAULT '{}',
  error       TEXT
);
CREATE INDEX IF NOT EXISTS idx_job_runs_job ON job_runs (job, started_at);

CREATE TABLE IF NOT EXISTS cleanup_log (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  run_at      TEXT NOT NULL,
  target_date TEXT NOT NULL,
  carousel_id TEXT,
  folder_id   TEXT,
  action      TEXT NOT NULL,                     -- trash|delete|skip|abort
  status      TEXT NOT NULL,                     -- ok|failed|skipped
  detail      TEXT
);

CREATE TABLE IF NOT EXISTS kv (
  key        TEXT PRIMARY KEY,
  value      TEXT,
  updated_at TEXT NOT NULL
);
