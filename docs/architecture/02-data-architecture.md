# 2. Data Architecture

**Status:** PROPOSED — awaiting user review (REQ-CHAT-20261208-001, WORK-000001)
**Covers specification section 45 items:** 5 (database architecture), 6 (initial schema), 7 (historical event model), 8 (security master model), 13 (storage requirements)
**Requirements:** MER-DATA-001..011, MER-RES-001, MER-SEC-005 ([platform.md](../requirements/platform.md))
**Schema:** [schema/initial-schema.sql](schema/initial-schema.sql), checked by [schema/schema-smoke-test.sql](schema/schema-smoke-test.sql)

## 2.1 Four stores, one authority

| Store | Holds | Mutability | Authority |
|---|---|---|---|
| PostgreSQL | Security master, daily bars, information events, licences, jobs, events, experiments, audit, later the trading ledger | Facts append-only; reference intervals retire-and-replace | **The system of record** |
| Raw archive (files) | Every payload received from a provider, byte for byte, zstd-compressed, stored under its SHA-256 | Write-once | Proof of what was received; indexed by `ingest.raw_object` |
| Parquet lake (files) | Dataset snapshots for research, derived series (adjustment factors, return panels), intraday bars if ever acquired | Write-once per snapshot | A reproducible copy, never a source |
| Artifacts (files) | Experiment results, charts, model files | Write-once, hashed | Referenced from the experiment and model records |

Anything in the lake or the artifact store can be deleted and rebuilt from PostgreSQL and the
raw archive. The reverse is never true, which is what the backup plan relies on (2.10).

## 2.2 Database layout

PostgreSQL schemas are used as namespaces that match the code packages:

| Schema | Content | Phase | In the initial DDL |
|---|---|---|---|
| `sec` | Principals, permission grants, API keys, audit log | 0.5 | Yes |
| `ops` | Jobs, event outbox, consumer positions, dead letters; later workflows and schedules | 0.5 | Jobs and outbox |
| `ingest` | Providers, datasets, reviewed licence terms, ingestion runs, raw-object index, data-quality findings | 1 | Yes |
| `ref` | Security master, exchanges, trading sessions, classifications, research firms and analysts, rating vocabulary, universes; dated FIGI answers (`figi_observation`) | 1 | Yes; `figi_observation` in migration 0003 |
| `mkt` | Daily bars as traded; CFTC Commitments of Traders (`cot_report`) | 1 | Yes; `cot_report` in migration 0003 |
| `macro` | Economic time series and their observations, every revision kept | 1 | Migration 0003 ([ADR-000206](../decisions/ADR-000206-keyless-public-sources-and-the-warehouse.md)) |
| `edgar` | SEC filers, filings with acceptance times, XBRL facts per filing, concept labels | 1 | Migration 0004 ([ADR-000207](../decisions/ADR-000207-sec-edgar-company-data.md)) |
| `evt` | Information events and consensus snapshots | 1 | Yes |
| `research` | Questions, hypotheses, dataset snapshots, experiments, links | 2 | Yes |
| `model`, `strategy` | Model versions, training runs, predictions and outcomes; strategy versions, promotions | 3 | No — [4. Research engine](04-research-engine.md) |
| `ai` | Model endpoints, routes, conversations, tool calls, usage | 0.5 / 2 | No — [5. AI architecture](05-ai-architecture.md) |
| `trade` | Proposals, approvals, order intents, orders, fills, ledger, lots, reconciliation, risk limits | 5 | No — [8. Trading and risk](08-trading-and-risk.md) |

The initial DDL is 41 tables, two of them partitioned by year. It stops at Phase 2 on purpose: a
table whose service does not exist yet would be designed against guesses (MER-GOV-005). Later
tables arrive as migrations with the service that writes them: migration 0003 adds four for the
public sources, 0004 four for SEC EDGAR.

## 2.3 The time model

This section is the core of the design. Every later guarantee — no look-ahead, reproducible
experiments, honest backtests — reduces to which timestamp a query is allowed to filter on.

### Three source timestamps, kept as received

