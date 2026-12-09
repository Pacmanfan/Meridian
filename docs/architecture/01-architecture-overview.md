# 1. Architecture Overview

**Status:** PROPOSED — awaiting user review (REQ-CHAT-20261208-001, WORK-000001)
**Covers specification section 45 items:** 1 (executive summary), 2 (technology stack), 3 (component diagram), 4 (application data flow), 23 (repository layout)
**Requirements:** MER-GOV-005, MER-ARCH-001..007 ([platform.md](../requirements/platform.md))

Nothing described here is implemented. Version numbers were read from the package indexes on
2026-12-08.

## 1.1 Executive summary

Meridian is proposed as **one Python application over one PostgreSQL database**, running on the
user's workstation, started as two kinds of process from the same code:

* a **server** process that answers the web application, the REST API and the MCP endpoint;
* one or more **worker** processes that run jobs, deliver domain events and fire schedules.

Six design decisions carry the rest of the proposal:

1. **One service layer, four thin interfaces.** Every capability is a typed application-service
   operation. The REST router, the MCP tool, the SDK method and the web screen for that capability
   are generated from, or are thin wrappers over, the same operation and the same Pydantic
   contract. The permission check, the audit record and the financial calculation happen inside
   the service, so no interface can skip or duplicate them (MER-ARCH-001).
2. **An append-only event store with two time axes.** Information events are never updated. Each
   carries event, publication and observation time, plus an *availability time* derived by a
   versioned rule. A separate system-time axis records when Meridian stored each row. Research
   reads the store only through an as-of accessor that takes both times, which is what makes
   look-ahead structurally hard and experiments reproducible ([2. Data architecture](02-data-architecture.md)).
3. **PostgreSQL is the system of record; Parquet is the analytical copy.** PostgreSQL holds
   everything that must be transactional or audited. Research runs on immutable, hashed Parquet
   snapshots cut from it. Jobs and the event bus also live in PostgreSQL, so there is no second
   stateful service to run, back up or reconcile.
4. **AI is a client of the services, never a source of numbers.** Agents — whether an external
   assistant over MCP or an internal agent through the AI Gateway — hold a principal with explicit
   permission levels and reach the platform only through service operations. Text retrieved from
   providers is passed to models as labelled data, and consequential operations require an
   approval the model cannot give itself ([5. AI architecture](05-ai-architecture.md)).
5. **Trading is a pipeline of independent authorities.** Proposal, portfolio evaluation, risk
   validation, approval and submission are separate services with their own records. The risk
   engine and the kill switch have no dependency on any AI component. Paper and live differ only
   in the broker adapter ([8. Trading and risk](08-trading-and-risk.md)).
6. **Build only what the current phase needs.** Tables, packages and services for prediction,
   strategies, portfolio and trading are designed here and created in their phase. The initial
   schema covers Phases 0.5 to 2 only.

The largest feasibility risk is not technical. It is the data and its licences. The research
found that rating and price-target events can be bought at low cost only from about 2012, that a
point-in-time history of consensus estimates cannot be bought at low cost at all, and that most
licences end the right to keep the data when the subscription ends. This is assessed in
[3. Data providers](03-data-providers.md); it determines how much of the research programme can
start from history and how much must wait for data Meridian collects itself.

## 1.2 Development environment inspected

Phase 0 asks for the environment to be inspected. Findings on the target workstation (2026-12-08):

