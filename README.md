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
│   ├── companies.py              # loads config/companies.yaml (company catalog)
│   ├── sources.yaml               # per-source enable flags + timeout/retry/size/weight overrides
│   └── companies.yaml              # starter company catalog for ATS/career-page collection
├── collector_manager.py         # builds company-level ATS/career-page collectors
├── scraper/
│   ├── base/                    # Reusable scraper contract (HTTP, retries, logging, run())
│   │   ├── base_scraper.py
│   │   └── registry.py           # plugin registry: @register_scraper + discover_scrapers()
│   ├── ats/                      # Reusable ATS collectors (one company per collector)
│   │   ├── base.py
│   │   ├── greenhouse.py
│   │   ├── lever.py
│   │   ├── workday.py
│   │   ├── ashby.py
│   │   └── smartrecruiters.py
│   ├── career_pages/             # Reusable direct company career-page collectors
│   │   ├── base.py
│   │   ├── generic.py
│   │   ├── workday_careers.py
│   │   ├── greenhouse_careers.py
│   │   └── lever_careers.py
│   ├── sources/                  # One file per job board - only parsing logic lives here
│   │   ├── remoteok.py
│   │   ├── remotive.py
│   │   ├── arbeitnow.py
│   │   ├── themuse.py
│   │   ├── naukri.py              # Selenium-backed browser scraper
│   │   ├── greenhouse.py          # multi-tenant: configurable board tokens
│   │   ├── lever.py                # multi-tenant: configurable company slugs
│   │   ├── wellfound.py             # scaffold, not implemented (JS-rendered, anti-bot)
│   │   └── ycombinator.py            # scaffold, not implemented (JS-rendered SPA, no public API)
│   ├── models/                    # Pydantic data contracts
│   │   └── job_posting.py
│   ├── runner.py                  # concurrent execution (ThreadPoolExecutor)
│   ├── reporting.py                # quality-score / health diagnostic reports
│   └── utils/                      # Cross-cutting concerns
│       ├── hashing.py               # SHA256 dedup hashing
│       ├── dedup.py                  # persistent cross-run dedup index
│       ├── atomic.py                  # atomic (temp-file + replace) writes
│       ├── logger.py                   # loguru configuration (text or JSON mode)
│       ├── storage.py                   # raw JSONL persistence
│       ├── validation.py                 # build_job_posting(): validate + reason codes
│       ├── url_security.py                # centralized http/https scheme allow-list
│       ├── rejected.py                     # persists rejected records with a reason
│       ├── health.py                        # per-run health record persistence
│       └── stats.py                          # StatsService: daily per-source stats
├── storage/
│   ├── raw/YYYY-MM-DD/<source>/jobs.jsonl           # source-level output (gitignored)
│   ├── raw/YYYY-MM-DD/<source>/<company>/jobs.jsonl # company-level output (gitignored)
│   ├── raw/_dedup/<source>.hashes                   # source-level hash index (gitignored)
│   ├── raw/_dedup/<source>/<company>.hashes         # company-level hash index (gitignored)
│   ├── rejected/YYYY-MM-DD/<source>/...             # invalid records + reason (gitignored)
│   ├── health/<source>/<timestamp>.json             # source-level health snapshots (gitignored)
│   ├── health/<source>/<company>/<timestamp>.json   # company-level health snapshots (gitignored)
│   ├── stats/YYYY-MM-DD/<source>.json               # source-level aggregate stats (gitignored)
│   ├── stats/YYYY-MM-DD/<source>/<company>.json     # company-level aggregate stats (gitignored)
│   ├── reports/<source>.json                         # quality-score diagnostic reports (gitignored)
│   └── logs/                                          # rotating log files (gitignored)
├── tests/                       # pytest unit + mock tests
├── main.py                      # orchestrator entry point
├── requirements.txt
├── .env.example
└── pytest.ini
```

**Why this layout:**
- `base/` defines *how* to scrape (HTTP session, retries, timeouts, size
  limits, logging, persistence, dedup, health/stats recording) once, so
  every source only implements *what* to scrape.
- `base/registry.py` decouples orchestration from source implementations:
  a source registers itself with `@register_scraper`, and `main.py` never
  needs to know the concrete list of sources — required to scale past a
  handful of job boards.
- `sources/` are thin adapters: fetch raw data, map it onto `JobPosting` via
  `self._build_job(...)`. Adding a new job board means adding one file with
  `@register_scraper`.
- `ats/` and `career_pages/` are configuration-driven company collectors.
  They subclass `BaseScraper`, so they reuse validation, dedup, health,
  stats, logging, and JSONL storage instead of duplicating infrastructure.
- `models/` is the single source of truth for the data contract, validated
  by Pydantic at the boundary (untrusted external data in, validated data out).
- `utils/` holds infrastructure concerns (hashing, dedup, atomic writes,
  logging, storage, validation, security, health/stats) that are reused by
  every source, not duplicated per-scraper.
- `config/` isolates all environment/secrets handling and per-source YAML
  overrides behind two small modules.

**Reliability model:** `BaseScraper.run()` is a template method — it fetches,
validates (routing invalid records to `storage/rejected/`), dedups against
previously-seen job hashes, times, logs, persists a source's *new* jobs, and
records health + stats — all without letting an exception from one source
escape and crash the whole batch. `scraper/runner.py` then runs every
source's `run()` concurrently via a bounded `ThreadPoolExecutor`, so one
source's slowness or failure doesn't block or take down the others.

## 1b. Multi-Source Collection Flow

```mermaid
flowchart TD
  JB[Job Boards\nRemoteOK / Remotive / Arbeitnow / The Muse] --> U[Unified Collection Platform]
  ATS[ATS Platforms\nGreenhouse / Lever / Workday / Ashby / SmartRecruiters] --> U
  CP[Company Career Pages\nGeneric / Workday Careers / Greenhouse Careers / Lever Careers] --> U
  C[config/companies.yaml] --> M[collector_manager.py]
  M --> ATS
  M --> CP
  U --> V[Validation Pipeline]
  V --> D[Deduplication]
  D --> HS[Health / Stats / Quality Reports]
  HS --> S[JSONL Storage]
