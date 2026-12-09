# OpenFIGI adapter

Maps exchange tickers to Financial Instrument Global Identifiers through the OpenFIGI mapping API
v3: the instrument FIGI, the composite FIGI and the share-class FIGI, with name, security type
and market sector. Decision record:
[ADR-000206](../../../../../docs/decisions/ADR-000206-keyless-public-sources-and-the-warehouse.md);
requirement MER-ACQ-018.

## Running

```bash
meridian openfigi map IBM AAPL BRK.B                  # US composite (exchange code US) by default
meridian openfigi map VOD --exchange LN
meridian openfigi show IBM
```

## Rules

* **Tickers only.** CUSIP and ISIN values are refused before any request (they are recognised by
  their check digits). They are CGS data, and storing CGS identifiers in a database "may require"
  a CGS licence.
* **A ticker is not an identity over time** (MER-DATA-006). Answers are kept as dated snapshots in
  `ref.figi_observation`, one row per result, or one row with the warning for "No identifier
  found." A new snapshot is stored only when the answer differs from the last one. Nothing is
  written into the security master.
* Raw answers, gzip-compressed, are in `archive/openfigi/production/`.

## Limits, key and terms

Without a key: 25 mapping requests a minute with 10 tickers each. With a free key (stored with
`meridian keys set openfigi`, sent in the `X-OPENFIGI-APIKEY` header, never stored elsewhere): 250 a
minute with 100 each. Meridian uses half of each rate.

Bloomberg dedicates FIGIs to the public domain, and the metadata is under the MIT licence (terms
of 2018-11-27). The terms have no clause that makes use an acceptance of an agreement. The only
condition is that the FIGI and OpenFIGI marks must not suggest endorsement.