| Item | Finding | Consequence |
|---|---|---|
| OS | Ubuntu 24.04.5 LTS, Linux 7.0 | Supported target; no portability work needed now |
| CPU / RAM | Intel Core Ultra 7 255H, 16 logical cores; 30 GiB RAM | Ample for daily-bar research; worker pool sized to cores |
| GPU | NVIDIA RTX 5070 Laptop, 8 GiB VRAM | Limits local models to small quantized ones ([5.4](05-ai-architecture.md)) |
| Disk | 1.8 TB NVMe, **141 GB free (92 % used)** | The binding constraint: fine for daily data and events, not for tick or full minute history ([2.9](02-data-architecture.md)) |
| Python | 3.12.3 system interpreter | Project pins its own interpreter through the dependency manager |
| Containers | Docker 29.7 with Compose v5.5; eight unrelated containers running | PostgreSQL can run in Compose; Meridian must not collide with existing ports |
| Databases | No PostgreSQL or Redis installed natively | PostgreSQL comes from a container image |
| Node.js | 22.23 / npm 10.9 | Sufficient to build the web application |
| Ports in use | 8080, 8081, 8090, 8100, 8181, 8200, 8765, 9999, 11434 and others | Default listen address proposed as `127.0.0.1:8750` |
| Local model server | A service is listening on 11434, the default port of a common local model server | A local model endpoint may already be available; to confirm with the user |
| Repository | Development-control system installed (`AGENTS.md`); no application code | Application code goes under `src/`; `scripts/`, `tools/`, `docs/`, `tmp/`, `build/` are taken |

## 1.3 Technology stack

The specification's proposed stack is sound and is adopted with the changes marked **Change**.
Each change removes or defers something; nothing is added that a current phase does not use.

### Backend

| Area | Recommendation | Versus specification | Why |
|---|---|---|---|
| Language | Python 3.12 or 3.13, pinned in the project | Same | Current NumPy and SciPy require ≥ 3.12; the workstation has 3.12.3 |
| Dependencies and builds | `uv` 0.13 with a committed lock file | Specifies "dependency management, reproducible builds" | One tool for interpreter, virtual environment and lock; exact, hash-pinned installs |
| Web framework | FastAPI 0.166, Uvicorn | Same | Typed request/response contracts and OpenAPI output feed the SDK and the web client |
| Contracts | Pydantic 2.14 | Same | One schema definition serves REST, MCP tool schemas and the SDK |
| Database access | SQLAlchemy 2.1 (typed Core and ORM), psycopg 3.3 | Same | ORM for entity work; bulk loads bypass it and use `COPY` through psycopg |
| Migrations | Alembic 1.20 | Same | Hand-reviewed migrations; partitions and triggers are plain SQL inside them |
| Concurrency | Async request handling; synchronous, process-based computation | "Async where appropriate" | Statistical work is CPU-bound; running it in worker processes keeps the server responsive and the numerical code simple |
| Configuration | `pydantic-settings`: one TOML file plus environment overrides | Same | Typed, validated at start; secrets are never in the file ([8.7](08-trading-and-risk.md)) |
| Logging | `structlog`, JSON lines with request, job and principal identifiers | Same | Machine-readable and correlatable with audit records |
| Quality | `ruff` (lint and format), `mypy` strict on service and domain code, `pytest`, `hypothesis` | Same | Property-based tests suit the point-in-time invariants ([10.3](10-roadmap-and-testing.md)) |

### Quantitative engine

| Area | Recommendation | Versus specification | Why |
|---|---|---|---|
| Arrays, statistics | NumPy 2.5, SciPy 1.18, statsmodels 0.15 | Same | Standard, audited implementations of the tests an event study needs |
| Data frames | Polars 2.2 as the working engine; Arrow/Parquet through `pyarrow` | Same | Lazy, multi-threaded, Parquet-native, strict typing; has the as-of join the research layer is built on |
| pandas | Only at library boundaries that require it | Same ("where useful") | Avoids two data-frame idioms in domain code |
| Classical models | scikit-learn 1.9 | Same | Logistic and linear baselines, calibration tools, histogram gradient boosting |
| Gradient boosting | **Change:** defer XGBoost and LightGBM; add **one** of them in Phase 3 only if scikit-learn's histogram gradient boosting is shown to be insufficient | Lists both | Two more compiled dependencies before any model exists is speculative; the specification itself asks for transparent models first |
| Trading calendars | `exchange_calendars` 4.13 | "Specialized libraries where justified" | Sessions, holidays and early closes are needed to count trading-day horizons correctly |

### Storage

