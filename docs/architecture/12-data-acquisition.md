# 12. Data acquisition: what is built, and the plan

**Status:** current, 2026-12-09. The first stage of the
[data-acquisition specification](../requirements/data-acquisition-specification.md) is built:
the acquisition foundation and a read-only E*TRADE integration
([ADR-000204](../decisions/ADR-000204-etrade-read-only-integration-and-acquisition-foundation.md),
requirements [MER-ACQ-001..013](../requirements/data-acquisition.md)). The PostgreSQL database
runs with the initial schema, and acquisition is held to a disk budget
([ADR-000205](../decisions/ADR-000205-postgresql-database-and-disk-budget.md), MER-DATA-012, MER-ACQ-014). No other source is integrated yet, and no
historical data has been acquired.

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
| Service | `meridian.data.service` | The one entry point for interfaces: providers, status, licences, pause, jobs, sign-in, snapshots, quotes |
| E*TRADE | `meridian.data.providers.etrade` | OAuth 1.0a, read-only guard, session lifecycle, account snapshot, quotes ([README](../../src/meridian/data/providers/etrade/README.md)) |
| Database | `meridian.platform.database`, `meridian.platform.dbserver`, `meridian.migrations` | PostgreSQL 18 in a container on 127.0.0.1:55432; owner and application roles; Alembic migrations; `meridian db up / status / migrate / stop` |
| Disk budget | `meridian.platform.storage` | 50 GiB for the data directory and the database server, 75 GiB free-space floor; checked before acquisitions; `meridian storage` |
| Command line | `meridian.interfaces.cli` | `meridian …` commands over the service |

Data directory layout:

```text
~/.local/share/meridian/                 owner-only (0700 / 0600)
├── state/ratelimit/<scope>.json         shared rate-limit ledgers
├── state/control/paused-*.json          pause flags
├── state/providers/etrade-<env>-*.json  provider health, session times, history progress
├── jobs/acq_<id>.json                   job records
├── broker/etrade/<env>/                 E*TRADE account data, encrypted, apart from market data
│   ├── manifest.jsonl                   one provenance line per archived response
│   ├── <dataset>/<aa>/<address>.json.enc
│   └── documents/snapshot-<job>.json.enc   normalized snapshot
└── archive/<provider>/<env>/            market and reference data (none yet)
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
| 2 Public sources | SEC EDGAR (bulk archives first), FRED/ALFRED, BLS, BEA, FINRA, OpenFIGI, CFTC | Decisions A-3, A-4 below (A-1, A-2 decided) |
| 3 Equity prices | Tiingo, Alpaca (IEX labelled as IEX) | Free accounts and keys (A-3) |
| 4 Estimates and analysts | Alpha Vantage consensus snapshots; Finnhub, FMP, Nasdaq Data Link review | Free accounts (A-3); licence review before archiving (A-5) |
| 6 Historical acquisition | Backfills under conservative budgets, coverage matrix from measured results | — (A-1, A-2 decided) |
| 7 Interfaces | REST, MCP tools and the dashboard section over `meridian.data.service` | D-10 (network exposure) |

## 12.5 Decisions that need the user

| ID | Decision | Why it is needed |
|---|---|---|
| A-1 | Approve D-01 (Python over one PostgreSQL database) and start the database | **Decided 2026-12-09: approved; the database runs** ([ADR-000205](../decisions/ADR-000205-postgresql-database-and-disk-budget.md)) |
| A-2 | Disk budget and location for the raw archive | **Decided 2026-12-09** on the user's instruction to set a reasonable size: 50 GiB for everything Meridian stores, a 75 GiB free-space floor, on the workstation's disk ([ADR-000205](../decisions/ADR-000205-postgresql-database-and-disk-budget.md)); backups wait for a second device (D-12) |
| A-3 | Create free accounts and obtain keys for FRED, BLS, BEA, OpenFIGI, Tiingo, Alpaca and Alpha Vantage | The specification forbids creating accounts or accepting terms on the user's behalf |
| A-4 | The contact name and e-mail address to declare in the SEC `User-Agent` | SEC's access policy asks automated clients to identify themselves; this sends personal data to the SEC |
| A-5 | Review each free provider's terms before large-scale archiving (MER-GOV-003) | Retention, model training and AI use are Unknown until reviewed |
| A-6 | Whether to keep E*TRADE quote data once its market data terms are known | Quotes are not archived while retention is Unknown |

## 12.6 Open questions

* E*TRADE publishes no request limit; the defaults of ADR-000204 stay until E*TRADE states one.
* Whether production E*TRADE shows the sandbox's intermittent HTML 404 pages is unknown; the retry rule covers both.
* E*TRADE's API agreement and market data agreement have not been read; every use other than
  keeping the holder's own records locally is Unknown.
