# WORK-000003: Live E*TRADE sandbox verification: retry HTML 404 pages, flag sandbox data

**Status:** completed
**Type:** BUG
**Request:** requests/processing/2026-12-09-alright-i-signed-in-req-chat-20261209-001.md
**Requirements:** MER-ACQ-003, MER-ACQ-008, MER-ACQ-011
**Decision:** ADR-000204
**Evidence:** VER-000003
**Test-Suites:** meridian
**Test-Run:** 20261209T005344-734463

## Scope

The user signed in to the E*TRADE sandbox ("alright, I signed in"), so the first live read-only
snapshot was run. It failed: the sandbox answers about one request in five, on every endpoint, with
an HTML "HTTP Status 404 - Not Found" server page, and the client treated that as final. Fix it,
check the live data against the parsers, and record the live verification. Production remains
untested (key awaiting E*TRADE approval).

## Implementation

- `src/meridian/platform/http.py`: `RetryPolicy.transient`, a provider-supplied rule for further
  transient answers.
- `src/meridian/data/providers/etrade/client.py`, `adapter.py`: E*TRADE retries a 404 whose body
  is an HTML page (`html_not_found`); a 404 in the API's JSON or XML format is still an answer.
- `src/meridian/data/providers/etrade/normalize.py`: zero and negative epoch values (the sandbox
  sends -57600000) give no time and an "invalid <field>" issue; duplicate orders and transactions
  are reported once per dataset with a count.
- `adapter.py`: records dated outside the requested history window are reported (the sandbox
  ignores the date filter).
- Field names of the live JSON were compared with the parsers: they match (balances `Computed` /
  `RealTimeValues`, positions `Product` / `Quick`, orders `OrderDetail` / `Instrument`, transactions
  `brokerage`); the empty buying-power and quote-status values are absent from the sample data.
- Documentation: MER-ACQ-003 and MER-ACQ-008 amended (`docs/requirements/data-acquisition.md`,
  manifest row); `docs/architecture/12-data-acquisition.md` status table and sandbox behaviour;
  E*TRADE README known limits.

## Tests

- New: `tests/test_http.py` (adapter-named transient answer retried), `tests/test_etrade_snapshot.py`
  (HTML 404 retried, API 404 not retried, sandbox-style data flagged: repeated orders page, date
  filter ignored, negative `dateAcquired`). 96 tests pass.
- t2 run 20261209T005344-734463: PASS.
- Live, sandbox, 2026-12-09 (evidence attachments): repeated identical requests answered
  [404, 200, 200, 200, 200] (balance), [404, 200, 200, 200, 200] (portfolio), [200, 200, 404, 200, 200]
  (account list); snapshot jobs before the fix failed on balance and portfolio 404s; after the fix
  job acq_fca43cb23f71462a8c813ac321b82323 succeeded (27 requests, 8 retries); on the final code job
  acq_641bc92c39fd49238ac8d90ad8b436b6 succeeded: 4 accounts, 3 read, 21 positions, 12 orders
  (9 open), 33 transactions, 19 responses archived encrypted, 26 requests, 7 retries, validation
  warnings as expected for the sample data; `meridian etrade show` displayed it with masked numbers.

## Regression impact and documentation

- Retrying applies only to E*TRADE and only to HTML 404 pages, at most 5 attempts with backoff, so a
  wrong address still fails after a few seconds. Other providers are unaffected (`transient` unset).
- Timestamps that were zero or negative now come out as no time with a warning instead of a 1969
  date; no stored data depends on the old behaviour (normalized snapshots keep their version).
- Documentation updated as listed under Implementation.

## Traceability

REQ-CHAT-20261209-001 -> MER-ACQ-003, MER-ACQ-008, MER-ACQ-011 -> WORK-000003 -> evidence (pending)

## Transitions

- 2026-12-09T05:53:40.701207+00:00 created in active by agent-dev-20261208223941-320244
- 2026-12-09T05:54:39.382272+00:00 active -> completed by agent-dev-20261208223941-320244
