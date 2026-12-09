# 12. Data acquisition: what is built, and the plan

**Status:** current, 2026-12-09. The first stage of the
[data-acquisition specification](../requirements/data-acquisition-specification.md) is built:
the acquisition foundation and a read-only E*TRADE integration
([ADR-000204](../decisions/ADR-000204-etrade-read-only-integration-and-acquisition-foundation.md),
requirements [MER-ACQ-001..013](../requirements/data-acquisition.md)). The PostgreSQL database
runs with the initial schema, and acquisition is held to a disk budget
([ADR-000205](../decisions/ADR-000205-postgresql-database-and-disk-budget.md), MER-DATA-012, MER-ACQ-014). Of the
public sources (stage 2), the three that need no account are built: CFTC Commitments of Traders,
BLS and OpenFIGI ([ADR-000206](../decisions/ADR-000206-keyless-public-sources-and-the-warehouse.md),
MER-ACQ-015..019). The last 52 weeks of the three main COT reports are loaded. After the user
accepted the BLS terms, the BLS starter set (7 series, 2017–2026) was loaded too. FRED is not built
because its terms prohibit storing its data (A-7). SEC EDGAR filings and XBRL facts
([ADR-000207](../decisions/ADR-000207-sec-edgar-company-data.md), MER-ACQ-020) were verified live once the
user had stored the SEC User-Agent (A-4) and accepted the SEC site terms: Apple and Microsoft,
6,851 filings, 58,662 facts.

## 12.1 What exists

| Part | Module | What it does |
|---|---|---|
| Settings | `meridian.platform.config` | Data directory outside the repository (`$MERIDIAN_DATA_DIR`, else `~/.local/share/meridian`); owner-only directories and atomic owner-only files |
| Secrets | `meridian.platform.secrets` | Desktop keyring (Secret Service via libsecret) with environment-variable override; nothing in files |
| Redaction | `meridian.platform.redaction` | Every secret read is masked in output, logs and errors; OAuth parameters and authorization headers are masked by pattern |
| Rate limiting | `meridian.platform.ratelimit` | One file-locked ledger per quota scope shared by all processes: spacing, windows, concurrency, 429 blocking and slow-down |
| Pause | `meridian.platform.control` | Global and per-provider pause, checked before every request |
| HTTP | `meridian.platform.http` | Retries 429 / 5xx / network failures with exponential backoff and jitter, honours `Retry-After` |
| Encryption | `meridian.platform.crypto` | AES-256-GCM envelopes and keyed hashes under a data key kept in the keyring |
| Jobs | `meridian.platform.jobs` | Opaque job ids (`acq_…`), status, counters, redacted errors; interrupted jobs recognised |
| Licences | `meridian.data.licensing` | Allowed / Prohibited / Conditional / Unknown per use; Unknown is never Allowed |
| Raw archive | `meridian.data.archive` | Content-addressed responses with a provenance manifest; idempotent; encrypted areas |
| Service | `meridian.data.service` | The one entry point for interfaces: providers, status, licences, pause, jobs, sign-in, snapshots, quotes, public-source pulls, provider keys, binding terms |
| Public sources | `meridian.data.public` | What public-source adapters share: environment `production`, the job frame, compressed raw archive, the check for terms that bind by use |
| Warehouse | `meridian.data.warehouse` | Normalized public data in PostgreSQL (migration 0003): append-only, unchanged rows skipped, revisions kept, `observed_at` and `available_at` with its basis |
| CFTC | `meridian.data.providers.cftc` | Commitments of Traders, all report types, anonymous ([README](../../src/meridian/data/providers/cftc/README.md)) |
| BLS | `meridian.data.providers.bls` | BLS time series, API v1 without a key or v2 with one ([README](../../src/meridian/data/providers/bls/README.md)) |
| OpenFIGI | `meridian.data.providers.openfigi` | Ticker to FIGI mapping, dated snapshots, no CUSIP/ISIN ([README](../../src/meridian/data/providers/openfigi/README.md)) |
| SEC EDGAR | `meridian.data.providers.sec` | Filers, filings with acceptance times, XBRL facts per filing, point-in-time reads ([README](../../src/meridian/data/providers/sec/README.md)) |
| E*TRADE | `meridian.data.providers.etrade` | OAuth 1.0a, read-only guard, session lifecycle, account snapshot, quotes ([README](../../src/meridian/data/providers/etrade/README.md)) |
| Database | `meridian.platform.database`, `meridian.platform.dbserver`, `meridian.migrations` | PostgreSQL 18 in a container on 127.0.0.1:55432; owner and application roles; Alembic migrations; `meridian db up / status / migrate / stop` |
| Disk budget | `meridian.platform.storage` | 50 GiB for the data directory and the database server, 75 GiB free-space floor; checked before acquisitions; `meridian storage` |
| Command line | `meridian.interfaces.cli` | `meridian …` commands over the service, including `cftc`, `bls`, `openfigi`, `sec`, `data summary`, `keys list / set` (hidden prompt) and `terms show / accept` |