| Column | Meaning | Example: a broker upgrade |
|---|---|---|
| `event_time` | When the change happened at its source | The analyst's note is dated 1 March, 07:05 |
| `published_at` | When it became publicly available | The vendor's record went out at 07:12 |
| `observed_at` | When Meridian received it | A backfill in December 2026; or 07:13 for live collection |

Each has a *precision* (`instant`, `date`, `unknown`), and `published_at` has a *basis*
(`provider_stated`, `source_document`, `inferred`, `unknown`). Vendors are frequently date-only
or silent on publication time; storing that fact, instead of a fabricated midnight, is what lets
research treat such rows conservatively.

### A fourth, derived time: `available_at`

Research never filters on the three source timestamps directly. Normalization derives
`available_at` — the earliest moment the row may be used — with a named rule stored beside it:

| `availability_rule` | Applies when | `available_at` |
|---|---|---|
| `observed_live` | Meridian collected the item close to its publication | `observed_at` — what Meridian itself could have acted on |
| `published_instant` | Backfilled history with a precise publication time | `published_at` |
| `published_date` | Backfilled history with a publication date only | Open of the first trading session **after** that date |
| `event_date_lagged` | Only an event date is known | Open of the first session after the event date, plus a configurable lag; flagged `inferred` |
| `unknown` | Nothing usable | Row is stored but excluded from point-in-time research unless an experiment opts in explicitly |

The date-only rule deliberately assumes the worst case, publication after the close. It costs
some measured return when the item really was published pre-market, and that cost is the price
of not manufacturing an edge from timestamp ambiguity. The rules are configuration with a
version; an experiment records which version it used.

### System time: `recorded_at`

Every row also carries the moment Meridian stored it. This second axis answers a different
question — *what did Meridian's database say when this experiment ran?* — and makes an old result
re-derivable after later corrections and re-normalizations.

### The as-of rule

A row is visible to a query at market time **T** and system time **S** when:

```text
available_at <= T   and   recorded_at <= S   and   it is not rejected or a retraction
and no row that supersedes it satisfies those same two conditions
```

The last line is what stops a correction from rewriting the past: a rating corrected on 4 March
is still seen in its original, wrong form by a backtest standing on 2 March, because that is what
investors knew. The rule is implemented once, as `evt.events_known(T, S)` in SQL and as the
`research.pit` accessor in code, and an architecture rule forbids research code from reading
event tables any other way ([1.8](01-architecture-overview.md)).

## 2.4 Immutability, corrections and vintages

Fact tables reject `UPDATE`, `DELETE` and `TRUNCATE` by trigger, and the application's database
role is not granted those rights either. Every change of belief is a new row:

| `supersession_kind` | Cause | Timestamps of the new row |
|---|---|---|
| `provider_correction` | The provider publishes a correction | Its own publication time |
| `provider_retraction` | The provider withdraws the record | Its own publication time; the row is a tombstone |
| `provider_restatement` | A later download differs from an earlier one, with no announcement | `available_at` = the observation time of the new vintage |
| `renormalization` | Meridian's own parser or mapping was fixed | Copied from the row it replaces, so market-time visibility is unchanged |
| `manual_correction` | The user corrects a record | As stated by the user, with an audit entry |

**Silent restatement is a documented property of analyst databases, not a hypothetical.** The
research for this proposal found that the canonical institutional recommendation history has been
shown to differ between downloads (between 1.6 % and 21.7 % of matched records in one published
study), and that its vendor states there is no correction log
([3. Data providers](03-data-providers.md)). Meridian therefore keeps every download as a raw
vintage and detects restatements by comparing vintages. It cannot recover restatements made
before its first download; that limit is stated on every result that depends on such a source.

Re-ingesting the same payload is harmless: a unique index on dataset, provider key and content
hash makes ingestion idempotent.

## 2.5 Historical event model

Discrete events share one header table and have one typed detail table each.

