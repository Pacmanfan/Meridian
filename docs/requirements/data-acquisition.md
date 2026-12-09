# Meridian Data Acquisition Requirements

**Source:** [data-acquisition-specification.md](data-acquisition-specification.md) (data-acquisition
specification, 2026-12-08, REQ-CHAT-20261208-002)
**Status:** baseline derived from the specification; extends [platform.md](platform.md)
(MER-DATA, MER-SEC, MER-TRADE), whose requirements still apply

This document turns the binding statements of the data-acquisition specification into citable
requirement IDs. Source-specific capability lists (which SEC, FRED, FINRA ... datasets to collect)
stay in the specification and become requirements when the adapter for that source is
implemented. Where this document and the specification differ, the difference is a conflict to
resolve explicitly (`AGENTS.md`).

The **Spec** column gives the section of the data-acquisition specification. **Status** says what
is implemented: `implemented (E*TRADE)` means implemented and tested for the E*TRADE adapter, the
only adapter so far ([ADR-000204](../decisions/ADR-000204-etrade-read-only-integration-and-acquisition-foundation.md)).

## Acquisition framework (MER-ACQ)

| ID | Requirement | Spec | Status | Verification |
|---|---|---|---|---|
| MER-ACQ-001 | Each data source is an independent adapter that describes its datasets, capabilities, request limits and licences and reports its health. Vendor-specific behaviour stays inside the adapter; interfaces reach adapters only through the acquisition application service. | §3, §5, §14 | implemented (E*TRADE) | `tests/test_architecture.py`, `tests/test_etrade_snapshot.py` (provider description) |
| MER-ACQ-002 | One rate-limit manager governs every request to every provider, across all processes on the machine: request spacing, request windows (second, minute, hour, day), concurrency and per-scope budgets. A published limit is used at no more than half its value; with no published limit, one request every two seconds and one in flight. | §6A, §6B | implemented | `tests/test_ratelimit.py` |
| MER-ACQ-003 | Transient failures — HTTP 429, 500, 502, 503, 504, timeouts, network errors, and answers a provider adapter identifies as transient for that provider (E*TRADE: an HTML server page with status 404 instead of an API answer) — are retried with exponential backoff and jitter, honouring `Retry-After`. HTTP 429 stops the whole quota scope for the requested time and slows it down when throttling repeats. Credentials, addresses and accounts are never rotated to get around a limit. | §6C | implemented | `tests/test_http.py`, `tests/test_ratelimit.py` |
| MER-ACQ-004 | Acquisition can be paused globally and per provider. A pause stops new requests at the next request boundary and never leaves a half-written record. | §6E, §13 | implemented | `tests/test_ratelimit.py`, `tests/test_etrade_snapshot.py`, `tests/test_cli.py` |
| MER-ACQ-005 | Original provider responses are archived unchanged where the licence permits retention, each with its provenance: provider, environment, dataset, endpoint, request fingerprint, retrieval time, content address, licence and the permissions in force, acquisition job and validation status. Identical content is stored once, and repeating a request within the same job adds nothing. | §6D, §8 | implemented | `tests/test_crypto_archive.py`, `tests/test_etrade_snapshot.py` |
| MER-ACQ-006 | A licence registry records, for each dataset, the terms, their basis and, for every use (retention, model training, hosted AI, local AI, derived data, redistribution, automated trading, non-display), whether it is Allowed, Prohibited, Conditional or Unknown. Unknown is never treated as Allowed; a Conditional use states its condition. Data whose retention is not Allowed or Conditional is not archived. | §9 | implemented (registry and retention gate) | `tests/test_licensing.py`, `tests/test_crypto_archive.py` |
| MER-ACQ-007 | Every acquisition run is a job with an opaque identifier, status, timestamps, counters and a redacted error; an interrupted job is recognisable and a rerun resumes it without duplicating records. | §5, §14 | implemented (file-backed until the Phase 0.5 job queue) | `tests/test_etrade_snapshot.py` |
| MER-ACQ-008 | Every acquisition validates what it receives — missing fields, invalid timestamps, duplicates, impossible values, unexpected structure, records dated outside the range that was requested — and records a validation status and its issues per dataset. Invalid data is reported, never silently dropped or merged. | §10 | implemented (E*TRADE) | `tests/test_etrade_snapshot.py` |
| MER-ACQ-009 | Credentials and tokens are read from the desktop keyring or from environment variables, never from a file in the repository or a configuration example. They, OAuth signatures and account identifiers never appear in logs, error messages, job records, reports or interface output. | §2, §3K, §12 | implemented | `tests/test_secrets_redaction.py`, `tests/test_cli.py`, `tests/test_etrade_snapshot.py` |
| MER-ACQ-010 | Brokerage access in this workstream is read-only. Only GET requests to the documented read endpoints (account list, balances, portfolio, orders list, transactions, quotes) and to the OAuth calls can be sent; anything else is refused before any network traffic. Meridian contains no code that previews, places, changes or cancels an order, transfers funds or changes account settings. | §3K, §12 | implemented | `tests/test_etrade_readonly.py` |
| MER-ACQ-011 | The E*TRADE session is managed explicitly: a request token is valid for five minutes; the access token ends at midnight US Eastern time and is inactivated after two hours without requests. Meridian renews an idle session before use, never sends a request with an expired or rejected session, and reports that the account holder must sign in again. | §3K, §12 | implemented | `tests/test_etrade_session.py` |
| MER-ACQ-012 | Brokerage account data is kept apart from market data and encrypted at rest under its own data key held in the secret store. Account numbers and keys are replaced by keyed references and masked numbers wherever data is stored or shown. | §3K, §12 | implemented | `tests/test_crypto_archive.py`, `tests/test_etrade_snapshot.py` |
| MER-ACQ-013 | The test suite runs without network access or real credentials against simulated providers; live checks use the sandbox; the production account is never used to test order submission. | §16 | implemented | `tests/` (all simulated) |
| MER-ACQ-014 | Meridian's disk use — its data directory and its database server — is held to a configurable budget, and acquisition also stops while the free space of the filesystem holding the data is at or below a configurable floor. An acquisition that would exceed either does not start; usage against both is reported. | §8, A-2 | implemented (50 GiB budget, 75 GiB floor) | `tests/test_storage_budget.py` |

