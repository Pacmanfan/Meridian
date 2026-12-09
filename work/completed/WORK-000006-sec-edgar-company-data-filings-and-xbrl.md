# WORK-000006: SEC EDGAR company data: filings and XBRL facts, point in time

**Status:** completed
**Type:** FEATURE
**Request:** requests/processing/2026-12-09-i-aprrove-a-1-a-2-examine-my-d-req-chat-20261209-004.md
**Requirements:** MER-ACQ-020, MER-ACQ-019
**Decision:** ADR-000207
**Evidence:** VER-000006
**Test-Suites:** meridian, meridian-db
**Test-Run:** 20261209T125101-2630719

## Scope

SEC EDGAR company data (specification section 3, SEC), built while the user is away under their
instruction of 2026-12-09. The SEC requires a declared User-Agent naming the operator and a
contact e-mail (decision A-4, the user's), and its site terms bind by use. So the adapter is
built and tested against simulated answers shaped on real responses recorded on 2026-12-09, and
is not yet run live. Bulk archives are out of scope (stage 6, after A-5).

## Implementation

- `src/meridian/migrations/versions/0004_sec_edgar.{py,sql}`: schema `edgar` with
  `company_observation`, `filing`, `fact` (append-only) and `concept` (labels updatable);
  application-role grants; reversible.
- `src/meridian/data/providers/sec/`: ticker resolution through `company_tickers.json` (share
  classes with a hyphen); submissions with history pages on a filer's first pull; columnar
  filings parsed and checked (equal column lengths, accession format, dates; acceptance time to
  UTC); company facts as one row per filing that reported a fact, value ranks for conflicting
  values, repeated facts once; availability from acceptance or 22:00 ET of the filing date;
  concept labels; User-Agent check (name and e-mail, printable, one line); binding terms;
  scope `sec` at 5/s with a 10-minute block; HTTP 403 pauses the provider.
- `src/meridian/data/warehouse.py`: SEC writes (add only what differs from the latest row),
  `filing_acceptance`, reads `sec_company`, `sec_filings`, `sec_facts` (value known at a time,
  first reported value, number of filings), summary counts.
- `src/meridian/platform/http.py`: gzip `Content-Encoding` decoded in the transport
  (`decode_content`); a damaged body is a transient network failure.
- `src/meridian/data/service.py`, `src/meridian/interfaces/cli/main.py`: `sec pull | filings |
  facts`; `keys set sec` for the User-Agent (explained at the prompt, checked, kept in the
  keyring).

## Tests

- `tests/test_sec_edgar.py` (new, 10 tests): preconditions (terms, User-Agent) before any
  request; User-Agent validation; first pull with history page and headers; facts at acceptance
  time, restatements kept, estimate for an unknown filing, value ranks, validation issues;
  point-in-time reads; later pulls skip history and add nothing; share-class tickers; HTTP 403
  pauses SEC; missing facts and damaged filing columns; late-acceptance times in EST and EDT.
- `tests/test_http.py`: gzip decoding. `tests/test_cli.py`: `sec` commands and the User-Agent
  prompt. `tests/dbtest_warehouse.py`: SEC writes, dedupe, availability corrections,
  point-in-time query, concept upsert, append-only. `tests/dbtest_database.py`: head 0004, table
  count, privileges on `edgar`, downgrade 0004 -> 0003 -> 0002 -> base.
- `tests/test_public_sources.py`, `tests/test_etrade_snapshot.py`: SEC in the binding-terms
  list and the provider list.

## Regression impact and documentation

- HTTP transport: identity-encoded answers are unchanged; only gzip-encoded ones are decoded.
- Live database migrated 0003 -> 0004; with nothing configured, `meridian sec pull AAPL` fails
  with the terms message and sends no request (checked live).
- Docs: ADR-000207, `docs/requirements/data-acquisition.md` (MER-ACQ-020, MER-ACQ-019 applied),
  manifests, `docs/architecture/12-data-acquisition.md`, `docs/architecture/02-data-architecture.md`,
  `src/meridian/data/providers/sec/README.md`.

## Traceability

REQ-CHAT-20261209-004 -> MER-ACQ-020, MER-ACQ-019 -> WORK-000006 -> evidence (pending)

## Transitions

- 2026-12-09T17:50:57.720866+00:00 created in active by agent-dev-20261208223941-320244
- 2026-12-09T17:51:32.243844+00:00 active -> completed by agent-dev-20261208223941-320244