```

Job-board sources still come from the plugin registry. Company-level ATS and
career-page collectors come from `config/companies.yaml` through
`collector_manager.py`. Both paths end at the same `BaseScraper.run()`
template method.

## 2. Data Model — `JobPosting`

Defined in [scraper/models/job_posting.py](scraper/models/job_posting.py) using Pydantic v2:

| Field         | Type                 | Notes                                              |
|---------------|----------------------|-----------------------------------------------------|
| `source`      | `str`                | e.g. `"remoteok"`                                    |
| `source_type` | `str`                | `"job_board"` (default), `"ats"`, or `"career_page"` |
| `company_id`  | `Optional[str]`      | set for company-level ATS/career-page collectors    |
| `title`       | `str`                | required, non-blank                                  |
| `company`     | `str`                | required, non-blank, not a placeholder (`"Unknown"`, `"N/A"`, `"None"`) |
| `location`    | `str`                | required, non-blank                                  |
| `salary`      | `Optional[str]`      | free-form (ranges/currencies vary by source)         |
| `job_url`     | `HttpUrl`            | validated URL; scheme restricted to http/https       |
| `description` | `Optional[str]`      | truncated to 20,000 characters, never rejected       |
| `skills`      | `List[str]`          | defaults to `[]`                                     |
| `posted_date` | `Optional[datetime]` |                                                       |
| `scraped_at`  | `datetime`           | defaults to UTC now                                  |
| `job_hash`    | `str`                | auto-derived SHA256, see below                       |

**Breaking change from Phase 1:** `location` is now required (was optional)
and `company` may no longer be a placeholder value. Every source scraper
supplies both, or routes the record through the validation pipeline below so
it's rejected with a clear reason instead of silently persisted with
garbage data.

## 3. Validation Pipeline & Rejected Records

Untrusted, messy source data shouldn't crash a scrape or silently corrupt
the dataset. `scraper/utils/validation.py::build_job_posting()` wraps
`JobPosting` construction, catches any `pydantic.ValidationError`, and
converts it into a short, machine-readable reason code such as
`invalid_company` or `invalid_job_url` (derived from the first failing
field). Every source calls `self._build_job(**fields)` (defined on
`BaseScraper`) instead of constructing `JobPosting` directly:

```python
def _parse_job(self, entry):
    return self._build_job(
        source=self.name, title=..., company=..., location=..., job_url=...,
    )