```mermaid
erDiagram
  SECURITY ||--o{ INFORMATION_EVENT : "is about"
  DATASET ||--o{ INFORMATION_EVENT : "came from"
  INGEST_RUN ||--o{ INFORMATION_EVENT : "loaded by"
  RAW_OBJECT ||--o{ INFORMATION_EVENT : "extracted from"
  INFORMATION_EVENT ||--o| INFORMATION_EVENT : "supersedes"
  INFORMATION_EVENT ||--o| ANALYST_RATING_CHANGE : "detail"
  INFORMATION_EVENT ||--o| PRICE_TARGET_CHANGE : "detail"
  INFORMATION_EVENT ||--o| ESTIMATE_REVISION : "detail"
  INFORMATION_EVENT ||--o| CORPORATE_ACTION : "detail"
  RESEARCH_FIRM ||--o{ ANALYST_RATING_CHANGE : "issued by"
  ANALYST ||--o{ ANALYST_RATING_CHANGE : "written by"
  SECURITY ||--o{ CONSENSUS_SNAPSHOT : "describes"
```

| Table | One row is | Key content |
|---|---|---|
| `evt.information_event` | Any discrete event | Type, security, the three timestamps with precision and basis, `available_at` and its rule, dataset, ingestion run, raw object and locator, provider key, normalization version, validation status, content hash, supersession link, cross-provider cluster |
| `evt.analyst_rating_change` | A recommendation action | Action (upgrade, downgrade, initiate, reiterate, resume, suspend, terminate), previous and new rating **as reported**, both mapped to a 1–5 scale with the mapping version, firm and analyst as reported and as resolved |
| `evt.price_target_change` | A price-target action | Previous and new target, currency, horizon, the provider's reference price |
| `evt.estimate_revision` | One analyst's estimate for one metric and fiscal period changing | Metric, accounting basis, fiscal year and period, period end, previous and new value, the share basis the per-share figure refers to |
| `evt.corporate_action` | A split, dividend, spin-off, merger, delisting, ticker or name change | Type, the relevant dates, ratio, cash amount, counterparty security, structured terms |
| `evt.consensus_snapshot` | The consensus for one security, metric and period as it stood on one day | Mean, median, high, low, dispersion, number of estimates, revision counts, and whether Meridian collected it itself or received it as provider history |

Why this shape:

* **A shared header** gives one implementation of point-in-time visibility, provenance,
  correction and audit for every event type, present and future. Adding earnings announcements or
  guidance later is one new detail table.
* **Typed detail tables** instead of a JSON payload keep the analytical columns checked,
  indexable and self-documenting.
* **Ratings are stored twice** — verbatim and normalized. Brokers use different vocabularies
  ("Outperform", "Overweight", "Accumulate"); the mapping is versioned reference data, so
  improving it never changes what an old experiment saw.
* **Consensus is not routed through the header.** It is a dense daily observation — millions of
  rows per year — not a discrete event, so it has its own partitioned table with the same
  timestamp and provenance columns. *Revisions* of consensus are derived by differencing
  snapshots, which keeps one source of truth.
* **Percentages are not stored.** Revision percentage, target-versus-price and upgrade magnitude
  are computed by the research layer from the stored values and point-in-time prices, so their
  definition is explicit and versioned with the code.

**The same event from two providers** is kept as two rows and linked by `cluster_id`. Research
takes one member per cluster by an explicit rule (earliest `available_at`, then provider
priority). Clustering is implemented when a second analyst source is added, not before.

## 2.6 Security master model

```mermaid
erDiagram
  ISSUER ||--o{ SECURITY : issues
  SECURITY ||--o{ LISTING : "traded as"
  EXCHANGE ||--o{ LISTING : on
  SECURITY ||--o{ SECURITY_NAME : "was named"
  SECURITY ||--o{ SECURITY_IDENTIFIER : "identified by"
  SECURITY ||--o{ CLASSIFICATION : "classified as"
  SECURITY ||--o| SECURITY : "succeeded by"
  UNIVERSE ||--o{ UNIVERSE_MEMBERSHIP : contains
  SECURITY ||--o{ UNIVERSE_MEMBERSHIP : "member of"
```

Rules:

1. **`security_id` is the identity.** It is assigned once, never reused and never deleted. All
   facts reference it; nothing references a ticker.
