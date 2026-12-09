# BLS adapter

Time series from the Bureau of Labor Statistics Public Data API: CPI, PPI, employment, earnings,
productivity and any other BLS series by its identifier. Decision record:
[ADR-000206](../../../../../docs/decisions/ADR-000206-keyless-public-sources-and-the-warehouse.md);
requirements MER-ACQ-017 and MER-ACQ-019.

**Status:** verified live on 2026-12-09. The user accepted the terms and ran `meridian bls pull`:
one version 1 request returned the 7 starter series for 2017–2026, 750 observations. October 2025
is stored as BLS's `-` marker with its footnote ("Data unavailable due to the 2025 lapse in
appropriations") for CPI, core CPI and the unemployment rate.

## Before the first run: the terms

BLS's terms (https://www.bls.gov/bls/blsterms.htm) say "Access to or use of BLS.gov services or its
content constitutes acceptance to this Agreement". Meridian does not accept terms for you. Every
BLS job fails before sending anything until you have read the terms and run:

```bash
meridian terms accept bls     # records the terms address and the date in state/terms-accepted.json
```

The terms are public-domain friendly. When you show derived figures, cite BLS and the date the
data were retrieved, state that "BLS.gov cannot vouch for the data or analyses derived from these
data after the data have been retrieved from BLS.gov", and do not present modified figures as
BLS data.

## Running

```bash
meridian bls pull                                     # the starter set, the last 10 years (20 with a key)
meridian bls pull --series CUSR0000SA0 --start-year 2000
meridian bls show LNS14000000                         # latest value per month, with revision counts
```

The starter set: `CUSR0000SA0` (CPI-U), `CUSR0000SA0L1E` (core CPI-U), `WPSFD4` (PPI final demand),
`LNS14000000` (unemployment rate), `CES0000000001` (nonfarm payrolls), `CES0500000003` (average
hourly earnings) and `PRS85006092` (labour productivity).

## Versions and the key

Without a key Meridian uses version 1: 25 queries a day, 25 series and 10 years per query. With a
free registration key it uses version 2: 500 queries a day, 50 series and 20 years. Store the key
with `meridian keys set bls` (hidden prompt, desktop keyring). The key goes only into the request
body; it is never archived, logged or shown. Meridian uses half of each published rate.

## What is stored

* `macro.series` (one row per series; Meridian's own titles for the starter set) and
  `macro.observation` (period, value or the marker BLS sent instead, e.g. `-`, and footnotes).
* The API returns no vintages and no release times. `available_at` is the moment Meridian received
  the value (`available_basis = observed`). A value that differs from the latest stored one is
  added as a new row, so revisions accumulate from the first pull.
* Annual and semi-annual averages (`M13`, `Q05`, `S03`) are not stored.
* Raw answers, gzip-compressed, are in `archive/bls/production/`.