| Area | Recommendation | Versus specification | Why |
|---|---|---|---|
| Database | PostgreSQL 18 (18.7 current; 19.0 was released 2026-11-19 and is adopted after it has had maintenance releases) | Same | System of record |
| Time series | **Change:** native declarative partitioning; **no TimescaleDB** | "Evaluate TimescaleDB versus native partitioning" | See 1.4 |
| Analytical store | Parquet files, zstd-compressed, written as immutable hashed snapshots | Same | Columnar scans for research; snapshots give reproducibility |
| Raw source records | Immutable, content-addressed files on the local filesystem, indexed in PostgreSQL | "Local filesystem or compatible object storage" | Keeps original payloads without bloating the database; the path scheme is object-store compatible |
| Queue, events, cache | **Change:** **no Redis.** Job queue and event outbox are PostgreSQL tables | "Redis only where it provides a meaningful benefit" | See 1.4 |
| Vector search | Not adopted now; `pgvector` when semantic retrieval is first needed | "May be introduced" | Structured research records come first (MER-RES-011) |

### Frontend

| Area | Recommendation | Versus specification | Why |
|---|---|---|---|
| Framework | React 19, TypeScript 7, Vite 8; a single-page application built to static files and served by the server process | Same | No Node.js at run time; one origin, so no cross-origin configuration |
| API client | Types generated from the OpenAPI document (`openapi-typescript`) and TanStack Query | — | The web client cannot drift from the service contracts |
| Components | Mantine 9 | "A suitable component framework" | Complete, accessible, themeable set; avoids assembling a kit from parts |
| Tables | TanStack Table 9 with virtualized rows | — | Large filterable result sets without a commercial grid licence |
| Charts | Plotly.js 4 for statistical charts; Lightweight Charts 5 for price charts with event markers | "Plotly or equivalent" | Plotly covers distributions, heat maps and calibration plots; a dedicated financial chart is faster and clearer for candlesticks with thousands of bars |
| Workspaces | `dockview` 8 for dockable, saveable panel layouts | "Responsive dashboard layouts" | Research sessions need several linked panels; layouts are stored per user |

Detail in [9. Web application](09-web-application.md). The component and chart libraries are a
matter of taste as much as engineering and are listed for approval
([decision D-09](11-risks-and-decisions.md)).

### 1.4 The three stack questions the specification asks

**TimescaleDB or native partitioning — native partitioning.** Daily bars for every US listing
since 1998, delisted names included, are on the order of 55 to 75 million rows, and the discrete
analyst events a few million ([2.9](02-data-architecture.md)). PostgreSQL handles that with yearly
range partitions and ordinary indexes. Scans that touch whole histories run on Parquet, not on the
database, so TimescaleDB's compression and continuous aggregates would speed up a path the design
does not use. Against that it adds an extension that must match the PostgreSQL major version at
every upgrade and a separate licence for its advanced features. If intraday bars are acquired
later they go to Parquet only, which keeps this conclusion valid.

**Redis — not now.** Its usual roles here would be job broker, event transport and cache. A
PostgreSQL job table claimed with `FOR UPDATE SKIP LOCKED` gives transactional enqueueing — a job
or event is committed with the data change that caused it, or not at all — which a separate
broker cannot give. Throughput needs are tens of jobs per minute. Redis becomes justified only if
streaming market data needs a sub-millisecond fan-out, which is Phase 4 at the earliest.

**Docker Compose — for PostgreSQL only, by default.** The application runs natively from the
`uv` environment: faster iteration, direct access to data directories and to a local GPU model
server, simpler debugging. Compose runs PostgreSQL bound to `127.0.0.1` with a named volume. A
full-stack Compose profile can be added when the application is stable. (Running since
2026-12-09: `deploy/compose.yaml`, port 55432, [ADR-000205](../decisions/ADR-000205-postgresql-database-and-disk-budget.md).)

## 1.5 System component diagram