```

If validation fails, the raw record and its reason are appended to
`self._rejected_records` and, at the end of `run()`, persisted via
`scraper/utils/rejected.py::save_rejected_records()` to:

```
storage/rejected/YYYY-MM-DD/<source>/rejected.jsonl
```

Each line is `{"reason": "invalid_company", "record": {...original fields...}}`.
Nothing is ever silently dropped — every rejection is inspectable after the
fact. This also fixes a real bug found during the architecture review:
RemoteOK entries missing both `url` and `slug` used to get a fabricated URL
(`"https://remoteok.com"`), which caused silent hash collisions across
unrelated postings; such entries are now rejected with reason
`missing_job_url` instead.

## 4. Deduplication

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

## 5. Reliability

- **Retries + exponential backoff**: `BaseScraper._request()` wraps
  `requests` calls with `tenacity` (`stop_after_attempt(MAX_RETRIES)`,
  `wait_exponential`), retrying only on `requests.exceptions.RequestException`.
  `MAX_RETRIES`/`REQUEST_TIMEOUT` can be overridden per-source via
  `config/sources.yaml`.
- **Timeouts**: every request uses `REQUEST_TIMEOUT` (or its per-source override).
- **Response size limits**: `BaseScraper._request()` streams the response and
  checks the `Content-Length` header against `MAX_RESPONSE_BYTES` (global
  default, overridable per-source). Oversized responses raise
  `ResponseTooLargeError` immediately (closing the connection) instead of
  buffering an unbounded payload into memory. This is deliberately **not**
  retried — retrying the same URL won't shrink the payload — and is logged
  as a scraper failure like any other.
- **Graceful failure**: `BaseScraper.run()` catches all exceptions from
  `fetch_jobs()` and from persistence, logs them with full context, and
  returns an empty list instead of raising — one source failing never stops
  the others. `scraper/runner.py` adds a second layer of isolation around
  concurrent execution so a crashing task can't take down the thread pool.
  Health and stats recording (below) are themselves wrapped in try/except so
  a bug in observability code can never crash a scrape.
- **Atomic writes**: the JSONL output, dedup hash index, rejected-record
  log, health records, and stats snapshots are all written via
  `scraper/utils/atomic.py` (temp file + `os.replace`), so a crash mid-write
  never leaves a corrupted/partial file behind.
- **Logging**: structured `loguru` logs (console + rotating file at
  `storage/logs/scraper.log`) for: scraper started, completed, jobs found,
  dedup results, failures, and elapsed execution time. Failures use
  `logger.opt(exception=True)` so the full stack trace is preserved, not
  just the exception's string representation. Set `LOG_JSON=true` to switch
  both sinks to structured JSON output (`serialize=True`), suitable for log
  aggregation pipelines.

## 6. Health Monitoring

Every `run()` — success or failure — writes a `HealthRecord` (see
`scraper/utils/health.py`) to:

```
storage/health/<source>/<YYYYMMDDTHHMMSSZ>.json
storage/health/<source>/<company>/<YYYYMMDDTHHMMSSZ>.json
```

containing `status`, `jobs_found`, `new_jobs`, `duplicates`,
`validation_failures`, `duration_seconds`, `timestamp`, `source_type`,
optional `company`, and `error` (on failure). One file per run means a full
history accumulates over time, which powers the diagnostic reports below.

## 7. Statistics Engine

`scraper/utils/stats.py::StatsService` records one aggregate `ScraperStats`
snapshot per source per day to:

```
storage/stats/YYYY-MM-DD/<source>.json
storage/stats/YYYY-MM-DD/<source>/<company>.json
```

`StatsService(root=...)` exposes `record(stats, run_date=None)` and
`load(source, run_date)`, and is reusable outside of `BaseScraper.run()` —
e.g. from a future dashboard or CLI report command — since it's a plain
class, not tied to the scraping loop.

For company-level collectors, pass `company` to `load()`:

```python
StatsService().load("greenhouse", run_date, company="databricks")
```

## 8. Quality-Score Reports

`scraper/reporting.py` turns a source's historical health records into a
single diagnostic report:

```python
from scraper.reporting import generate_report, save_report

