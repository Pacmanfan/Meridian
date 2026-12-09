# WORK-000005: Keyless public sources: CFTC COT, BLS, OpenFIGI and the warehouse

**Status:** completed
**Type:** FEATURE
**Request:** requests/processing/2026-12-09-i-aprrove-a-1-a-2-examine-my-d-req-chat-20261209-003.md
**Requirements:** MER-ACQ-015, MER-ACQ-016, MER-ACQ-017, MER-ACQ-018, MER-ACQ-019
**Decision:** ADR-000206
**Evidence:** VER-000005
**Test-Suites:** meridian, meridian-db
**Test-Run:** 20261209T124016-2597206

## Scope

Stage 2 public sources that need no account, key or personal contact details, built while the
user is away (their instruction of 2026-12-09: "Dod everything you can possibly do while I'm
out"): CFTC Commitments of Traders, BLS and OpenFIGI, the PostgreSQL warehouse they write to
(migration 0003), and a live pilot of CFTC and OpenFIGI. BLS is built but not run live, because
its terms bind by use (MER-ACQ-019). FRED is not built: its terms prohibit storing its content
(new decision A-7). SEC, BEA, FINRA and the keyed price and estimates providers wait for A-3/A-4.

## Implementation

- `src/meridian/migrations/versions/0003_public_sources.{py,sql}`: schema `macro`
  (`series`, `observation`), `mkt.cot_report`, `ref.figi_observation`; append-only triggers;
  application-role grants (SELECT/INSERT, UPDATE of `macro.series` labels); reversible.
- `src/meridian/data/warehouse.py`: `PostgresWarehouse` (application role). A row is inserted in
  the same statement only when its content hash differs from the latest row for its key, so
  refetching adds nothing and revisions (also back to an earlier value) are kept. COT hash covers
  positions, attributes and the release estimate; observation hash covers value, marker,
  vintage end and footnotes. Read queries for the commands and `summary()`.
- `src/meridian/data/public.py`: shared context, job frame (`run_job`: binding terms, then disk
  budget, then the body; failures in the job, redacted), compressed archive, `decode_json`,
  `describe_rate_limit`, binding-terms acceptance store (`state/terms-accepted.json`).
- `src/meridian/data/archive.py`: optional gzip compression (level 6, mtime 0), entries marked
  `compressed`; broker archive unchanged (encrypted, uncompressed).
- `src/meridian/data/providers/cftc/`: SODA paging (2000 rows, `$where` from the latest stored
  date + 1 or N weeks back), numeric/text split under the CFTC's field names, validation
  (missing date/code, duplicates, missing open interest, non-numeric values), release estimate =
  three business days after the report date skipping federal holidays, 15:30 US Eastern
  (matches all six holiday-delayed 2026 releases), headline columns per report type.
- `src/meridian/data/providers/bls/`: v1 without key / v2 with keyring key, queries split at the
  series and year limits, period mapping (M, Q, S, A; averages skipped), markers and footnotes
  kept, `binding_terms` so no request before `meridian terms accept bls`.
- `src/meridian/data/providers/openfigi/`: ticker mapping in batches of 10 (100 with a key),
  CUSIP/ISIN refused by check digit, warnings stored as snapshots, share-class hint (`BRK/B`).
- `src/meridian/data/service.py`: the three adapters registered; `cot_*`, `bls_*`, `figi_*`,
  `data_summary`, `key_status`/`set_key` (known provider keys only), `terms_status`/`accept_terms`.
- `src/meridian/interfaces/cli/main.py`: `cftc pull|markets|show`, `bls pull|show`,
  `openfigi map|show`, `data summary`, `keys list|set` (hidden prompt, never argv),
  `terms show|accept`.

## Tests

- `tests/test_public_sources.py` (new, 22 tests): CFTC paging, incremental start, dedupe and
  revisions, validation issues, failures as job results, pause and disk budget before any
  request, release estimate against the CFTC 2026 holiday schedule, federal holidays, code
  validation; BLS v1/v2, key kept out of every stored byte and the job, query splitting,
  refusals, periods, binding terms; OpenFIGI batches, key header, warnings, errors, mismatched
  answers, CUSIP/ISIN refusal and check digits, share-class hint; archive compression.
- `tests/test_cli.py`: `PublicSourceCliTest` (cftc, bls with terms, openfigi, keys, data).
- `tests/dbtest_warehouse.py` (new, real PostgreSQL 18): observations skip unchanged and keep
  revisions, COT reports and corrected release estimates, FIGI snapshots, append-only even for
  the owner. `tests/dbtest_database.py`: head 0003, table count, application-role privileges on
  the new tables, downgrade to 0002 and to base.
- `tests/test_etrade_readonly.py`: still no non-GET request anywhere in E*TRADE code; the BLS and
  OpenFIGI query POSTs are the only allowed exceptions. `tests/test_etrade_snapshot.py`: provider
  list and one rate-limit description shape for every provider.

## Regression impact and documentation

- E*TRADE: unchanged behaviour; its read-only test now scopes the GET-only rule to E*TRADE code
  explicitly and still fails on any non-GET request elsewhere except the two query endpoints.
- Archive: compression is opt-in per archive; existing entries read as before.
- Live database migrated 0002 -> 0003. The first pilot load (37,016 COT rows with Friday-only
  release estimates, found too early for holiday weeks) was removed by downgrading 0003 and
  migrating again (only those rows existed in the 0003 tables) and reloaded with the corrected rule.
- Docs: ADR-000206, `docs/requirements/data-acquisition.md` (MER-ACQ-015..019), requirements and
  decisions manifests, `docs/architecture/12-data-acquisition.md` (status, modules, layout,
  stage 2, A-3, A-5, new A-7), `docs/architecture/02-data-architecture.md` (schema table),
  provider READMEs.

## Traceability

REQ-CHAT-20261209-003 -> MER-ACQ-015, MER-ACQ-016, MER-ACQ-017, MER-ACQ-018, MER-ACQ-019 -> WORK-000005 -> evidence (pending)

## Transitions

- 2026-12-09T17:38:41.671082+00:00 created in active by agent-dev-20261208223941-320244
- 2026-12-09T17:41:31.124676+00:00 active -> completed by agent-dev-20261208223941-320244