Data directory layout:

```text
~/.local/share/meridian/                 owner-only (0700 / 0600)
├── state/ratelimit/<scope>.json         shared rate-limit ledgers
├── state/control/paused-*.json          pause flags
├── state/providers/etrade-<env>-*.json  provider health, session times, history progress
├── state/terms-accepted.json            terms the user accepted (`meridian terms accept`)
├── state/database-size.json             last measured database size
├── jobs/acq_<id>.json                   job records
├── broker/etrade/<env>/                 E*TRADE account data, encrypted, apart from market data
│   ├── manifest.jsonl                   one provenance line per archived response
│   ├── <dataset>/<aa>/<address>.json.enc
│   └── documents/snapshot-<job>.json.enc   normalized snapshot
└── archive/<provider>/production/      public data: manifest.jsonl, <dataset>/<aa>/<address>.json.gz
```

## 12.2 Departures from the Phase 0 plan

Recorded in ADR-000204 and interim until Phase 0.5:

* **Storage.** Jobs, rate-limit ledgers and the archive are files, not PostgreSQL tables, because
  the database did not exist when they were built. It runs now (ADR-000205); they move to the
  `ops` and `ingest` tables as the services that need them are built, behind the same classes.
* **Credentials.** In the desktop keyring rather than D-11's encrypted database store.
* **Dependency rules** are checked by `tests/test_architecture.py`; declaring them as
  `devsys.json` invariants needs a process-change request.

## 12.3 E*TRADE integration status

| Item | Status | Evidence |
|---|---|---|
| Sandbox consumer key | **Accepted by E*TRADE** (request token issued, 2026-12-08) | live check `meridian etrade check` |
| Production consumer key | **Rejected: `consumer_key_rejected`**, as expected while E*TRADE's approval is pending | live check `meridian etrade check --env production` |
| Sign-in | **Verified live on the sandbox** (2026-12-09: the holder signed in, session active until midnight US Eastern); renewal and sign-out tested against simulated responses | `tests/test_etrade_session.py`, evidence VER-000003 |
| Account list, balances, positions, orders, transactions | **Verified live on the sandbox** (2026-12-09, job `acq_641bc92c39fd49238ac8d90ad8b436b6`): 4 accounts listed, 3 active read, 21 positions, 12 orders (9 open), 33 transactions, 19 responses archived encrypted, 26 requests of which 7 retried. Production not yet run | `tests/test_etrade_snapshot.py`, evidence VER-000003 |
| Quotes | Implemented; shown, never archived (licence unknown) | `tests/test_etrade_snapshot.py` |
| Order placement, preview, change, cancel | **Absent by design**; refused by the guard | `tests/test_etrade_readonly.py` |
| Trading calendar | Not found in the parts of the API reference read | — |

**How the E*TRADE sandbox behaves** (observed 2026-12-09):

* It answers with fixed sample data: the same positions, orders and transactions for every
  account, dated 2012–2013, and balances that belong to an account number other than the one
  asked for. It ignores the date range of the history calls and repeats the orders page under a
  fixed marker. Meridian's validation reports all of this as warnings (out-of-window records,
  duplicate orders, invalid `dateAcquired` values such as -57600000).
* About one request in five, on every endpoint, is answered with an HTML "HTTP Status 404 – Not
  Found" server page instead of an API answer; the same request then succeeds. Meridian retries
  such pages like a 503 (MER-ACQ-003). A 404 in E*TRADE's own JSON or XML error format is an
  answer and is not retried.
