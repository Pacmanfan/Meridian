# SEC EDGAR adapter

Company filings and XBRL financial-statement facts from the SEC's data.sec.gov APIs. Decision
record: [ADR-000207](../../../../../docs/decisions/ADR-000207-sec-edgar-company-data.md);
requirements MER-ACQ-019 and MER-ACQ-020.

**Status:** verified live on 2026-12-09. The user's first pull, `meridian sec pull AAPL MSFT`, made 8
requests and stored 6,851 filings and 58,662 facts, every fact with a published acceptance time.

## Before the first run

1. **Declare who you are.** The SEC asks every automated client to send a User-Agent naming the
   operator, a person or an organisation, and a contact e-mail, for example
   `Sample Company Name AdminContact@example.com`. Meridian never makes one up. Store yours in the
   desktop keyring; it is personal data, so it is never written to a file in this public
   repository:

   ```bash
   meridian keys set sec          # hidden prompt; checked for a name and an e-mail address
   ```

2. **Accept the SEC site terms.** sec.gov says "By using this site, you are agreeing to security
   monitoring and auditing". Read https://www.sec.gov/privacy, then:

   ```bash
   meridian terms accept sec
   ```

## Running

```bash
meridian sec pull AAPL MSFT 1067983          # tickers or CIKs: filings and XBRL facts
meridian sec pull AAPL --no-facts            # filings only
meridian sec filings AAPL --form 10-K
meridian sec facts AAPL Revenues             # per period: the value now, first reported, number of filings
meridian sec facts AAPL Revenues --as-of 2020-01-01T00:00:00Z   # only what was public then
meridian sec facts AAPL EntityCommonStockSharesOutstanding --taxonomy dei --unit shares
```

On a filer's first pull, Meridian also fetches its older filing-history pages so that every
filing has an acceptance time. Later pulls read only the recent page unless `--all-pages` is
given. Tickers are resolved with the SEC's `company_tickers.json`. The SEC writes share classes
with a hyphen, so `BRK.B` is looked up as `BRK-B` and the job notes it.

## What is stored (schema `edgar`, migration 0004)

* `company_observation`: name, tickers, exchanges, SIC industry, fiscal year end and former
  names, as dated snapshots.
* `filing`: one row per filer and accession number, with form, filing date, period of report and
  **acceptance time (UTC)**. That is when the filing became public, and it is the
  point-in-time anchor.
* `fact`: every XBRL fact, one row per concept, unit, period and **filing**. A value restated in
  a later 10-K/A or 10-K is a new row; the original stays. `available_at` is the acceptance time
  of the filing (`published`). When that is unknown it is 22:00 US Eastern of the filing date
  (`estimated`), the end of EDGAR's normal filing day. That is not a guaranteed bound: in the first
  live pull, 55 of 6,851 filings were accepted later (paper filings, SEC notices and three Form 4s;
  none with XBRL), so research should prefer `published` rows. If one filing gives a
  fact several values, each is kept (`value_rank`) and the job reports it. The SEC's `frame` field
  is not stored, because the SEC moves it to the latest filing; the raw answer keeps it.
* `concept`: labels and descriptions of the XBRL concepts.
* Raw answers, gzip-compressed, are in `archive/sec/production/`.

The XBRL APIs contain standard-taxonomy facts for the whole entity only: no company extensions
and no segment breakdowns.

## Limits

The SEC allows at most 10 requests a second from all of a user's machines together. Meridian
sends 5 a second, one at a time. After a throttling answer it waits 10 minutes, as the SEC asks.
A refusal (HTTP 403, usually a User-Agent the SEC does not accept) pauses all SEC requests and
says so. Fix the User-Agent, then run `meridian acquisition resume --provider sec`. Meridian never
changes its address or identity to get around a refusal.

## Terms

SEC information "may be copied or further distributed ... without the SEC's permission", and
filing content is "free to access and reuse". For redistribution: do not use the SEC seal or
logos, do not imply SEC affiliation or approval, and cite the SEC.
