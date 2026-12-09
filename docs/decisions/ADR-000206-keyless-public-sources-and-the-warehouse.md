# ADR-000206: Keyless public sources and the warehouse

**Status:** ACCEPTED (agent decision within the user's instruction of 2026-12-09, "Dod everything
you can possibly do while I'm out", for the Stage 2 sources that need no account; the user's
review of the provider terms, decision A-5, is still open)
**Date:** 2026-12-09
**Work:** REQ-CHAT-20261209-003
**Requirements:** `docs/requirements/data-acquisition.md` MER-ACQ-015 .. MER-ACQ-019 (new)
**Builds on:** ADR-000204 (acquisition foundation), ADR-000205 (PostgreSQL, disk budget)

## Context

Stage 2 of the acquisition plan (`docs/architecture/12-data-acquisition.md` section 12.4) adds the
public sources. With the database running (ADR-000205), the sources that need neither an account
nor a key nor personal contact details can be built and used now; the others wait for the user's
decisions A-3 (free accounts and keys) and A-4 (the SEC contact). The provider facts below were
researched on 2026-12-09 from the providers' own pages and, where noted, from live answers.

| Source | Access without an account | Published limit | Terms |
|---|---|---|---|
| CFTC Commitments of Traders (publicreporting.cftc.gov, SODA 2.1) | yes, anonymous | none published ("As long as you are not overusing the API") | public domain, acknowledgement requested; no acceptance clause |
| BLS Public Data API | version 1 without registration (25 queries a day, 25 series, 10 years); version 2 with a free key | 50 requests per 10 s | public domain; "Access to or use of BLS.gov services or its content constitutes acceptance to this Agreement" |
| OpenFIGI mapping API v3 | yes (25 requests a minute, 10 identifiers each); a free key raises it to 250 and 100 | as stated | FIGIs dedicated to the public domain, metadata MIT; no acceptance clause (terms of 2018-11-27) |
| FRED / ALFRED | no: every call needs a key (A-3) | 120 requests a minute | **"Use the FRED® API in connection with storing, caching, or archiving any portion of the FRED® Services or FRED® Content ... or incorporating any FRED® Content in any database" is prohibited** (fred.stlouisfed.org/legal, present since mid-2024), as is use in "the development or training of any ... machine learning" |
| SEC EDGAR | yes, but the `User-Agent` must name a person or company and an e-mail address (A-4) | 10 requests a second | public; redistribution conditional |
| BEA | no: a UserID key (A-3) | 100 requests, 100 MB, 30 errors a minute | public |
| FINRA | no: an API account (A-3); the website's terms forbid building a database from downloaded files and any AI use of them | per account | API terms accepted at account creation |

## Decision

1. **Three sources now: CFTC, BLS and OpenFIGI**, each an adapter package under
   `src/meridian/data/providers/` with its licence entry and README. Shared code
   (`src/meridian/data/public.py`) gives them one environment, `production`, a job frame and the
   raw archive; nothing in it is vendor-specific. SEC, BEA, FINRA and the keyed providers wait
   for A-3 and A-4.
2. **FRED is not built** while its terms prohibit storing its content: a FRED adapter would
   exist to build a vintage archive, which is exactly what is prohibited. The licence position
   is Prohibited for retention, model training and redistribution, not Unknown. The user decides
   (new decision A-7) between asking the St. Louis Fed for written consent, taking the same series
   from their original publishers (BLS now; BEA, the Treasury and the Federal Reserve Board
   later), or display-only use without storage.
3. **The warehouse** (`src/meridian/data/warehouse.py`, migration 0003): schema `macro` with
   `macro.series` and `macro.observation`; `mkt.cot_report`; `ref.figi_observation`. The fact
   tables are append-only (the triggers of migration 0001 and the application role's grants:
   SELECT and INSERT; UPDATE on `macro.series` labels only). A row is inserted unless its
   content equals the latest stored row for the same key, in the same statement, so refetching
   adds nothing and a revision — also a change back to an earlier value — is a new row.
   Provider-specific position fields of the COT reports are kept as a `jsonb` document under
   the CFTC's names (typos included) rather than as some 130 columns per report type.
4. **Time.** Each row has `observed_at` (when Meridian received it) and `available_at` with
   `available_basis`: `published` when the provider states the release time, `estimated` when
   Meridian derives it (COT: the first Friday after the report date, 15:30 US Eastern; the CFTC
   keeps release dates for 13 months only), `observed` when nothing better is known (BLS returns
   no release times or vintages, so Meridian's own observations are the vintages).
5. **Raw answers are archived gzip-compressed** (level 6, fixed header time so equal content
   compresses identically) under `archive/<provider>/production/`, not encrypted (public data);
   broker data stays encrypted and uncompressed (ADR-000204).
6. **Terms that bind by use need the user.** BLS's terms make any use an acceptance of its
   agreement, and the specification forbids accepting terms on the user's behalf. An adapter
   declares such terms (`binding_terms`); its jobs fail before any request until the user runs
   `meridian terms accept <provider>`, which records the terms address and the date in
   `state/terms-accepted.json`. CFTC and OpenFIGI terms have no such clause and were used for
   the live pilot.
7. **OpenFIGI: tickers only.** CUSIP and ISIN inputs, recognised by their check digits, are
   refused: they are CGS data, and storing them "may require" a CGS licence. A ticker answer is a
   dated observation (`ref.figi_observation`), never written into the security master, because a
   ticker is not an identity over time (MER-DATA-006).
8. **Request methods.** BLS queries and OpenFIGI mappings are POSTs that change nothing at the
   provider. They are the only non-GET requests in Meridian; the E*TRADE guard and its test still
   admit only GET (MER-ACQ-010).
9. **Request pacing** (MER-ACQ-002): CFTC one request every 2 s, at most 1000 a day, pages of
   2000 rows (about 4.7 KB each); BLS half of the published rates in scopes `bls-v1` / `bls-v2`;
   OpenFIGI half of 25 or 250 a minute.
10. **Command line:** `meridian cftc pull|markets|show`, `meridian bls pull|show`,
    `meridian openfigi map|show`, `meridian terms show|accept`, `meridian data summary`.

## Consequences

* The COT history of the three main reports is collected weekly from now on; 52 weeks were
  loaded in the pilot. A longer backfill (the legacy report reaches 1986) is a command away and
  within the disk budget.
* BLS data arrives once the user accepts its terms; without a key, 25 queries a day cover the
  starter set (seven series, ten years) in one query.
* Macro series that the plan expected from FRED/ALFRED (yields, the Fed funds rate, GDP vintages)
  have no source until decision A-7.
* Release times of COT history are estimates and labelled so; backtests that need exact
  availability treat `estimated` as such.

## Rejected

* **Typed columns for every COT field** — four report types, two variants and about 130 fields
  each, several misspelt upstream; one `jsonb` document keeps them all and the key columns stay
  typed.
* **Building a FRED adapter now and storing "temporarily"** — the prohibition covers caching too.
* **Running BLS live for the pilot** — that would accept its agreement for the user.
* **Upserting the latest values** — it would destroy the revision history the research needs.
