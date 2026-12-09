# CFTC Commitments of Traders adapter

Weekly positions of traders in US futures markets, from the CFTC's Public Reporting Environment
(`publicreporting.cftc.gov`, Socrata SODA 2.1), anonymously. Decision record:
[ADR-000206](../../../../../docs/decisions/ADR-000206-keyless-public-sources-and-the-warehouse.md);
requirement MER-ACQ-016.

| Report | Futures only | Futures and options combined |
|---|---|---|
| Legacy | `6dca-aqww` | `jun7-fc8e` |
| Disaggregated | `72hh-3qpy` | `kh3c-gbw2` |
| Traders in Financial Futures (`tff`) | `gpe5-46if` | `yw9f-hn96` |
| Supplemental, index traders (`cit`) | — | `4zgm-a668` |

## Running

```bash
meridian cftc pull                                   # legacy, futures only: since the latest stored report, else 52 weeks
meridian cftc pull --report disaggregated --weeks 260
meridian cftc pull --report tff --since 2010-01-01  # backfill (the legacy report reaches 1986)
meridian cftc markets --search gold                  # stored contract markets and their codes
meridian cftc show 088691                            # recent reports of one market (gold)
```

## What is stored

* One row per report type, variant, contract market and report date in `mkt.cot_report`. The
  report date is the Tuesday the positions are as of. Every numeric field is kept in `positions`
  under the CFTC's own field name, typos included (`noncomm_postions_spread_all`,
  `change_in_noncomm_spead_all`, `swap__positions_short_all`); the text fields are kept in
  `attributes`.
* `available_at` is **estimated** (`available_basis = estimated`): three business days after the
  report date at 15:30 US Eastern, skipping federal holidays. That matches every holiday-delayed
  release on the CFTC's 2026 schedule. It does not model irregular events such as a lapse in
  appropriations or a closure ordered ad hoc. The CFTC keeps release dates for 13 months only.
* The CFTC does not revise published reports. If a row ever changes, or a release estimate is
  corrected, it is kept as a new row.
* Raw answers, gzip-compressed, are in `archive/cftc/production/`. A page of 2000 rows is about
  9 MB of JSON before compression.

## Limits and terms

No limit is published ("As long as you are not overusing the API, you should be able to use the
API without a token"). Meridian sends one request every two seconds, one at a time, and at most
1000 a day.

The data is in the public domain, and the CFTC asks for acknowledgement ("CFTC Commitments of
Traders") when it is used elsewhere. The terms have no clause that makes use an acceptance of
an agreement. The Socrata platform's own terms could not be read.