## Public sources (Stage 2)

Sources that need no account, decided in
[ADR-000206](../decisions/ADR-000206-keyless-public-sources-and-the-warehouse.md).

| ID | Requirement | Spec | Status | Verification |
|---|---|---|---|---|
| MER-ACQ-015 | Normalized public data is kept in the database append-only. Fetching unchanged content again adds nothing; a changed value — a revision, including a change back to an earlier value — is added as a new row. Every row records when Meridian observed it (`observed_at`), when it was available to the public (`available_at`) and on what basis that time rests (`published`, `estimated` or `observed`), the content address of the raw answer it came from and its job. Raw answers of public sources are archived gzip-compressed. | §5, §6C, §7, §10 | implemented (CFTC, BLS, OpenFIGI) | `tests/dbtest_warehouse.py`, `tests/test_public_sources.py` |
| MER-ACQ-016 | CFTC Commitments of Traders: the legacy, disaggregated, traders-in-financial-futures and supplemental (CIT) reports, futures-only and combined, are fetched anonymously from the CFTC's public reporting service in pages, from the day after the latest stored report (or a configurable number of weeks back), at most one request every two seconds and 1000 a day. Positions are stored as numbers under the CFTC's field names; the release time is estimated as the first Friday after the report date at 15:30 US Eastern and marked `estimated`. | §3 (CFTC), §7 | implemented | `tests/test_public_sources.py`, live pilot (evidence of REQ-CHAT-20261209-003) |
| MER-ACQ-017 | BLS time series: version 2 of the Public Data API with the user's registration key from the secret store when there is one, else version 1; requests are split at each version's series and year limits and paced at half the published rates. Missing values keep the marker BLS sent, footnotes are kept, averaged periods (M13, Q05, S03) are not stored, and the availability time is when Meridian observed the value. The registration key never appears in a stored record, job or output. | §3 (BLS), §7 | implemented; verified live 2026-12-09 (version 1, starter set) | `tests/test_public_sources.py` |
| MER-ACQ-018 | OpenFIGI: exchange tickers are mapped to FIGIs (instrument, composite, share class) anonymously or with the user's key, in batches of the allowed size. Answers, including "not found", are stored as dated snapshots, not as security-master facts. CUSIP and ISIN values — recognised by their check digits — are refused before any request. | §3 (OpenFIGI) | implemented | `tests/test_public_sources.py`, `tests/dbtest_warehouse.py`, live pilot (evidence of REQ-CHAT-20261209-003) |
| MER-ACQ-019 | A provider whose terms say that using the service is acceptance of an agreement is sent no request until the user has recorded their acceptance (`meridian terms accept <provider>`, kept with the terms address and date). Meridian never records an acceptance by itself, and a provider without such terms needs none. | §2, §12 | implemented (BLS, SEC) | `tests/test_public_sources.py`, `tests/test_sec_edgar.py`, `tests/test_cli.py` |
| MER-ACQ-020 | SEC EDGAR: filers are fetched by ticker or CIK — their details, every filing with its EDGAR acceptance time, and every XBRL fact of their financial statements, one row per filing that reported it so restatements and originally reported values are both kept. A fact is available from its filing's acceptance time, or, when that is unknown, from 22:00 US Eastern of its filing date, the end of EDGAR's normal filing day (marked `estimated`; not a guaranteed bound, since paper filings and SEC notices can be accepted later). No request is sent without the User-Agent the SEC requires — the user's name or organisation and a contact e-mail, from the secret store, never a default — and without the user's acceptance of the SEC site terms. Requests are paced at half the SEC's limit; a throttling answer stops SEC traffic for 10 minutes and a refusal pauses it. | §3 (SEC), §6, §7 | implemented; verified live 2026-12-09 (Apple, Microsoft) | `tests/test_sec_edgar.py`, `tests/dbtest_warehouse.py`, `tests/test_cli.py` |

## Not yet implemented

The remaining binding statements of the specification — the other sources of section 3 (FRED,
BEA, FINRA and the price and estimates providers), analyst
and consensus collection (sections 4 and 11), historical backfill and coverage reporting
(section 7), deletion lineage (section 9), cross-source checks (section 10), the dashboard
(section 13) and the REST and MCP operations (section 14) — become requirements here when their
stage is implemented. The stage plan is in
[docs/architecture/12-data-acquisition.md](../architecture/12-data-acquisition.md).