report = generate_report("remoteok")
# {"source": "remoteok", "last_success": "...", "success_rate": "95%",
#  "records_collected": 1234, "validation_failures": 12, "health": "healthy"}
```

`health` is classified as `healthy` (success rate ≥ 90%), `degraded`
(≥ 50%), `unhealthy` (below 50%), or `unknown` (no history yet).
`save_report()` persists it to `storage/reports/<source>.json`, and
`generate_all_reports(sources)` batches this across every source — useful
for a daily "which sources are failing" digest once you have 10+ sources
running unattended.

Company reports reuse the same health history:

```python
from scraper.reporting import generate_company_report, save_company_report

report = generate_company_report("microsoft", "workday", "ats")
save_company_report("microsoft", "workday", "ats")
```

Saved company reports live under `storage/reports/companies/<company>.json`.

## 9. Security

- `USER_AGENT`, `REQUEST_TIMEOUT`, `MAX_RETRIES`, `MAX_WORKERS`,
  `MAX_RESPONSE_BYTES`, and `LOG_JSON` are all configurable via environment
  variables / `.env` (see [.env.example](.env.example)) — nothing is hardcoded.
- Naukri runs through Selenium/Chrome instead of browser cookies or committed
  session headers. Chrome/Chromium must be available on the machine running
  the scraper.
- `MAX_RESPONSE_BYTES` bounds how large a single HTTP response is allowed to
  be, protecting against memory-exhaustion from a malicious or misbehaving
  endpoint.
- No secrets are committed; `.env` is gitignored.
- Pydantic validates every field at the parsing boundary (blank titles,
  malformed URLs, placeholder companies, etc. are rejected before they reach
  storage).
- **URL scheme allow-listing**: `scraper/utils/url_security.py` centralizes
  the rule that only `http`/`https` URLs are acceptable. It's enforced both
  by Pydantic's `HttpUrl` type and by an explicit `job_url` field validator
  on `JobPosting`, so `file://`, `ftp://`, `mailto:`, and `javascript:` URLs
  are rejected with a clear `invalid_job_url` reason rather than silently
  stored or followed — a defense against SSRF-style payloads sneaking
  through source data.
- `config/sources.yaml` is parsed with `yaml.safe_load` (no arbitrary object
  deserialization) and validated through a Pydantic model before use.

## 10. Sources

| Source       | Status          | Mechanism                                                                     |
|--------------|-----------------|--------------------------------------------------------------------------------|
| RemoteOK     | Implemented     | Public JSON API (`https://remoteok.com/api`)                                   |
| Remotive     | Implemented     | Public JSON API (`https://remotive.com/api/remote-jobs`)                        |
| Arbeitnow    | Implemented     | Public JSON API (`https://www.arbeitnow.com/api/job-board-api`)                 |
| The Muse     | Implemented     | Public JSON API (`https://www.themuse.com/api/public/jobs`)                     |
| Naukri       | Implemented     | Selenium-backed browser scraper over Naukri search result pages; requires Chrome/Chromium locally |
| Greenhouse   | Implemented     | Multi-tenant: per-company public board API (`boards-api.greenhouse.io`), configurable list of board tokens (defaults: gitlab, stripe, airbnb) |
| Lever        | Implemented     | Multi-tenant: per-company public postings API (`api.lever.co`), configurable list of company slugs; disabled by default until slugs are configured |
| Wellfound    | Scaffolded only | Requires JS rendering + has anti-bot protections; left as an extension point for a future Playwright-based implementation |
| Y Combinator | Scaffolded only | JS-rendered SPA (workatastartup.com) with no stable public API; deliberately not implemented rather than guessing at an undocumented endpoint |

LinkedIn is intentionally **not** scraped, per platform ToS.

Greenhouse and Lever don't expose a single aggregated feed — each company
hosts its own board — so both scrapers accept an optional list of board
tokens / company slugs in their constructor and iterate over them, catching
and logging per-company failures individually so one bad token never aborts
the whole source.

## 10b. ATS Architecture

`scraper/ats/base.py::BaseATSCollector` represents one company on one ATS.
It provides the same `fetch_jobs()` contract as job boards, but splits work
into provider-specific hooks:

```python
class BaseATSCollector(BaseScraper):
    source_type = "ats"
    def fetch_raw_jobs(self) -> list[dict]: ...
    def normalize_job(self, raw_job: dict) -> JobPosting | None: ...
```