* Consequently the sandbox proves the connection, signing, paging and storage, not the meaning of
  the numbers. That needs the production account.

## 12.4 Plan for the remaining stages

The specification's stage order is kept. Each stage is a separate request and is integrated only
when a live request has been made, parsed, stored and verified.

| Stage | Content | Needs from the user |
|---|---|---|
| 1 Foundation | Done in this slice (registry, rate limiter, jobs, provenance, licences, credentials) | — |
| 5 E*TRADE | Done and verified on the sandbox; production waits for E*TRADE's key approval | Sign in to production once approved |
| 2 Public sources | **Built:** CFTC COT (52 weeks loaded), BLS, OpenFIGI ([ADR-000206](../decisions/ADR-000206-keyless-public-sources-and-the-warehouse.md)), SEC EDGAR per filer ([ADR-000207](../decisions/ADR-000207-sec-edgar-company-data.md); bulk archives in stage 6). **Waiting:** BEA, FINRA, FRED/ALFRED | BLS and SEC: running (terms accepted by the user, A-4 decided); BEA and FINRA: A-3; FRED: A-7 |
| 3 Equity prices | Tiingo, Alpaca (IEX labelled as IEX) | Free accounts and keys (A-3) |
| 4 Estimates and analysts | Alpha Vantage consensus snapshots; Finnhub, FMP, Nasdaq Data Link review | Free accounts (A-3); licence review before archiving (A-5) |
| 6 Historical acquisition | Backfills under conservative budgets, coverage matrix from measured results | — (A-1, A-2 decided) |
| 7 Interfaces | REST, MCP tools and the dashboard section over `meridian.data.service` | D-10 (network exposure) |

## 12.5 Decisions that need the user

| ID | Decision | Why it is needed |
|---|---|---|
| A-1 | Approve D-01 (Python over one PostgreSQL database) and start the database | **Decided 2026-12-09: approved; the database runs** ([ADR-000205](../decisions/ADR-000205-postgresql-database-and-disk-budget.md)) |
| A-2 | Disk budget and location for the raw archive | **Decided 2026-12-09** on the user's instruction to set a reasonable size: 50 GiB for everything Meridian stores, a 75 GiB free-space floor, on the workstation's disk ([ADR-000205](../decisions/ADR-000205-postgresql-database-and-disk-budget.md)); backups wait for a second device (D-12) |
| A-3 | Create free accounts and obtain keys for BEA, Tiingo, Alpaca and Alpha Vantage, a FINRA API account, and FRED if A-7 allows; optional keys for BLS (version 2: 500 queries a day instead of 25) and OpenFIGI (10 times the rate). Store each with `meridian keys set <provider> [item]` | The specification forbids creating accounts or accepting terms on the user's behalf |
| A-4 | The contact name and e-mail address to declare in the SEC `User-Agent` | **Decided 2026-12-09:** the user stored it with `meridian keys set sec`. It is in the desktop keyring and in no file or record |
| A-5 | Review each free provider's terms before large-scale archiving (MER-GOV-003). The agent's reading for CFTC, BLS and OpenFIGI is in each licence entry (`meridian licences`); BLS's terms bind by use, so BLS runs only after `meridian terms accept bls` | Retention, model training and AI use are Unknown until reviewed |
| A-6 | Whether to keep E*TRADE quote data once its market data terms are known | Quotes are not archived while retention is Unknown |
| A-7 | FRED/ALFRED: ask the St. Louis Fed for written consent to keep a local archive, take the series from their original publishers instead (BLS now; BEA, the Treasury and the Federal Reserve Board later), or use FRED for display only | FRED's terms (fred.stlouisfed.org/legal) prohibit "storing, caching, or archiving any portion of the FRED® Services or FRED® Content" and its use to train machine-learning models ([ADR-000206](../decisions/ADR-000206-keyless-public-sources-and-the-warehouse.md)) |

## 12.6 Open questions

* E*TRADE publishes no request limit; the defaults of ADR-000204 stay until E*TRADE states one.
* Whether production E*TRADE shows the sandbox's intermittent HTML 404 pages is unknown; the retry rule covers both.
* E*TRADE's API agreement and market data agreement have not been read; every use other than
  keeping the holder's own records locally is Unknown.
