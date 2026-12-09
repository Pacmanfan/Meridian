# ADR-000207: SEC EDGAR company data

**Status:** ACCEPTED (agent decision within the user's instruction of 2026-12-09, "Dod everything
you can possibly do while I'm out"; the live use waits for the user's decision A-4 and their
acceptance of the SEC site terms)
**Date:** 2026-12-09
**Work:** REQ-CHAT-20261209-004
**Requirements:** `docs/requirements/data-acquisition.md` MER-ACQ-020 (new), MER-ACQ-019 (applied)
**Builds on:** ADR-000206 (public sources, warehouse, binding terms)

## Context

SEC EDGAR is the primary source of company filings and the reported financial statements of US
issuers (specification section 3, SEC). It needs no account. Its access policy does impose rules
(research of 2026-12-09, sec.gov pages):

* a declared User-Agent: "Sample Company Name AdminContact@<sample company domain>.com". The
  research client, declaring no contact, was refused (HTTP 403) after five requests;
* "no more than 10 requests per second, regardless of the number of machines"; above it
  requests "may be limited for a brief period" until the rate has "dropped below the threshold for
  10 minutes";
* "By using this site, you are agreeing to security monitoring and auditing";
* reuse is free: "may be copied or further distributed ... without the SEC's permission", with
  trademark and no-endorsement limits.

The submissions API gives each filing's acceptance time in UTC. That is when the filing became
public, and it can be the evening before the official filing date (after 17:30 ET the date moves
to the next business day). The company-facts API repeats a fact once per filing that reported it,
with that filing's accession number and filing date, so restatements are visible. The bulk
archives (companyfacts.zip 1.43 GB, submissions.zip 1.58 GB) are the efficient way to load
everything.

## Decision

1. **A per-filer adapter now; bulk later.** `meridian sec pull <tickers or CIKs>` reads, for each
   filer, the submissions document (plus, on its first pull, the older history pages) and the
   company facts. Bulk archives are a stage 6 backfill, after the user's terms review (A-5) and
   with the uncompressed sizes measured against the disk budget.
2. **Nothing without the user.** The User-Agent is the user's own name or organisation and a
   contact e-mail, kept in the keyring (`meridian keys set sec`, checked for both parts, printable
   on one line). Meridian has no default and never invents one (decision A-4). The SEC terms
   bind by use, so the adapter declares them and no request goes out before
   `meridian terms accept sec` (MER-ACQ-019).
3. **Schema `edgar`** (migration 0004): `company_observation` (dated filer snapshots),
   `filing` (filer, accession, form, dates, acceptance time), `fact` (filer, taxonomy, tag,
   unit, period, accession, value rank, value, fiscal year/period of the filing, form, filing
   date, availability) and `concept` (labels; the only updatable table). The first three are
   append-only with the same "add only what differs from the latest row" rule as ADR-000206.
4. **Point in time.** A fact is available from its filing's acceptance time (`published`),
   joined by accession number. When that is unknown (a filing missing from the stored history),
   it is available from 22:00 US Eastern of the filing date (`estimated`), the end of EDGAR's
   normal filing day. *Amended 2026-12-09 (REQ-CHAT-20261209-005):* this was first described as
   never too early. The first live pull showed it is not a guaranteed bound: 55 of 6,851 Apple
   and Microsoft filings were accepted later, up to 112 days (paper filings, SEC notices and
   three Form 4s, none with XBRL). All 58,662 facts of that pull had a published acceptance
   time, so the estimate is a rare fallback, and research should prefer `published` rows. `meridian sec facts --as-of`
   shows, per period, the value public at that time, the first reported value and how many filings
   reported it.
5. **Every value kept.** Facts are keyed by filer, concept, unit, period and filing. Repeated
   identical facts are stored once. If one filing gives several values, each is kept with a
   `value_rank` and reported. The SEC's `frame` attribute is not stored, because it moves to the
   latest filing over time; the raw answer keeps it.
6. **Pacing and refusals.** Scope `sec` (both hosts): 5 requests a second, one in flight, a
   10-minute block after a throttling answer. An HTTP 403 pauses the provider and tells the user
   what to check. Identity or address is never changed to get around it.
7. **Transport:** answers sent with `Content-Encoding: gzip` (asked for with
   `Accept-Encoding: gzip`, as the SEC's sample headers do) are decoded in the HTTP transport. The
   archive keeps the provider's document; a damaged compressed body is retried like a network
   failure.

## Consequences

* When the user has done A-4 and accepted the terms, a watchlist of filers can be loaded with one
  command, for example 50 filers in about 150 requests (half a minute at 5 a second).
* Point-in-time fundamentals are available from about 2009, the XBRL era. Earlier and
  non-standard (extension or segment) data need the Financial Statement and Notes data sets later.
* The `estimated` availability is not a guaranteed bound (see decision 4), so research should
  prefer `published` rows.
* Verified live on 2026-12-09, after the user stored the User-Agent (A-4) and accepted the SEC
  terms: 8 requests for Apple and Microsoft, 6,851 filings, 58,662 facts, no validation issue.

## Rejected

* **A default or generated User-Agent** — the SEC asks for the operator's identity, and making one
  up is misrepresentation.
* **Using `filed` dates for availability** — a filing accepted at 18:08 ET is public that evening
  but carries the next day's date. The reverse error, treating a date as available at its
  midnight, would be up to 22 hours too early.
* **Storing `frame` with each fact** — it moves between filings, so a stored copy goes stale.
* **Bulk archives first** — 3 GB of downloads before the user has reviewed the terms (A-5) and
  before the uncompressed size is known.