2. **A ticker is an attribute with dates.** `ref.listing` holds one row per security, exchange
   and ticker interval. A database constraint makes it impossible for one ticker on one exchange
   to belong to two securities at once, so a recycled ticker resolves to the right company for
   any date — the smoke test demonstrates this for a delisted company and its successor.
3. **A delisting closes an interval; it removes nothing.** The interval's end reason (merger,
   acquisition, bankruptcy, liquidation, transfer and so on) and the matching corporate-action
   event carry what happened. There is no "active" flag to filter on by mistake.
4. **Share classes are separate securities of one issuer.** ADRs, preferred shares, ETFs and
   indices are instrument types of the same table, which is how benchmarks and later instruments
   fit without a redesign (MER-DATA-011).
5. **Identifiers are dated and typed** — CUSIP, ISIN, FIGI and each provider's own key. Matching
   an incoming record tries the provider's permanent key first, then the dated ticker, and sends
   anything ambiguous to quarantine for review; it never guesses.
6. **Reference data has two time axes as well.** Learning in 2027 that a ticker change happened
   in 2019 retires the old interval rows and inserts corrected ones. The retired rows remain, so a
   snapshot taken before the correction is still reproducible.
7. **A universe is a rule evaluated per date** — for example "common stock, primary listing on
   NYSE, NASDAQ or NYSE American, with a valid listing on that date" — or an explicit dated
   membership list where a rule cannot express it. Classifications record whether they are truly
   point-in-time or a current value projected backwards; the research found no affordable source
   of historical GICS, and the flag keeps that limitation visible in every sector analysis.

## 2.7 Corporate actions, adjusted prices and total returns

* **Only as-traded prices are stored.** A provider's back-adjusted series changes every time a
  new split or dividend occurs, which would rewrite history on every download.
* **Adjustment factors are derived** from stored corporate actions into a versioned series in the
  lake. Split-adjusted price, dividend-adjusted price and a total-return index are three distinct
  outputs, each requested by name (MER-DATA-008).
* **Dividend treatment is a parameter of the return calculation**, recorded in the experiment:
  reinvested at the ex-date close (the default for comparison with total-return benchmarks),
  reinvested at the pay date, or held as cash.
* **Delisting returns are explicit.** Where the terms are known (cash or stock consideration, a
  liquidation payout) the final return is computed from them. Where they are not, the calculation
  applies a stated assumption and marks the affected observations. The finance literature shows
  that ignoring this biases returns upward, and reports large negative average returns for
  performance-related delistings; the assumption is therefore configurable, defaults to a
  conservative haircut for delistings of that kind, and each study reports how many observations
  it touched. No provider an individual can license supplies delisting returns directly
  ([3.2](03-data-providers.md)).
* **Benchmarks are securities of type `index` or `etf`** with their own bars. The three
  benchmarks are separate instruments, never substituted for one another (MER-RES-005).

## 2.8 Research snapshots

A snapshot is cut for a universe and a pair of times (T, S), written as Parquet with a manifest
that lists every file with its hash, the row counts, the rule versions applied and the code
version. The manifest hash is the snapshot's identity. An experiment stores that identity, so two
runs of the same specification on the same snapshot must produce the same result hash — which is
the reproducibility test ([10.3](10-roadmap-and-testing.md)). Snapshots are cheap to rebuild and
are the first thing deleted when disk is short.

## 2.9 Storage requirements

Counts of securities come from the provider research; row sizes are measured assumptions for the
proposed schema; the products are this proposal's own arithmetic and are to be replaced by
measurements after the first test load.

| Data | Basis | Rows | PostgreSQL | Parquet copy |
|---|---|---|---|---|
| Daily bars, US stocks since 1998 incl. delisted | ~21,000 tickers, ~10 listed years on average | ~55 million | ~10 GB with index | ~1 GB |
| Daily bars, ETFs and funds | ~10,000 tickers | ~20 million | ~4 GB | ~0.4 GB |
| Rating and price-target events since 2011 | Estimate; to be measured by a test query | Low millions | ~2 GB | ~0.2 GB |
| Self-collected consensus snapshots | ~5,500 companies × ~6 metric-periods × 252 days | ~8 million per year | ~1.7 GB per year | ~0.2 GB per year |
| Security master, corporate actions, sessions | — | Under 2 million | Under 1 GB | — |
| Raw archive | Compressed payloads of all of the above | — | — | 5–10 GB, plus ~1 GB per year |
| Jobs, audit, experiments | — | — | 1–2 GB per year | Results: 1–5 GB per year |
| **Initial total** | | | **~20 GB** | **~10–15 GB of files** |