Implemented providers:
- `greenhouse` — paginated public board API; configured with `board_token`
- `lever` — public postings API; configured with `company_slug`
- `workday` — generic, config-driven; requires a verified `api_url`
- `ashby` — public posting API; configured with `organization`
- `smartrecruiters` — paginated public API; configured with `company_identifier`

Adding a new ATS provider usually means adding `scraper/ats/<provider>.py`,
subclassing `BaseATSCollector`, and registering it in `collector_manager.py`'s
`ATS_COLLECTORS` map.

## 10c. Career Page Architecture

`scraper/career_pages/base.py::BaseCareerPageCollector` is the equivalent
base for direct company careers pages. `GenericCareerPageCollector` supports
configuration-driven JSON endpoints and a conservative static HTML fallback
that extracts likely job-detail links from ordinary career pages. JS-rendered
pages still need a dedicated Playwright-based strategy when the page pattern
is known and testable.

Career-page strategies live in `collector_manager.py`'s
`CAREER_PAGE_COLLECTORS` map. Existing adapters are:
- `generic`
- `workday`
- `greenhouse`
- `lever`

## 10d. Company Onboarding

Most new companies should require only `config/companies.yaml`:

```yaml
companies:
  databricks:
    enabled: true
    source_type: ats
    ats: greenhouse
    display_name: Databricks
    ats_config:
      board_token: databricks
```

For a direct careers JSON endpoint:

```yaml
companies:
  phonepe:
    enabled: true
    source_type: career_page
    career_page: generic
    display_name: PhonePe
    careers_url: https://example.com/jobs.json
    career_page_config:
      jobs_key: jobs
```

For a static HTML page, the generic collector can also extract links that
look like job postings:

```yaml
companies:
  exampleco:
    enabled: true
    source_type: career_page
    career_page: generic
    display_name: ExampleCo
    careers_url: https://example.com/careers
    career_page_config:
      job_link_keywords: [job, opening, role, position]
      excluded_link_keywords: [privacy, terms, benefits, culture]
      default_location: Not specified
      max_html_links: 250
```

The starter catalog includes product companies, Indian product companies,
and consulting/services companies. Entries are currently enabled, but many
provider identifiers and career-page endpoints are still assumptions; if a
company returns no jobs, verify its `ats_config` or `careers_url` first.

## 11. Plugin Registry & Concurrency

Sources are no longer hardcoded into `main.py`. Each source registers itself:

```python
@register_scraper
class RemoteOKScraper(BaseScraper):
    name = "remoteok"
    ...
```

`main.py` calls `discover_scrapers()` (imports every module under
`scraper/sources/`, which triggers their `@register_scraper` calls), applies
enable/disable + per-source overrides from `config/sources.yaml`, appends
enabled company collectors from `collector_manager.py`, and runs everything
concurrently via `scraper/runner.py`:

```python
run_scrapers_concurrently(scrapers, max_workers=settings.max_workers)
```

`max_workers` is configurable via the `MAX_WORKERS` env var. This is what
makes a daily run of 100+ sources tractable instead of a strictly sequential
loop.

## 12. Per-Source Configuration Schema

`config/sources.yaml` is keyed by source name (a dict, not a list) so each
source has a single, unambiguous entry:

```yaml
sources:
  remoteok:
    enabled: true
    request_timeout: 20            # optional, overrides REQUEST_TIMEOUT
    max_retries: 3                  # optional, overrides MAX_RETRIES
    max_response_bytes: 20971520     # optional, overrides MAX_RESPONSE_BYTES
  greenhouse:
    enabled: true
    concurrency_weight: 2             # optional, higher = scheduled first
    board_tokens: [gitlab, stripe, airbnb]
  naukri:
    enabled: true
    keyword: developer
    pages: 1
    results_per_page: 20
    headless: true
  lever:
    enabled: false                    # enable after adding real Lever slugs
    company_slugs: []
```

`concurrency_weight` is a best-effort scheduling hint: `main.py` sorts the
scraper list in descending weight order before submitting them to the
thread pool, so heavier/slower sources (e.g. multi-tenant ones fetching
several boards) start first rather than being queued behind many small ones.

**Migration note (breaking change):** the previous schema was a list of
objects with a `name` field:

