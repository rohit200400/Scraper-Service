# Job Market Intelligence Platform — Scraping Layer

Phase 1 of the Job Market Intelligence Platform: a modular, production-grade
scraping service that collects job postings from public job boards and
stores raw, deduplicated JSON locally. No database yet — this phase is
strictly about reliable ingestion of raw data.

## 1. Architecture

Clean, layered architecture with strict separation of concerns:

```
project/
├── config/                    # Environment + YAML-driven settings (no hardcoded secrets)
│   ├── settings.py              # .env-backed global settings (Pydantic BaseSettings)
│   ├── source_config.py          # loads config/sources.yaml (enable/disable, overrides)
│   └── sources.yaml               # per-source enable flags + timeout/retry overrides
├── scraper/
│   ├── base/                    # Reusable scraper contract (HTTP, retries, logging, run())
│   │   ├── base_scraper.py
│   │   └── registry.py           # plugin registry: @register_scraper + discover_scrapers()
│   ├── sources/                  # One file per job board - only parsing logic lives here
│   │   ├── remoteok.py
│   │   ├── remotive.py
│   │   └── wellfound.py          # scaffold, not implemented (JS-rendered, anti-bot)
│   ├── models/                    # Pydantic data contracts
│   │   └── job_posting.py
│   ├── runner.py                  # concurrent execution (ThreadPoolExecutor)
│   └── utils/                      # Cross-cutting concerns
│       ├── hashing.py               # SHA256 dedup hashing
│       ├── dedup.py                  # persistent cross-run dedup index
│       ├── atomic.py                  # atomic (temp-file + replace) writes
│       ├── logger.py                   # loguru configuration
│       └── storage.py                   # raw JSONL persistence
├── storage/
│   ├── raw/YYYY-MM-DD/<source>/jobs.jsonl   # scraped output (gitignored)
│   ├── raw/_dedup/<source>.hashes            # persisted SHA256 hash index (gitignored)
│   └── logs/                                  # rotating log files (gitignored)
├── tests/                       # pytest unit + mock tests
├── main.py                      # orchestrator entry point
├── requirements.txt
├── .env.example
└── pytest.ini
```

**Why this layout:**
- `base/` defines *how* to scrape (HTTP session, retries, timeouts, logging,
  persistence, dedup) once, so every source only implements *what* to scrape.
- `base/registry.py` decouples orchestration from source implementations:
  a source registers itself with `@register_scraper`, and `main.py` never
  needs to know the concrete list of sources - required to scale past a
  handful of job boards.
- `sources/` are thin adapters: fetch raw data, map it onto `JobPosting`.
  Adding a new job board means adding one file with `@register_scraper`.
- `models/` is the single source of truth for the data contract, validated
  by Pydantic at the boundary (untrusted external data in, validated data out)
  and is unchanged by this refactor - fully backward compatible.
- `utils/` holds infrastructure concerns (hashing, dedup, atomic writes,
  logging, storage) that are reused by every source, not duplicated per-scraper.
- `config/` isolates all environment/secrets handling and per-source YAML
  overrides behind two small modules.

**Reliability model:** `BaseScraper.run()` is a template method — it fetches,
dedups against previously-seen job hashes, times, logs, and persists a
source's *new* jobs, and never lets an exception from one source escape and
crash the whole batch. `scraper/runner.py` then runs every source's `run()`
concurrently via a bounded `ThreadPoolExecutor`, so one source's slowness or
failure doesn't block or take down the others.

## 2. Data Model — `JobPosting`

Defined in [scraper/models/job_posting.py](scraper/models/job_posting.py) using Pydantic v2:

| Field         | Type              | Notes                                        |
|---------------|-------------------|-----------------------------------------------|
| `source`      | `str`             | e.g. `"remoteok"`                             |
| `title`       | `str`             | required, non-blank                           |
| `company`     | `str`             | required, non-blank                           |
| `location`    | `Optional[str]`   |                                                |
| `salary`      | `Optional[str]`   | free-form (ranges/currencies vary by source)  |
| `job_url`     | `HttpUrl`         | validated URL                                 |
| `description` | `Optional[str]`   |                                                |
| `skills`      | `List[str]`       | defaults to `[]`                              |
| `posted_date` | `Optional[datetime]` |                                             |
| `scraped_at`  | `datetime`        | defaults to UTC now                           |
| `job_hash`    | `str`             | auto-derived SHA256, see below                |

## 3. Deduplication

`scraper/utils/hashing.py` exposes:

```python
def generate_job_hash(title: str, company: str, job_url: str) -> str
```

It normalizes (`strip` + `lower`) and SHA256-hashes `title|company|job_url`.
`JobPosting` computes `job_hash` automatically via a Pydantic model
validator if one isn't supplied explicitly.

This hash also powers **cross-run persistence** via `scraper/utils/dedup.py`:
before saving, `BaseScraper.run()` loads the set of hashes already seen for
that source from `storage/raw/_dedup/<source>.hashes`, filters out jobs
already seen on a previous run, and only writes + indexes genuinely new
postings. This keeps daily re-scrapes from re-persisting the same listings
over and over as the dataset grows toward 1M+ records.