```mermaid
flowchart TB
  subgraph L1["Layer 1 - interfaces: no financial logic"]
    WEB["Web application"]
    REST["REST API /api/v1"]
    MCP["MCP server: tools, resources, prompts"]
    SDK["Python SDK"]
  end

  subgraph L2["Layer 2 - application services: one implementation of every capability"]
    SEC["Access control and audit"]
    ACQ["Data acquisition"]
    SM["Security master"]
    RES["Research"]
    PRED["Prediction - Phase 3"]
    STRAT["Strategy - Phase 3"]
    PORT["Portfolio and risk - Phase 5"]
    TRADE["Orders, ledger, reconciliation - Phase 5"]
    REP["Reporting"]
  end

  subgraph L3["Layer 3 - intelligence and orchestration"]
    GW["AI Gateway"]
    AGENTS["Agent runner"]
    AUTO["Automation engine and scheduler"]
    BUS["Event bus: transactional outbox"]
    JOBS["Job queue and workers"]
  end

  subgraph L4["Layer 4 - data infrastructure"]
    PG[("PostgreSQL: system of record")]
    RAW[("Raw archive: immutable source files")]
    LAKE[("Parquet: snapshots, results, models")]
  end

  subgraph L5["Layer 5 - external providers, each behind an adapter"]
    MD["Market data vendors"]
    AD["Analyst data vendors"]
    LLM["Local and hosted AI models"]
    BRK["Brokers"]
    NOTE["Notification channels"]
  end

  EXT["External AI clients"] --> MCP
  USER["User in a browser"] --> WEB
  CODE["User scripts and notebooks"] --> SDK
  WEB --> REST
  SDK --> REST
  REST --> SEC
  MCP --> SEC
  SEC --> ACQ & SM & RES & PRED & STRAT & PORT & TRADE & REP
  AGENTS --> GW
  AGENTS --> SEC
  AUTO --> JOBS
  BUS --> AUTO
  JOBS --> ACQ & RES & PRED & STRAT
  ACQ --> MD & AD
  ACQ --> RAW
  GW --> LLM
  TRADE --> BRK
  AUTO --> NOTE
  ACQ & SM & RES & PRED & STRAT & PORT & TRADE --> PG
  RES & PRED & STRAT --> LAKE
  PG --> BUS
```

How to read it:

* Every arrow from Layer 1 passes through **access control and audit**. This is a decorator
  around each service operation, not a network hop, so in-process callers (workers, agents, the
  SDK in local mode) pass through it too.
* The **agent runner** is in Layer 3 but calls services as an ordinary authenticated principal.
  It has no private route to the database.
* **Layer 5** components are reached only through adapters. The adapter interfaces for market
  data, live market data and brokers are separate (MER-ARCH-004).

## 1.6 Application data flow

```mermaid
flowchart LR
  P["Provider API or file"] -->|"adapter fetch"| RAWF["Raw object: bytes, hash, request, observed-at"]
  RAWF -->|"normalizer, versioned"| NORM["Normalized candidate records"]
  NORM -->|"validation rules"| Q{"Valid?"}
  Q -->|"no"| QUAR["Quarantine and data-quality finding"]
  Q -->|"yes"| STORE["Append-only store: events, bars, reference intervals"]
  STORE -->|"same transaction"| OUT["Event outbox"]
  OUT --> DISP["Dispatcher: at-least-once delivery"]
  DISP --> WF["Automation workflows"]
  DISP --> UI["Live updates to the web application"]
  STORE -->|"snapshot cut at market time T and system time S"| SNAP["Parquet dataset snapshot plus manifest hash"]
  SNAP --> ENG["Research engine: event studies, backtests, models"]
  ENG --> EXP["Experiment record: spec, code version, snapshot, results"]
  EXP --> IF["Web, REST, MCP, SDK"]
  IF -->|"AI interprets results; numbers come from the experiment record"| AIR["Reports and recommendations"]
```

Four properties of this flow are the ones the rest of the design protects:

1. **Nothing is normalized without its raw object.** The bytes received, their hash, the request
   that produced them and the receipt time are stored first; every normalized row points back.
2. **The store is append-only.** A provider correction, a retraction and a re-normalization after
   a parser fix are all new rows that point at the row they replace.
3. **An event and the data change that caused it commit together.** The outbox row is written in
   the same transaction, so a consumer never sees an event for data that is not there, and no
   committed change goes unannounced.
4. **Research never reads live tables directly.** It reads a snapshot identified by a hash and by
   two cut-off times, and the experiment record stores that identity.

## 1.7 Processes and deployment

