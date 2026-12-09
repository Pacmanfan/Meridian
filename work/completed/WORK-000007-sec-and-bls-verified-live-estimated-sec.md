# WORK-000007: SEC and BLS verified live; estimated SEC availability is not a guaranteed bound

**Status:** completed
**Type:** BUG
**Request:** requests/processing/2026-12-09-the-user-ran-meridian-keys-set-req-chat-20261209-005.md
**Requirements:** MER-ACQ-020, MER-ACQ-017
**Decision:** ADR-000207
**Evidence:** VER-000007
**Test-Suites:** meridian
**Test-Run:** 20261209T133601-2747241

## Scope

The user ran the first live SEC and BLS pulls (2026-12-09): `meridian keys set sec`,
`meridian terms accept sec`, `meridian sec pull AAPL MSFT`, then `meridian terms accept bls`,
`meridian bls pull`. Checking the stored SEC filings showed the estimated-availability claim of
MER-ACQ-020 / ADR-000207 ("never too early") to be wrong. This work records both live
verifications and corrects the claim. The rule itself is kept: it was not needed for any of the
58,662 facts.

## Implementation

- `src/meridian/data/providers/sec/adapter.py`: module and `late_acceptance` docstrings state
  what 22:00 ET is (end of EDGAR's normal filing day) and what it is not (a guaranteed bound),
  with the live counts. No behaviour change.
- `src/meridian/data/providers/sec/README.md`, `src/meridian/data/providers/bls/README.md`:
  status verified live; the SEC estimate described correctly.

## Tests

- No test change: behaviour is unchanged. t2 run linked above (meridian/unit, audits).
- Live (the user's runs, checked by the agent against the live database): SEC job
  acq_567d08d136344ed2acc88e8734da5f08 and BLS job acq_a4cef902e3414119b2325e240b3681d7; record in
  the evidence directory.

## Regression impact and documentation

- Documentation only, plus docstrings. Updated: ADR-000207 (decision 4 amended, consequences),
  `docs/requirements/data-acquisition.md` (MER-ACQ-020 text and status, MER-ACQ-017 status),
  requirements and decisions manifests, `docs/architecture/12-data-acquisition.md` (status,
  A-4 decided, stage 2). Migration 0004's SQL comment keeps the old wording because a released
  migration is never edited; ADR-000207 carries the correction.

## Traceability

REQ-CHAT-20261209-005 -> MER-ACQ-020, MER-ACQ-017 -> WORK-000007 -> evidence (pending)

## Transitions

- 2026-12-09T18:36:01.646901+00:00 created in active by agent-dev-20261208223941-320244
- 2026-12-09T18:36:41.849157+00:00 active -> completed by agent-dev-20261208223941-320244