Backups add roughly the size of the database again for each full copy retained. A working figure
for the first year is **50 to 70 GB including three backup generations**, against 141 GB free on
the workstation.

What does not fit:

| Data | Estimate | Verdict |
|---|---|---|
| One-minute bars, all US stocks, ~20 years | 8–10 billion rows, 100–200 GB in Parquet | Not on the current disk; deferred until a study needs it and storage is decided |
| Tick-level trades and quotes | Terabytes per year | Out of scope |

**Budget decided 2026-12-09** ([ADR-000205](../decisions/ADR-000205-postgresql-database-and-disk-budget.md)):
50 GiB for the data directory and the database server together, and no acquisition while the disk
has 75 GiB or less free; the free space measured that day was 152 GiB, so the three backup
generations of the working figure above do not fit beside it on this disk.

**Decision needed:** where backups and the raw archive live. A second physical device is
recommended for backups regardless of space, because a backup on the same disk does not survive
the disk ([D-12](11-risks-and-decisions.md)).

## 2.10 Protection and recovery

* **Roles.** Migrations run as an owner role. The application connects as a role with `INSERT`
  and `SELECT` on fact tables and no `UPDATE`, `DELETE` or `TRUNCATE`; the triggers are the second
  line of defence.
* **Backups.** A nightly physical base backup with continuous write-ahead-log archiving gives
  point-in-time recovery; a weekly logical dump gives a portable copy. Yearly partitions of past
  years are immutable, so they are verified by checksum instead of being copied again each night.
* **Restore is tested**, not assumed: a scheduled job restores the latest backup into a scratch
  container, runs the smoke checks and row-count comparisons, and reports the result in the
  System screen (MER-SEC-005).
* **The raw archive is self-verifying.** Files are named by their hash; a periodic scrub re-hashes
  them and compares against `ingest.raw_object`.
* **Rebuild order after a loss:** PostgreSQL from backup, raw archive from its copy, then the
  lake and artifacts are regenerated.
* **Licence purge.** Most data licences require deleting the data, including caches and backups,
  when the subscription ends ([3.5](03-data-providers.md)). Immutability therefore has one
  deliberate exception: an owner-level, audited maintenance procedure that removes every row, raw
  payload, snapshot and feature set of one dataset. The application role cannot run it. It leaves
  a tombstone per dataset, and the experiment records with their non-reconstructable results
  remain, marked as no longer reproducible from data. Backup generations are kept for less time
  than the shortest deletion period among the active licences.

## 2.11 What was verified

The DDL was applied to an empty PostgreSQL 18.7 instance in a throwaway container with no
network, followed by the smoke test. All ten checks passed:

| # | Property shown |
|---|---|
| 1 | One ticker cannot belong to two securities at the same time |
| 2 | A ticker resolves to the delisted company in 2010 and to its successor in 2020 |
| 3 | Reference intervals can be retired and replaced, not edited or deleted |
| 4 | Event rows reject `UPDATE`, `DELETE` and `TRUNCATE` |
| 5 | Re-ingesting an identical record creates no second event |
| 6 | A correction published later does not change what an earlier as-of query sees |
| 7 | A query pinned at an earlier system time ignores rows recorded later |
| 8 | A restated bar is a new version in the right partition; invalid bars are rejected |
| 9 | No principal can grant itself a permission; audit rows cannot be removed |
| 10 | Duplicate job submission is refused; the queue claim and outbox read work |

Since 2026-12-09 the DDL is migration 0001 of the running database, and the same smoke test runs
against the migrated schema in the `meridian-db` test suite (`tests/dbtest_database.py`), together
with the application role's privileges of section 2.10.

This shows the schema is executable and that its central rules behave as designed. It says
nothing yet about performance at the estimated volumes, which is measured in Phase 1.