## 4. Reliability

- **Retries + exponential backoff**: `BaseScraper._request()` wraps
  `requests` calls with `tenacity` (`stop_after_attempt(MAX_RETRIES)`,
  `wait_exponential`), retrying only on `requests.exceptions.RequestException`.
  `MAX_RETRIES`/`REQUEST_TIMEOUT` can be overridden per-source via
  `config/sources.yaml`.
- **Timeouts**: every request uses `REQUEST_TIMEOUT` (or its per-source override).
- **Graceful failure**: `BaseScraper.run()` catches all exceptions from
  `fetch_jobs()` and from persistence, logs them with context, and returns
  an empty list instead of raising — one source failing never stops the others.
  `scraper/runner.py` adds a second layer of isolation around concurrent
  execution so a crashing task can't take down the thread pool.
- **Atomic writes**: both the JSONL output and the dedup hash index are
  written via `scraper/utils/atomic.py` (temp file + `os.replace`), so a
  crash mid-write never leaves a corrupted/partial file behind.
- **Logging**: structured `loguru` logs (console + rotating file at
  `storage/logs/scraper.log`) for: scraper started, completed, jobs found,
  dedup results, failures (with error context), and elapsed execution time.

## 5. Security

- `USER_AGENT`, `REQUEST_TIMEOUT`, `MAX_RETRIES`, `MAX_WORKERS` are all
  configurable via environment variables / `.env` (see
  [.env.example](.env.example)) — nothing is hardcoded.
- No secrets are committed; `.env` is gitignored.
- Pydantic validates every field at the parsing boundary (blank titles,
  malformed URLs, etc. are rejected before they reach storage).
- `config/sources.yaml` is parsed with `yaml.safe_load` (no arbitrary object
  deserialization) and validated through a Pydantic model before use.

## 6. Sources

| Source     | Status        | Mechanism                                              |
|------------|---------------|---------------------------------------------------------|
| RemoteOK   | Implemented   | Public JSON API (`https://remoteok.com/api`)             |
| Remotive   | Implemented   | Public JSON API (`https://remotive.com/api/remote-jobs`), used as the development/demo source |
| Wellfound  | Scaffolded only | Requires JS rendering + has anti-bot protections; left as an extension point for a future Playwright-based implementation |

LinkedIn is intentionally **not** scraped, per platform ToS.

## 6b. Plugin Registry & Concurrency

Sources are no longer hardcoded into `main.py`. Each source registers itself:

```python
@register_scraper
class RemoteOKScraper(BaseScraper):
    name = "remoteok"
    ...
```

`main.py` calls `discover_scrapers()` (imports every module under
`scraper/sources/`, which triggers their `@register_scraper` calls), applies
enable/disable + per-source overrides from `config/sources.yaml`, and runs
them all concurrently via `scraper/runner.py`:

```python
run_scrapers_concurrently(scrapers, max_workers=settings.max_workers)
```

`max_workers` is configurable via the `MAX_WORKERS` env var. This is what
makes a daily run of 100+ sources tractable instead of a strictly sequential
loop.

## 7. Setup Instructions

```powershell
# 1. Create and activate a virtual environment
py -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
copy .env.example .env
# edit .env as needed (USER_AGENT, REQUEST_TIMEOUT, MAX_RETRIES, MAX_WORKERS, LOG_LEVEL)

# 4. (Optional) adjust config/sources.yaml to enable/disable sources or
#    override per-source timeout/retry settings

# 5. Run the scrapers
python main.py
```

Output is written to `storage/raw/<YYYY-MM-DD>/<source>/jobs.jsonl` (one JSON
object per line, appended atomically across runs on the same day). An
example is provided at
[storage/raw/2026-08-15/remoteok/jobs.example.json](storage/raw/2026-08-15/remoteok/jobs.example.json).
The persistent dedup index lives at `storage/raw/_dedup/<source>.hashes`.

## 8. Testing

```powershell
pip install -r requirements.txt   # includes pytest, pytest-mock
python -m pytest -v
```

Test coverage includes:
- `tests/test_hashing.py` — hash determinism, normalization, input validation
- `tests/test_models.py` — `JobPosting` validation rules and auto-hashing
- `tests/test_remoteok_scraper.py` — mocked HTTP responses, invalid-entry
  skipping, and graceful failure of `run()`
- `tests/test_storage.py` — JSONL persistence layout, content, and same-day appends
- `tests/test_atomic.py` — atomic write semantics (overwrite, no leftover temp files)
- `tests/test_dedup.py` — persistent hash index load/update/filter, per-source isolation
- `tests/test_registry.py` — `@register_scraper` registration, duplicate/blank-name
  rejection, and real-source discovery
- `tests/test_runner.py` — concurrent execution, failure isolation, and
  worker-count behavior

No network calls are made in tests; HTTP responses are mocked.