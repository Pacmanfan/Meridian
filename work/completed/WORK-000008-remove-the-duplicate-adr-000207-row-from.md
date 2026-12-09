# WORK-000008: Remove the duplicate ADR-000207 row from the decision manifest

**Status:** completed
**Type:** BUG
**Request:** requests/processing/2026-12-09-the-user-ran-meridian-keys-set-req-chat-20261209-006.md
**Requirements:** MER-ACQ-020
**Decision:** ADR-000207
**Evidence:** VER-000008
**Test-Suites:** meridian
**Test-Run:** 20261209T133713-2751703

## Scope

REQ-CHAT-20261209-005 amended the ADR-000207 row of `docs/decisions/decisions.txt` in place.
`scripts/commit_request.py` merged that shared manifest additively, so commit b442aad holds both
the superseded row (estimate "never too early") and the amended one. This removes the superseded
row; the working tree already had the single amended row.

## Implementation

- `docs/decisions/decisions.txt`: one ADR-000207 row (the amended one).

## Tests

- t2 run linked above (process audits; no code change). Check: `grep -c '^ADR-000207'
  docs/decisions/decisions.txt` is 1.

## Regression impact and documentation

- Manifest only. Process note for later amendments: rewriting an existing row of a shared
  manifest is merged as an addition by `commit_request.py`; register the manifest as an owned
  path (not `--shared`) for an in-place amendment.

## Traceability

REQ-CHAT-20261209-006 -> MER-ACQ-020 -> WORK-000008 -> evidence (pending)

## Transitions

- 2026-12-09T18:37:12.966063+00:00 created in active by agent-dev-20261208223941-320244
- 2026-12-09T18:37:23.481764+00:00 active -> completed by agent-dev-20261208223941-320244
