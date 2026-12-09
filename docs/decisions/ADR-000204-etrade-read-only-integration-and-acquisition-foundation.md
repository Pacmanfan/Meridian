# ADR-000204: E*TRADE read-only integration and the acquisition foundation

**Status:** ACCEPTED (the user chose E*TRADE on 2026-12-08: "I already have an etrade account",
then "we're going to start with etrade for now"; the technical choices below are agent defaults
open to review)
**Date:** 2026-12-08
**Work:** REQ-CHAT-20261208-002
**Requirements:** `docs/requirements/data-acquisition.md` MER-ACQ-001..013 (new);
`docs/requirements/platform.md` MER-SEC-003, MER-DATA-004, MER-DATA-009, MER-TRADE-001 (applied)
**Amends:** Phase 0 decision register `docs/architecture/11-risks-and-decisions.md` D-07 (decided),
D-11 (interim)

## Context

The Phase 0 proposal left the broker open (D-07) and planned no application code before the user's
review. The user then supplied a data-acquisition specification and asked to start with E*TRADE,
where they already hold an account and have an Individual Consumer Key: the sandbox key is active,
the production key awaits E*TRADE's approval. The keys are in the desktop keyring.

What E*TRADE's API reference documents (https://apisb.etrade.com/docs/api/, read 2026-12-08):
OAuth 1.0a with HMAC-SHA1 only; `oauth_callback` always `oob`; a request token valid five minutes;
an access token that ends at midnight US Eastern time and is inactivated after two hours idle; GET
calls for the account list, balances, portfolio, orders and transactions (two years of history)
and quotes (25 symbols, 50 with an override). It publishes no rate limit and says nothing about
how the sandbox answers. The live check of this work found that the OAuth calls for the sandbox
key are served by `api.etrade.com` and the data calls by `apisb.etrade.com`.

PostgreSQL, the job queue and the web application of the Phase 0.5 plan do not exist yet.

## Decision

1. **E*TRADE is the broker (D-07 decided), read-only for now.** This workstream reads accounts,
   balances, positions, orders, transactions and quotes. Order entry is out of scope until Phase 5
   and the live-trading rules of MER-TRADE-001 apply then.
2. **Read-only is enforced in code, not by convention.** Every E*TRADE request passes a guard
   that admits only GET requests over HTTPS to `api.etrade.com` / `apisb.etrade.com` on an
   allow-list of documented read paths, before any network traffic. No order request type exists
   in the code; a test fails if one appears.
3. **The first application code** is the package `src/meridian/` laid out as in section 1.8 of the
   architecture overview (D-02 default): `platform/` (configuration, secrets, redaction, clock,
   rate limiting, pause control, HTTP, encryption, job records), `data/` (licence registry, raw
   archive, provider contract, the acquisition service, `providers/etrade/`) and
   `interfaces/cli/`. Python 3.12, standard library plus `cryptography`. Interfaces call only
   `meridian.data.service`; dependency rules are checked by `tests/test_architecture.py` until
   they are declared as invariants through a process-change request.
4. **Credentials stay in the desktop keyring** (freedesktop Secret Service through libsecret),
   with environment variables as an explicit override. This replaces D-11's database store until
   the database exists; D-11 is revisited at Phase 0.5. Access and request tokens are kept in the
   keyring too; only the non-secret session times are files.
5. **The session lifecycle is modelled explicitly** (absent, active, idle, expired, invalid).
   An idle session is renewed before use; an E*TRADE rejection triggers one renewal, then marks
   the session invalid. Expiry is computed as the next US Eastern midnight with the time-zone
   database, so daylight-saving changes are handled. Sign-in is two commands
   (`meridian etrade login`, `meridian etrade verify CODE`) because E*TRADE requires the holder
   to sign in in a browser.
6. **One rate-limit manager for all providers**: a JSON ledger per quota scope under the data
   directory, changed under an exclusive file lock, so all processes share one budget. E*TRADE
   publishes no limit, so the specification's default applies — one request every two seconds,
   one in flight — plus a budget of 2000 requests a day. A 429 blocks the scope for `Retry-After`
   (or 60 s) and doubles the spacing, which recovers after 20 successes.
7. **Interim storage until PostgreSQL exists**: raw responses in a content-addressed archive with
   an append-only JSON-lines manifest; normalized snapshots as documents; jobs as JSON files.
   Brokerage data lives in its own area, encrypted with AES-256-GCM under a broker-data key held
   in the keyring; account numbers and keys are replaced by keyed hashes and masked numbers. The
   data directory is outside the repository (`~/.local/share/meridian` by default), owner-only.
   At Phase 0.5 these move into the database tables of the schema; the archive format carries a
   version for that migration.
8. **Licence registry with four-valued permissions.** Unknown is never Allowed. E*TRADE account
   data has retention Conditional (local, encrypted, never redistributed — the holder's own
   records, kept as the holder directed); every other use is Unknown because E*TRADE's API
   agreement has not been reviewed. Quotes have every use Unknown, so they are shown but not
   archived.

## Consequences

* The holder must sign in once per day (and within five minutes of starting) before any account
  read; unattended account collection is not possible with E*TRADE, as the Phase 0 broker research
  found.
* Losing the broker-data key from the keyring makes the encrypted archive unreadable: the keyring
  must be backed up with the data.
* Until the production key is approved (E*TRADE answered `consumer_key_rejected` on 2026-12-08),
  only the sandbox can be used.
* The file-based ledger, job records and archive are interim and are replaced by the database at
  Phase 0.5; the interfaces above them (`RateLimiter`, `JobStore`, `RawArchive`) are kept.

## Rejected

* **An OAuth library** (for example `requests-oauthlib`): one more dependency for about forty lines
  that are tested against the published OAuth example and an independent implementation.
* **Credentials in a configuration file or `.env`** in the repository: the repository is public.
* **Starting PostgreSQL for this slice**: D-01 is not yet approved, and a few files per snapshot
  do not need it.
* **Archiving quotes**: the market data terms are unknown (MER-ACQ-006).