| Process | Started as | Role |
|---|---|---|
| Server | `meridian serve` | REST API, MCP endpoint over Streamable HTTP, static web application, live-update stream. Listens on `127.0.0.1` only by default (MER-SEC-002) |
| Worker | `meridian worker` | Claims and runs jobs in child processes; delivers outbox events to subscribers; one worker holds the scheduler role through an advisory lock |
| MCP bridge | `meridian mcp-stdio` | Optional. For AI clients that start a local command: a thin stdio process that forwards to the server with the agent's own key, so permission checks stay in one place |
| Database | Compose service | PostgreSQL bound to `127.0.0.1` |
| Local model server | User-managed | Optional; registered in the AI Gateway as one endpoint among others |

Data lives under one configurable root (`MERIDIAN_DATA_DIR`): `raw/` for source objects, `lake/`
for Parquet snapshots and derived datasets, `artifacts/` for experiment results and models,
`backups/`, and `logs/`. The database volume is separate so it can sit on different storage.

A restart is safe by construction: jobs carry heartbeats and are re-queued or failed when their
worker disappears; the outbox is durable; and, from Phase 5, trading stays blocked after any start
until broker state has been reconciled (MER-TRADE-004).

## 1.8 Repository layout

The specification's sketch is adopted in substance with three structural changes, each for a
concrete reason:

1. **All application code sits under one importable package, `src/meridian/`.** Top-level
   packages named `data`, `mcp`, `scripts` or `docs` would collide — `mcp` with the MCP SDK's own
   import name, `scripts/` and `docs/` with the development-control system already in this
   repository.
2. **`core/` becomes `platform/`, and each domain package holds its own models, persistence and
   service module.** The service module is the only thing an interface may import from a domain.
   This is the "application service layer" of the specification, kept next to the domain it
   serves instead of in a separate tree.
3. **The SDK is part of the same distribution.** `from meridian import MeridianClient` works as
   the specification shows. A base install carries only the client and the shared contracts; the
   server's dependencies are an optional extra.

```text
src/meridian/
├── __init__.py          exports MeridianClient
├── contracts/           Pydantic request/response and event schemas shared by every interface
├── sdk/                 MeridianClient and its domain clients; HTTP and in-process transports
├── platform/            configuration, logging, database session, access control, audit,
│                        secrets, jobs, event outbox, clock
├── data/                providers/ (one adapter per vendor), ingestion, normalization, quality,
│                        raw archive, snapshot writer
├── finance/             securities, market_data, analysts, estimates, corporate_actions,
│                        calendars, returns
├── research/            pit (as-of access), event_studies, signals, statistics, experiments,
│                        backtesting
├── ai/                  gateway, agents, context, memory
├── automation/          workflows, scheduler
├── intelligence/        predictions, models, calibration, explanations          Phase 3
├── strategies/                                                                   Phase 3
├── portfolio/  risk/  trading/                                                   Phase 5
└── interfaces/
    ├── api/             FastAPI application and /api/v1 routers
    ├── mcp/             MCP tools, resources and prompts
    └── cli/             the `meridian` command: serve, worker, migrate, backup
web/                     React application
migrations/              Alembic (built as src/meridian/migrations/, inside the package: ADR-000205)
tests/                   unit, integration, research_validation, ai, trading
deploy/                  compose file, example configuration
pyproject.toml  uv.lock
```

Directories are created when their phase starts; an empty package is not committed
(MER-GOV-005).

**Dependency rules are checked, not only documented.** The development-control system in this
repository already has an architecture-rule checker (`devsys.json` `invariants`,
`scripts/invariant_check.py`). When the first code lands, rules of this kind are declared there
and run in the gate tier:

| Rule | Meaning |
|---|---|
| `interfaces` imports only `contracts` and domain `service` modules | No SQL and no financial calculation in an interface |
| `contracts` and `sdk` import nothing from the server side | The client install stays light and carries no logic |
| `research` reads information events only through `research.pit` | One audited path for point-in-time access |
| `risk` and `trading` import nothing from `ai` | The risk engine cannot depend on a model (MER-TRADE-006) |
| No domain package imports a vendor adapter | Provider independence (MER-ARCH-003) |
