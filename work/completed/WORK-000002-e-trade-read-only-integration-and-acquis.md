# WORK-000002: E*TRADE read-only integration and acquisition foundation

**Status:** completed
**Type:** FEATURE
**Request:** requests/processing/2026-12-08-we-re-going-to-start-with-etra-req-chat-20261208-002.md
**Requirements:** MER-ACQ-001, MER-ACQ-002, MER-ACQ-003, MER-ACQ-004, MER-ACQ-005, MER-ACQ-006, MER-ACQ-007, MER-ACQ-008, MER-ACQ-009, MER-ACQ-010, MER-ACQ-011, MER-ACQ-012, MER-ACQ-013
**Decision:** ADR-000204
**Evidence:** VER-000002
**Test-Suites:** meridian
**Test-Run:** 20261209T001142-381138

## Scope

The user pasted the data-acquisition specification and said "we're going to start with etrade for
now". In scope: Stage 1 foundation that E*TRADE needs (provider contract, shared rate limiter,
pause, jobs, provenance-keeping archive, licence registry, credential handling) and Stage 5
(read-only E*TRADE: credential check, OAuth sign-in lifecycle, accounts, balances, positions,
orders, transactions, quotes). Out of scope, planned in docs/architecture/12-data-acquisition.md:
the other sources, backfills, REST/MCP/dashboard, deletion lineage. No order placement exists.

## Implementation

- `pyproject.toml`: package `meridian` (Python 3.12, dependency `cryptography`), command `meridian`.
- `src/meridian/platform/`: `config` (data directory outside the repository, owner-only directories
  created level by level, atomic owner-only files), `secrets` (keyring via libsecret, environment
  override), `redaction`, `clock`, `ratelimit` (file-locked shared ledger per quota scope; spacing,
  windows, concurrency, 429 blocking and slow-down), `control` (pause), `http` (retries, backoff with
  jitter, Retry-After), `crypto` (AES-256-GCM, keyed hashes), `jobs`.
- `src/meridian/data/`: `licensing` (four-valued permissions), `archive` (content-addressed,
  manifest, idempotent, encrypted areas), `provider` (adapter contract, validation reports),
  `service` (the one entry point for interfaces).
- `src/meridian/data/providers/etrade/`: `oauth` (RFC 5849 HMAC-SHA1), `readonly` (guard),
  `session` (5-minute request token, midnight US Eastern expiry, 2-hour idle), `client`,
  `normalize`, `adapter` (licences, health, snapshot, quotes), `README.md`.
- `src/meridian/interfaces/cli/main.py`: `meridian` commands.
- Documentation and records: requirements `docs/requirements/data-acquisition.md` (MER-ACQ-001..013)
  and the verbatim specification; ADR-000204; `docs/architecture/12-data-acquisition.md`; D-07
  decided and D-11 interim in `11-risks-and-decisions.md`; `08-trading-and-risk.md` and
  `00-index.md` updated; suite `meridian` registered in `scripts/test_manifest.json`.

## Tests

- 92 tests in `tests/` (no network, no real credentials; E*TRADE simulated by `tests/fakes.py`):
  `test_oauth` (published HMAC-SHA1 example, RFC 5849 encoding, cross-check with oauthlib),
  `test_ratelimit`, `test_http`, `test_secrets_redaction`, `test_crypto_archive`, `test_licensing`,
  `test_etrade_session`, `test_etrade_readonly`, `test_etrade_snapshot`, `test_architecture`,
  `test_cli`.
- t2 run 20261209T001142-381138: PASS (devsys/structure, audits drift / doc_integrity / invariants,
  scripts/unit, meridian/unit).
- Live checks with the user's keys (read no account): sandbox key accepted by E*TRADE (request token
  issued); production key answered `consumer_key_rejected` (approval pending).
- Not run: the live sign-in and a live sandbox snapshot. They need the holder's E*TRADE sign-in in a
  browser; status BLOCKED / ENVIRONMENTAL (human step), recorded in the evidence.
- Packaging: `pip install --no-build-isolation -e .` into `build/venv` (ignored) and
  `build/venv/bin/meridian --help` / `etrade session` ran.

## Regression impact and documentation

- First application code: nothing existing depends on it. The framework is untouched except the
  test manifest entry; `scripts/unit` passed in the t2 run.
- Writes only under the data directory (`~/.local/share/meridian`), never in the repository.
  One defect found by the tests and fixed before completion: parent directories were created with
  the default mode; `ensure_private_dir` now creates each level owner-only, and the directory made
  by the earlier live check was restricted to the owner.
- Documentation: see Implementation. `docs/architecture/README.md` and `docs/README.md` (framework
  files) unchanged.

## Traceability

REQ-CHAT-20261208-002 -> MER-ACQ-001, MER-ACQ-002, MER-ACQ-003, MER-ACQ-004, MER-ACQ-005, MER-ACQ-006, MER-ACQ-007, MER-ACQ-008, MER-ACQ-009, MER-ACQ-010, MER-ACQ-011, MER-ACQ-012, MER-ACQ-013 -> WORK-000002 -> evidence (pending)

## Transitions

- 2026-12-09T05:11:18.230195+00:00 created in active by agent-dev-20261208223941-320244
- 2026-12-09T05:22:42.278946+00:00 active -> completed by agent-dev-20261208223941-320244