```yaml
# OLD (no longer supported)
sources:
  - name: remoteok
    enabled: true
```

If you have a customized `config/sources.yaml`, convert each list entry to a
dict entry keyed by its `name` value, dropping the `name` field itself:

```yaml
# NEW
sources:
  remoteok:
    enabled: true
```

## 13. Setup Instructions

```powershell
# 1. Create and activate a virtual environment
py -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
copy .env.example .env
# edit .env as needed (USER_AGENT, REQUEST_TIMEOUT, MAX_RETRIES, MAX_WORKERS,
# MAX_RESPONSE_BYTES, LOG_LEVEL, LOG_JSON)
# Naukri uses Selenium/Chrome; no Naukri cookie is required.

# 4. (Optional) adjust config/sources.yaml to enable/disable sources or
#    override per-source timeout/retry/response-size/scheduling settings

# 4b. (Optional) adjust config/companies.yaml to enable company ATS or
#     direct career-page collection after verifying provider identifiers

# 5. Run the scrapers
python main.py
```

Output is written to `storage/raw/<YYYY-MM-DD>/<source>/jobs.jsonl` (one JSON
object per line, appended atomically across runs on the same day). Company
collectors write to `storage/raw/<YYYY-MM-DD>/<source>/<company>/jobs.jsonl`.
The persistent dedup index lives under `storage/raw/_dedup/`.
Rejected records, health snapshots, daily stats, and quality-score reports
live under `storage/rejected/`, `storage/health/`, `storage/stats/`, and
`storage/reports/` respectively.

## 14. Testing

```powershell
pip install -r requirements.txt   # includes pytest, pytest-mock, pytest-cov
python -m pytest -v

# with coverage
python -m pytest --cov=scraper --cov=config --cov=main --cov-report=term-missing
```

Test coverage (90%+ overall target) includes:
- `tests/test_hashing.py` — hash determinism, normalization, input validation
- `tests/test_models.py` — `JobPosting` validation rules and auto-hashing
- `tests/test_validation.py` — `build_job_posting()` success/failure paths and reason codes
- `tests/test_url_security.py` — allowed vs. disallowed URL schemes
- `tests/test_response_size_limit.py` — `MAX_RESPONSE_BYTES` enforcement in `_request()`
- `tests/test_rejected.py` — rejected-record JSONL persistence and appends
- `tests/test_health.py` — health record persistence, one file per run
- `tests/test_stats.py` — `StatsService` record/load round-trip
- `tests/test_reporting.py` — quality-score classification (healthy/degraded/unhealthy/unknown)
- `tests/test_base_scraper_run.py` — full `run()` lifecycle: health/stats writes,
  dedup across runs, rejected-record persistence, and graceful failure handling
- `tests/test_remoteok_scraper.py`, `tests/test_remotive_scraper.py`,
  `tests/test_arbeitnow.py`, `tests/test_themuse.py`, `tests/test_naukri_scraper.py` — mocked HTTP/browser responses,
  invalid-entry rejection, and graceful failure of `run()`
- `tests/test_greenhouse.py`, `tests/test_lever.py` — multi-tenant merging and
  per-company failure isolation
- `tests/test_storage.py` — JSONL persistence layout, content, and same-day appends
- `tests/test_atomic.py` — atomic write semantics (overwrite, no leftover temp files)
- `tests/test_dedup.py` — persistent hash index load/update/filter, per-source isolation
- `tests/test_registry.py` — `@register_scraper` registration, duplicate/blank-name
  rejection, and real-source discovery
- `tests/test_runner.py` — concurrent execution, failure isolation, and worker-count behavior
- `tests/test_source_config.py` — dict-keyed YAML schema parsing and enable/disable filtering
- `tests/test_companies_config.py` — company catalog parsing, validation, and enable filtering
- `tests/test_collector_manager.py` — company routing to ATS vs. career-page collectors
- `tests/test_ats_collectors.py` — Greenhouse, Lever, Workday, Ashby, and SmartRecruiters collectors
- `tests/test_career_page_collectors.py` — generic career-page JSON endpoint normalization
- `tests/test_company_observability.py` — company health, stats, and quality reports
- `tests/test_main.py` — `build_scrapers()` override application and weight-based ordering

No network calls are made in tests; HTTP responses are mocked.
