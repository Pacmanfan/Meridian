# Historical US equity market data providers for an individual, self-hosted research platform (state as of 2026-12-08)

Reading notes for the report writer:
- Every page cited below was read on 2026-12-08 unless a different capture date is given.
- "UNVERIFIED" means the claim was not confirmed on a primary (provider-owned) page in this session. "Via search snippet" means the provider page surfaced in a search result summary but was not opened directly.
- Pages that could not be read at all: `data.nasdaq.com` product pages (JavaScript-only / 404), `databento.com/pricing` (JavaScript-only), all Financial Modeling Prep pages (HTTP 403), Interactive Brokers campus pages (HTTP 403), `stooq.com/db/h/` (empty response), `quantstart.com` (DNS failure).
- Scope: US-listed equities (NYSE, NASDAQ, NYSE American). Analyst ratings / estimates are out of scope. Licence facts are limited to what plan and pricing pages state.

## 1. Daily OHLCV history depth and delisted-security coverage, per provider

### Takeaway
Four sources both publish a price an individual can pay and explicitly include delisted securities with multi-decade daily history: Sharadar (from December 1997), Norgate Data Platinum/Diamond (from 1990 / 1950), Massive (from September 2003) and EODHD (oldest US series from 1962, but pre-2018 delistings are end-of-day only). Tiingo, Alpha Vantage, Alpaca, Interactive Brokers, Stooq and Yahoo are weak or unconfirmed on dead securities.

### Cited Findings

**Massive (formerly Polygon.io)**
- Plan history windows: Basic 2 years, Starter 5 years, Developer 10 years, Advanced "20+ years" — [Massive stocks data](https://massive.com/stocks-data)
- Reference ticker records "date back to September 10, 2003"; Stocks Basic gets 2 years of that history, all paid plans get all history — [Massive all-tickers docs](https://massive.com/docs/rest/stocks/tickers/all-tickers)
- Day-aggregate flat files also start September 10, 2003; not on Basic; Starter 5 years, Developer 10 years, Advanced and Business all history (via search snippet of the docs page) — [Massive day aggregates flat file docs](https://massive.com/docs/flat-files/stocks/day-aggregates.md)
- Universe stated as "32,345+ active and delisted tickers"; delisted tickers keep their full history; coverage described as 18 major exchanges, three FINRA TRFs and the OTC Reporting Facility — [Massive stocks data](https://massive.com/stocks-data)
- Delisted tickers "stay", are "marked inactive rather than removed"; bars, trades, quotes, reference details and corporate actions remain available for the trading period; must query with `active=false` — [Massive KB: delisted tickers](https://massive.com/knowledge-base/article/what-does-polygon-do-with-delisted-tickers)

**Tiingo**
- Pricing page states "30+ Years" of EOD price history on both Starter and Power — [Tiingo pricing](https://www.tiingo.com/about/pricing)
- Product page states "60+ Years; Data going back from 1962"; coverage figure is inconsistent on the same page ("over 65,000 Equities, Mutual Funds, and ETFs" vs "80,000+ tickers" including Chinese A-shares); exchanges NYSE, NYSE Arca, NYSE American, NASDAQ, BATS/CBOE, IEX, OTC — [Tiingo EOD product page](https://www.tiingo.com/products/end-of-day-stock-price-data)
- Delisted: "Tiingo supports delisted data for tickers that have not yet been recycled"; "As Tiingo expands, we will expand the offering into even older delisted data" — [Tiingo symbology appendix](https://www.tiingo.com/documentation/appendix/symbology)

**EODHD (EOD Historical Data)**
- Paid plans: "30+ yrs" EOD history; free plan 1 year — [EODHD pricing](https://eodhd.com/pricing)
- "the oldest US common stocks we hold begin on 2 January 1962" (IBM.US from 1962-01-02, AAPL.US from 1980-12-12) — [EODHD EOD API docs](https://eodhd.com/financial-apis/api-for-historical-data-and-volumes)
- Delisted data availability depends on delisting year: delisted before 2018 = EOD only; after 2018 = EOD, fundamentals, dividends, splits; after 2021 = also intraday. Delisted tickers "keep their full history up to the delisting date". No exact count; "the US list alone returns tens of thousands of symbols" — [EODHD delisted data docs](https://eodhd.com/financial-apis/delisted-stock-companies-data-2)
- EODHD's own pages give inconsistent delisted counts: "26,000+ US stock tickers (mostly from Jan 2000)" on one landing page, "11,000+" on a FAQ page, "more than 12,000" in an older blog post (via search snippets) — [EODHD delisted landing page](https://eodhd.com/financial-apis/landing-delisted/); [EODHD FAQ](https://eodhd.com/financial-academy/financial-faq/historical-stock-prices-for-delisted-companies)

**Sharadar (now sold direct at sharadar.com; historically via Nasdaq Data Link)**
- Stock prices table (legacy code SEP), fund prices (SFP), tickers table: history from December 1997; fundamentals (SF1), actions, events, S&P 500 constituents from January 1998; daily metrics from December 1998 — [Sharadar bundle](https://sharadar.com/bundle)
- Stocks table "Current count of 21,000 tickers"; funds table "Current count of 10,000 tickers"; fundamentals for "nearly 18,000 active and delisted US public companies" — [Sharadar bundle](https://sharadar.com/bundle)
- Stocks table covers "active and delisted US public stocks", including secondary share classes and non-common equity such as preferred stock; end-of-day history starts 1997-12-31 — [Sharadar stocks table docs](https://sharadar.com/docs/stocks); [Sharadar tickers table docs](https://sharadar.com/docs/tickers)
- Self-description: "Active and delisted coverage extends back to the 90s"; "nearly completely free of survivorship bias" — [Sharadar home](https://www.sharadar.com/)

**Norgate Data**
- Silver: last 10 years, no delisted. Gold: last 20 years, no delisted. Platinum: back to 1990 with delisted. Diamond: back to 1950 with delisted. History extent for delisted applies to "select" delisted security types — [Norgate stock market packages](https://norgatedata.com/stockmarketpackages.php)
- "25222 delisted securities from the start of 1950 to Sep 2022"; "There is no claim that the database for Delisted is 'complete'", especially for the 1950s and early 1960s — [Norgate data content tables](https://norgatedata.com/data-content-tables.php)
- Exchanges: Nasdaq, NYSE, NYSE American as majors, plus NYSE Arca, Cboe BZX, IEX, Texas Exchange; regional exchanges excluded; OTC optional add-on — [Norgate data content tables](https://norgatedata.com/data-content-tables.php)

**Alpha Vantage**
- `TIME_SERIES_DAILY`: "covering 25+ years of historical data", raw (as-traded); free keys get only the latest 100 data points (`outputsize=compact`); full history requires a premium key — [Alpha Vantage documentation](https://www.alphavantage.co/documentation/)
- A list of delisted symbols with `delistingDate` is available via `LISTING_STATUS&state=delisted` (third-party description) — [Macroption on Alpha Vantage delisted](https://www.macroption.com/alpha-vantage-delisted-stocks/)

**Financial Modeling Prep (FMP)** — primary pages returned HTTP 403; figures below are from a third-party transcription dated 2026-10-28 and from search snippets of FMP's own pricing page
- Starter: up to 5 years of history, US coverage; Premium: up to 30 years; Ultimate: global coverage, bulk delivery — [apis.io transcription of FMP pricing, captured 2026-10-28](https://apis.io/plans/financial-modeling-prep/financial-modeling-prep-plans-pricing/)

**Databento**
- `EQUS.SUMMARY` offers OHLCV-1d consolidated end-of-day prices "across all exchanges and ATSs" (via search snippet) — [Databento catalog EQUS.SUMMARY](https://databento.com/catalog/us-equities/EQUS.SUMMARY/stocks/AAPL)
- Standard plan at launch (January 13, 2025) included "7 years of OHLCV history", 12 months of L0/L1 history, 1 month of L2/L3 history — [Databento US Equities launch post](https://databento.com/blog/introducing-databento-us-equities)
- `EQUS.MINI` schemas: MBP-1, BBO, TBBO, Trades, OHLCV-1s/1m/1h/1d, Definitions — [Databento EQUS.MINI docs](https://databento.com/docs/venues-and-datasets/equs-mini)

**Alpaca market data**
- Historical depth for equities: "Since 2016" on both the free Basic plan and Algo Trader Plus — [Alpaca market data overview](https://docs.alpaca.markets/docs/about-market-data-api)

**Interactive Brokers (TWS API)**
- Unavailable historical data explicitly includes "Securities that are no longer trading"; also "Historical data for securities which move to a new exchange will often not be available prior to the time of the move" — [IBKR TWS API historical limitations](https://interactivebrokers.github.io/tws-api/historical_limitations.html)

**Stooq**
- No programmatic bulk access; zipped CSV directories downloaded manually after a CAPTCHA; US daily ASCII set about 333 MB zipped, more than 1.4 GB unzipped; files laid out as `data/daily/us/nasdaq stocks/1/aapl.us.txt` (third-party descriptions via search snippets) — [MSSQLTips on Stooq](https://www.mssqltips.com/sqlservertip/6963/download-stooq-historical-stock-price-volume-data-sql-server/); [QuantStart on Stooq](https://www.quantstart.com/articles/an-introduction-to-stooq-pricing-data)

**Yahoo Finance (unofficial route via yfinance)**
- yfinance users report `YFRateLimitError` ("Too Many Requests"); Yahoo blocks IPs temporarily after bursts; limits are undocumented — [yfinance GitHub discussion 2431](https://github.com/ranaroussi/yfinance/discussions/2431)
- A practitioner article is titled "When Yahoo Finance doesn't have de-listed tickers needed" (title only; article not opened) — [R-bloggers](https://r-bloggers.com/?p=226609)

**Additional strong-fit candidate: FirstRate Data (one-off purchase)**
- "A dataset purchase is a one-off payment with no rebilling"; one month of free updates included; delivered as zipped CSV, one file per ticker and timeframe; delisted tickers included "where we can source them" and explicitly not the complete universe since 2000 — [FirstRate Data FAQ](https://firstratedata.com/about/faq)
- 16,272 tickers including over 7,000 delisted, from January 2000 (as of August 2026); 1-minute, 5-minute, 30-minute, 1-hour and daily bars (via search snippet) — [FirstRate Data home](https://firstratedata.com/)

**Reference point not available to individuals: CRSP**
- Access is described by universities as running through an institutional WRDS subscription for current students, faculty and staff; no individual price is published — [McMaster University Library on CRSP](https://library.mcmaster.ca/databases/crsp); [CRSP Data on WRDS](https://wrds-www.wharton.upenn.edu/documents/1452/CRSP_Data_on_WRDS.pdf)

### Inferences
- For history back to roughly 1998-2000 with dead names, only Sharadar (full-history tier), Norgate Platinum/Diamond and EODHD reach far enough; Massive cannot go before 10 September 2003 on any plan.
- Massive's plan windows are rolling: in December 2026 the $29 Starter plan reaches only to about December 2021 and the $79 Developer plan to about December 2016, so a one-off full-history archive needs the $199 Advanced plan for at least one month.
- Alpaca (2016 start) and Databento (7 years of OHLCV in the Standard plan) are unsuited as the primary source for long event studies; they are better seen as recent-history or intraday supplements.
- EODHD's delisted coverage before 2018 has prices but no splits/dividends or fundamentals feeds, which limits how far back locally computed adjustments can be trusted for dead names.

### Gaps
- Tiingo: no page states how many delisted tickers are covered or from when; ticker recycling means some dead names are missing by design. Number not found.
- FMP: daily history depth, delisted coverage and endpoint details could not be confirmed on a primary page (all FMP URLs returned HTTP 403).
- Databento: the first available date of `EQUS.SUMMARY` / `EQUS.MINI` and whether delisted symbols are retained were not stated on the pages read.
- Stooq: whether the US set includes delisted tickers and how prices are adjusted could not be confirmed (stooq.com returned an empty page; QuantStart unreachable).
- Yahoo: no primary Yahoo statement on delisted-ticker availability or permitted automated use was retrieved.
- Alpha Vantage: whether full price history is retrievable for delisted symbols was not confirmed.

## 2. Unadjusted prices plus events for local adjustment, versus back-adjusted-only series

### Takeaway
Massive, Sharadar, EODHD, Tiingo, Alpaca, Alpha Vantage (premium) and Databento all deliver as-traded prices plus split and dividend events, so adjustments can be computed locally. Norgate delivers pre-computed adjustment variants (including unadjusted) but its FAQ does not list splits and dividends as separate event tables.

### Cited Findings
- Massive: aggregates return `"adjusted": true` (split-adjusted) by default; passing `false` returns as-printed prices — [Massive stocks data](https://massive.com/stocks-data)
- Massive: "All stock Flat Files contain unadjusted data" (via search snippet) — [Massive flat files overview](https://massive.com/docs/flat-files/stocks/overview.md)
- Massive splits endpoint: fields `execution_date`, `split_from`, `split_to`, `adjustment_type`, `historical_adjustment_factor`; "Records date back to October 25, 1978"; all history on Starter and above, 2 years on Basic; docs describe multiplying the unadjusted price by the factor of the first split after date D — [Massive splits docs](https://massive.com/docs/rest/stocks/corporate-actions/splits)
- Massive dividends endpoint: `cash_amount`, `split_adjusted_cash_amount`, declaration/ex/record/pay dates, `frequency`, `distribution_type`, `historical_adjustment_factor`; "Records date back to January 15, 2000" — [Massive dividends docs](https://massive.com/docs/rest/stocks/corporate-actions/dividends)
- Conflict: the Massive marketing page says corporate actions (splits, dividends, IPOs) "go back to 2008", while the endpoint docs say 1978 (splits) and 2000 (dividends) — [Massive stocks data](https://massive.com/stocks-data); contradicted by [Massive splits docs](https://massive.com/docs/rest/stocks/corporate-actions/splits)
- Massive stores dividends "as paid rather than restated"; aggregate bars are split-adjusted by default — [Massive KB: ticker changes and acquisitions](https://massive.com/knowledge-base/article/how-does-massive-handle-ticker-changes-and-acquisitions)
- Sharadar stocks table: `open/high/low/close` and `volume` are split-adjusted ("Not adjusted for cash dividends or spinoffs"); `closeadj` is "adjusted for stock splits, stock dividends, cash dividends and spinoffs"; `closeunadj` is "not adjusted for stock splits, stock dividends, cash dividends or spinoffs". Unadjusted and fully adjusted full OHLCV "require full imputation ... as described in FAQs" — [Sharadar stocks table docs](https://sharadar.com/docs/stocks)
- Sharadar actions table carries `split`, `dividend`, `spinoff`, `spinoffdividend` events with values (dividend value is "as adjusted for stock splits and stock dividends") — [Sharadar actions docs](https://sharadar.com/docs/actions)
- EODHD: open, high, low, close are "the prices as they printed on the tape that day, with no adjustment for anything"; `adjusted_close` is adjusted for splits and dividends; "The volume field is adjusted for splits only" — [EODHD EOD API docs](https://eodhd.com/financial-apis/api-for-historical-data-and-volumes)
- EODHD: splits and dividends are separate feeds and bulk types (`type=splits`, `type=dividends`) — [EODHD bulk API docs](https://eodhd.com/financial-apis/bulk-api-eod-splits-dividends)
- Tiingo EOD endpoint returns raw `open/high/low/close/volume`, adjusted `adjOpen/adjHigh/adjLow/adjClose/adjVolume`, plus `divCash` (dated on the ex-date) and `splitFactor`; adjustment follows CRSP methodology and "incorporates both split and dividend adjustments" — [Tiingo EOD docs](https://www.tiingo.com/documentation/end-of-day)
- Alpaca bars: `adjustment` accepts `raw` (default), `split`, `dividend`, `spin-off`, `all` — [Alpaca stock bars reference](https://docs.alpaca.markets/reference/stockbars)
- Alpha Vantage: `TIME_SERIES_DAILY` is raw as-traded; `TIME_SERIES_DAILY_ADJUSTED` (premium) returns raw OHLCV, "adjusted close values, and historical split/dividend events"; intraday defaults to `adjusted=true` with `adjusted=false` for raw — [Alpha Vantage documentation](https://www.alphavantage.co/documentation/)
- Databento: prices in `EQUS.SUMMARY` "are unadjusted for any splits or dividends"; adjustment factors come from separate corporate actions / adjustment factors datasets (via search snippet) — [Databento closing prices example](https://databento.com/docs/examples/equities/closing-prices)
- Norgate: four price treatments — unadjusted; capital reconstructions only; capital reconstructions plus special distributions; total return (also normal distributions). "Turnover (dollar volume) is never adjusted." Splits and dividends are built into prices through the adjustment methods rather than listed as separate data in the FAQ — [Norgate data FAQ](https://norgatedata.com/data-package-faq.php)
- Norgate Python package names the settings `NONE`, `CAPITAL`, `CAPITALSPECIAL`, `TOTALRETURN`, with `TOTALRETURN` the default (via search snippet) — [norgatedata on PyPI](https://pypi.org/project/norgatedata/)
- Norgate also exposes a Dividend indicator and a Capital Event indicator (splits, reverse splits, bonus issues, stock dividends) as time series — [Norgate data content tables](https://norgatedata.com/data-content-tables.php)
- Interactive Brokers: "historical data at IB gets adjusted, compressed and filtered by default", so results can differ by request time; an `ADJUSTED_LAST` type gives dividend-adjusted data (via search snippets) — [IBKR market data limitations](https://www.interactivebrokers.com/docs/tws-api/doc/md/market-data-limitations); [IBKR historical data](https://interactivebrokers.github.io/tws-api/historical_data.html)
- FirstRate Data: separate unadjusted, split-only adjusted and split+dividend adjusted files; volume adjusted for splits only — [FirstRate Data FAQ](https://firstratedata.com/about/faq)

### Inferences
- Sharadar's default OHLC is split-adjusted, not raw: to store true as-traded OHLC one must reverse the split adjustment using the actions table, with only `closeunadj` delivered raw.
- EODHD and Tiingo are the simplest "raw OHLC + adjusted close + events in one response" sources; Massive flat files are the cleanest raw archive, with adjustments applied from the splits and dividends endpoints.
- Interactive Brokers series are time-of-request dependent and therefore poor as a permanent archive.

### Gaps
- Stooq and Yahoo adjustment conventions were not confirmed on a primary page.
- FMP adjusted/unadjusted endpoints could not be read (HTTP 403).
- Whether Norgate exposes historical split ratios and dividend amounts as retrievable values (beyond indicators) was not established from the pages read.

## 3. Permanent identifiers, ticker-change history, delisting dates and reasons; free reference sources

### Takeaway
Sharadar (`permaticker` plus dated ticker-change, name-change and delisting actions) and Norgate (`assetid`, but no prior symbols and no delisting reason) offer provider-permanent keys; Massive offers composite and share-class FIGI, CIK and a `delisted_utc` date but no delisting reason and does not link history across renames. The free reference layer (SEC EDGAR, OpenFIGI, Nasdaq Trader symbol directory) is usable with documented limits, but none of them is a point-in-time ticker history.

### Cited Findings
- Sharadar tickers table: `permaticker` is a "Unique, unchanging security identifier" (distinct share classes get distinct permatickers); when a ticker is recycled the delisted company's ticker gets a number appended; fields include `cusips`, `figi` (composite FIGI, "not available for all delisted stocks"), `isdelisted`, `firstpricedate`, `lastpricedate`, `relatedtickers`, `secfilings` (URL containing the CIK) — [Sharadar tickers table docs](https://sharadar.com/docs/tickers)
- Sharadar actions table (columns date, action, ticker, name, value, contraticker, contraname) includes `tickerchangefrom/to`, `namechangefrom/to`, `exchangefrom/to`, `listed`, `delisted`, `regulatorydelisting`, `voluntarydelisting`, `bankruptcyliquidation`, `relation` — [Sharadar actions docs](https://sharadar.com/docs/actions)
- Sharadar bundle page: actions table includes "delisting dates, delist reasons, acquisition counterparties" and "relations between different securities from the same issuer" — [Sharadar bundle](https://sharadar.com/bundle)
- Massive tickers endpoint: `active` and point-in-time `date` parameters; response has `composite_figi`, `share_class_figi`, `cik`, `delisted_utc`, `primary_exchange`, `type`; can filter by CUSIP but the response omits CUSIP "due to legal reasons" — [Massive all-tickers docs](https://massive.com/docs/rest/stocks/tickers/all-tickers)
- Massive: `delisted_utc` "dates the delisting"; there is no delisting reason field; a symbol reused by a different company "is possible" and must be checked manually — [Massive KB: delisted tickers](https://massive.com/knowledge-base/article/what-does-polygon-do-with-delisted-tickers)
- Massive: across ticker changes "Massive does not stitch them together"; the experimental `/vX/reference/tickers/{ticker}/events` endpoint returns `ticker_change` events only; "There is no merger, acquisition, spin-off or delisting event type"; `delisted_utc` "is not the last trading day" — [Massive KB: ticker changes and acquisitions](https://massive.com/knowledge-base/article/how-does-massive-handle-ticker-changes-and-acquisitions)
- Massive ticker events: included in all Stocks plans; records back to September 10, 2003 (via search snippet) — [Massive ticker events docs](https://massive.com/docs/rest/stocks/corporate-actions/ticker-events)
- Norgate: `assetid` "stays constant through symbol changes, exchange moves, OTC transitions, delisting, and corporate actions"; "No other unique identifiers are provided"; on a symbol change the full history moves to the new symbol and prior symbols and change dates are not provided; only the current company name is provided — [Norgate data FAQ](https://norgatedata.com/data-package-faq.php)
- Norgate: delisted symbols gain "a suffix of -YYYYMM indicating the year and month of the last trading day" (example ENRNQ-200411); "Norgate Data does not provide information about the reason for delisting or delisting return" — [Norgate data FAQ](https://norgatedata.com/data-package-faq.php)
- Tiingo fundamentals meta endpoint: `permaTicker` ("Can be used as a primary key"), `isActive` ("If false, this ticker is delisted"); permaTicker replaces ticker for delisted or recycled symbols in the fundamentals endpoints; fundamentals are an add-on covering "5,500+ Equities" — [Tiingo fundamentals docs](https://www.tiingo.com/documentation/fundamentals)
- Tiingo symbology: permatickers for the price API are described as future work ("as we ready to expand our API into permatickers and delisted ticker support") — [Tiingo symbology appendix](https://www.tiingo.com/documentation/appendix/symbology)
- Tiingo `supported_tickers.zip` is updated daily and covers current coverage plus symbol reservations — [Tiingo EOD docs](https://www.tiingo.com/documentation/end-of-day)
- EODHD: delisted symbols listed via `exchange-symbol-list/US?delisted=1` (fields Code, Name, Country, Exchange, Currency, Type, Isin); no delisting date or reason field; Symbol Change History endpoint returns exchange, old_symbol, new_symbol, company_name, effective date, US exchanges only — [EODHD delisted data docs](https://eodhd.com/financial-apis/delisted-stock-companies-data-2)
- EODHD marks reused delisted codes with an "_old" suffix (example ACR_old.US) (via search snippet) — [EODHD delisted FAQ](https://eodhd.com/financial-academy/financial-faq/historical-stock-prices-for-delisted-companies)
- EODHD fundamentals General block: CIK, OpenFigi, LEI, PrimaryTicker, IsDelisted, IPODate; 10 API calls per request; in the All-In-One and Fundamentals plans — [EODHD fundamentals docs](https://eodhd.com/financial-apis/stock-etfs-fundamental-data-feeds)
- Alpaca: `asof` parameter performs symbol mapping so a query for META also returns FB data labelled META; "-" skips mapping — [Alpaca stock bars reference](https://docs.alpaca.markets/reference/stockbars)
- Alpha Vantage `LISTING_STATUS` output columns: symbol, name, exchange, assetType, ipoDate, delistingDate, status (third-party description) — [Macroption on Alpha Vantage delisted](https://www.macroption.com/alpha-vantage-delisted-stocks/)
- Databento security master: "External symbology mappings since 2005" including CUSIP, FIGI, ISIN, CFI, FISN and CIK — [Databento corporate actions](https://databento.com/corporate-actions)

**Free reference sources**
- SEC EDGAR: `company_tickers.json` (ticker, CIK, company name), `company_tickers_exchange.json` (adds exchange), `company_tickers_mf.json`; "We periodically update these files ... but do not guarantee accuracy or scope" — [SEC: Accessing EDGAR data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
- SEC limits: "Current max request rate: 10 requests/second"; "Please declare your user agent in request headers" (sample format: company name plus admin contact e-mail); automated traffic outside policy "will be managed"; "Anyone can access and download this information for free" — [SEC: Accessing EDGAR data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
- SEC: limit applies per user regardless of number of machines; SEC "reserve[s] the right to block IP addresses that submit excessive requests" — [SEC developer resources](https://www.sec.gov/about/developer-resources)
- SEC `data.sec.gov` APIs (submissions, companyconcept, companyfacts, frames) need no key; bulk `submissions.zip` and `companyfacts.zip` are "republished nightly at approximately 3:00 a.m. ET"; full and daily index files cover filings from 1994Q3 — [SEC EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces); [SEC: Accessing EDGAR data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
- OpenFIGI API v3: "The API is free and open to the public"; without a key 25 mapping requests/minute and 10 jobs/request; with a key 250 requests/minute and 100 jobs/request; search/filter 5 vs 20 requests/minute; returns `figi`, `compositeFIGI`, `shareClassFIGI`; delisted equities excluded unless `"includeUnlistedEquities": true`; no ticker history documented — [OpenFIGI API documentation](https://www.openfigi.com/api/documentation)
- Nasdaq Trader symbol directory: `nasdaqlisted.txt` (Symbol, Security Name, Market Category, Test Issue, Financial Status, Round Lot) and `otherlisted.txt` (ACT Symbol, Security Name, Exchange code A/N/P/Z/V, CQS Symbol, ETF flag, Test Issue, Nasdaq Symbol); at `ftp://ftp.nasdaqtrader.com/symboldirectory`; "updated periodically through-out each day"; no usage terms on the page — [Nasdaq Trader symbol directory definitions](https://www.nasdaqtrader.com/trader.aspx?id=symboldirdefs)
- Nasdaq Daily List: new listings, delistings, symbol and name changes, dividends and splits for Nasdaq-listed securities; "historical corporate action data dating back to 1999"; it is a paid "Monthly Subscription" requiring a Data Feed Request Form and a Nasdaq Global Data Agreement, with price on the US Equities Price List — [Nasdaq Trader Daily List](https://www.nasdaqtrader.com/Trader.aspx?id=DailyListPD)

### Inferences
- Sharadar is the only individually priced source read here that combines a permanent key, dated ticker/name/exchange change events, and typed delisting events in one table.
- With Massive, a durable key must be built locally from composite FIGI / share-class FIGI / CIK plus `delisted_utc`, because symbols are not stitched and can be reused.
- The Nasdaq Trader symbol directory is a current snapshot only; building ticker history from it requires archiving it daily going forward. The Nasdaq Daily List, which would supply history from 1999, is an institutional-style contract product rather than a free file.
- SEC `company_tickers.json` maps only current tickers to CIKs; dead tickers require the filing index (from 1994Q3) or a vendor table.

### Gaps
- Sharadar: the exact delisting reason taxonomy beyond the action names, and how complete FIGI/CUSIP are for names delisted in 1998-2005, were not quantified.
- OpenFIGI terms of use and any restriction on storing FIGIs were not read (licence detail researched separately).
- Whether SEC submissions JSON exposes former names and tickers was not checked in this session.
- FMP's delisted-companies and symbol-change endpoints could not be read (HTTP 403).
- Alpha Vantage: earliest date accepted by the `LISTING_STATUS` `date` parameter not confirmed on the official documentation.

## 4. Bulk "whole market" or full-history download versus per-symbol calls; rate limits on the cheapest realistic plan

### Takeaway
True bulk delivery is offered by Massive (daily flat files on S3), Sharadar (bulk files for whole tables), EODHD (whole-exchange-per-day endpoint), Norgate (local database, no request limits), Databento (batch downloads) and FirstRate (zip archives). Tiingo, Alpha Vantage, Alpaca and Interactive Brokers are per-symbol or paginated APIs.

### Cited Findings
- Massive flat files: one gzipped CSV per day on S3 under `us_stocks_sip/day_aggs_v1`, reachable by file browser or S3-compatible client; 2003 daily files roughly 117–132 kB (via search snippets) — [Massive day aggregates flat file docs](https://massive.com/docs/flat-files/stocks/day-aggregates.md); [Massive day aggregates listing 2003/09](https://massive.com/docs/flat-files/stocks/day-aggregates/2003/09)
- Massive: flat files listed on Starter, Developer and Advanced in the plan grid, but the same page's comparison table says "S3-compatible bulk files on Advanced" (internal inconsistency) — [Massive stocks data](https://massive.com/stocks-data)
- Massive API limits: Basic 5 calls/minute; paid individual plans "Unlimited" API calls — [Massive stocks data](https://massive.com/stocks-data)
- Sharadar: "The REST API for queries, and bulk files for whole tables"; "Bulk downloads match the history you choose"; no rate limits or call quotas stated on the pricing page — [Sharadar bundle](https://sharadar.com/bundle); [Sharadar pricing](https://sharadar.com/subscribe)
- Sharadar tables carry a `lastupdated` column "typically used to filter data to be retrieved for syncing to local records" — [Sharadar stocks table docs](https://sharadar.com/docs/stocks)
- EODHD bulk API: "One request, one exchange, one day"; a whole-exchange request costs a flat "100 API calls"; types `eod`, `splits`, `dividends`; US dates back to 2 January 1990; "Bulk downloads are not part of the Free plan"; "31,362 tickers, OTC and similar venues among them, are reachable only through US"; NYSE, NASDAQ, BATS, AMEX venue codes also accepted — [EODHD bulk API docs](https://eodhd.com/financial-apis/bulk-api-eod-splits-dividends)
- EODHD limits: all paid plans 100,000 API calls/day and 1,000 requests/minute; free plan 20 calls/day; a per-symbol EOD request of any length costs one call — [EODHD pricing](https://eodhd.com/pricing); [EODHD EOD API docs](https://eodhd.com/financial-apis/api-for-historical-data-and-volumes)
- Tiingo limits: Starter 50 requests/hour, 1,000/day, 500 unique symbols/month, 1 GB/month; Power 10,000/hour, 100,000/day, 110,684 unique symbols/month, 40 GB/month; no bulk price download described, only the ticker list file — [Tiingo pricing](https://www.tiingo.com/about/pricing); [Tiingo EOD docs](https://www.tiingo.com/documentation/end-of-day)
- Tiingo bulk corporate-action endpoints keyed by ex-date exist but require an eligible plan (third-party mirror of Tiingo's API spec) — [Composio Tiingo toolkit docs](https://docs.composio.dev/toolkits/tiingo.md)
- Norgate: "Data is stored locally, so there are no rate or request limits"; Python access through the `norgatedata` package — [Norgate data FAQ](https://norgatedata.com/data-package-faq.php)
- Alpha Vantage: free 25 API requests per day; premium tiers 75 to 1,200 requests/minute with "No daily limits"; one symbol per call — [Alpha Vantage premium](https://www.alphavantage.co/premium/)
- FMP: Basic 250 calls/day; Starter 300 calls/minute; Premium 750 calls/minute; Ultimate 3,000 calls/minute with "bulk delivery" listed only on Ultimate (third-party transcription dated 2026-10-28) — [apis.io transcription of FMP pricing](https://apis.io/plans/financial-modeling-prep/financial-modeling-prep-plans-pricing/)
- FMP trailing 30-day bandwidth caps of 500 MB (free), 20 GB (Starter), 50 GB (Premium), 150 GB (Ultimate) (via search snippet of FMP's pricing page; UNVERIFIED on primary) — [FMP pricing reference](https://site.financialmodelingprep.com/api/pricing-md)
- Alpaca: historical API calls 200/minute on Basic, 10,000/minute on Algo Trader Plus; bars `limit` max 10,000 data points per request across symbols — [Alpaca market data overview](https://docs.alpaca.markets/docs/about-market-data-api); [Alpaca stock bars reference](https://docs.alpaca.markets/reference/stockbars)
- Databento batch downloads: "you can download the data as many times as you want over 30 days" at no extra charge — [Databento usage pricing FAQ](https://databento.com/docs/faqs/usage-pricing-and-data-credits.md)
- Interactive Brokers: at most 50 simultaneous open historical requests; pacing violations for identical requests within 15 seconds, six or more requests for the same contract/exchange/tick type within two seconds, and "more than 60 requests within any ten minute period" (applies to bars of 30 seconds or less); for 1-minute and larger bars the hard limit was lifted but a soft slowdown applies — [IBKR TWS API historical limitations](https://interactivebrokers.github.io/tws-api/historical_limitations.html)
- FirstRate: bundles split into archives under 4 GB, downloadable via an API with no stated rate limits — [FirstRate Data FAQ](https://firstratedata.com/about/faq)

### Inferences
- EODHD arithmetic: one US bulk day costs 100 calls, so 100,000 calls/day allows about 1,000 exchange-days per day; history back to 1990 (about 9,300 trading days) for prices alone would take roughly 10 days of quota, or about 28 days for prices, splits and dividends together. Per-symbol calls (one call per full history) are cheaper for a first backfill: about 31,000 symbols fit in one day's quota.
- Tiingo Power's 110,684 unique symbols per month comfortably covers the whole US universe, but pulls are per symbol.
- Alpha Vantage's free tier (25 calls/day, 100 data points) is unusable for a universe backfill.

### Gaps
- Massive: exact flat-file entitlement and history window for the Starter and Developer plans should be re-checked at purchase because Massive's own page is internally inconsistent.
- Sharadar: API rate limits and bulk file format were not stated on the pages read.
- Databento: per-GB rates for US equities OHLCV were not obtainable (pricing page is JavaScript-only).

## 5. Plan prices in December 2026 for an individual, free tiers, and licence facts on plan pages

### Takeaway
Where monthly billing exists, a full-history daily archive that includes delisted names costs an individual about $20 (EODHD), $39–$69 (Sharadar) or $199 (Massive Advanced) for a single month; on annual terms Sharadar is $299–$499 and Norgate Platinum/Diamond $630–$787.50. Every cheap plan is explicitly personal / individual / non-professional / internal-use.

### Cited Findings

| Provider and plan | Price (read 2026-12-08) | Licence wording on the plan page | Source |
|---|---|---|---|
| Massive Stocks Basic | $0/month; 5 calls/min; end-of-day; 2 years | "Individual use" | [Massive stocks data](https://massive.com/stocks-data) |
| Massive Stocks Starter | $29/month; 15-min delayed; 5 years | "Individual use" | [Massive stocks data](https://massive.com/stocks-data) |
| Massive Stocks Developer | $79/month; 15-min delayed; 10 years; trades | "Individual use" | [Massive stocks data](https://massive.com/stocks-data) |
| Massive Stocks Advanced | $199/month; real-time; 20+ years; trades and quotes; financials | "Individual use", "Non-pros only" | [Massive stocks data](https://massive.com/stocks-data) |
| Massive Stocks Business | $2,499/month | "Business use" | [Massive stocks data](https://massive.com/stocks-data) |
| Massive annual billing | "Save 20% with the annual plan" | — | [Massive pricing](https://massive.com/pricing) |
| Massive Indices | Basic $0; Starter $49/month; Advanced $99/month | "Individual use", non-pros | [Massive indices](https://massive.com/indices) |
| Tiingo Starter | $0 | "Internal Use Only" | [Tiingo pricing](https://www.tiingo.com/about/pricing) |
| Tiingo Power | $30/month or $300/year | for individuals; "Internal Use Only" | [Tiingo pricing](https://www.tiingo.com/about/pricing) |
| Tiingo Commercial | $50/month or $499/year | internal commercial use | [Tiingo pricing](https://www.tiingo.com/about/pricing) |
| EODHD Free | $0; 20 calls/day; 1 year EOD | Personal plans section | [EODHD pricing](https://eodhd.com/pricing) |
| EODHD EOD Historical All-World | $19.99/month or $199/year | "Personal use" | [EODHD pricing](https://eodhd.com/pricing) |
| EODHD EOD + Intraday | $29.99/month or $299.90/year | "Personal use" | [EODHD pricing](https://eodhd.com/pricing) |
| EODHD Fundamentals Data Feed | $59.99/month or $599.90/year | "Personal use" | [EODHD pricing](https://eodhd.com/pricing) |
| EODHD All-In-One | $99.99/month or $999.90/year | "Personal use" | [EODHD pricing](https://eodhd.com/pricing) |
| Sharadar Prices plan | 5 years $9/month or $99/year; 10 years $19/month or $199/year; full history $39/month or $299/year | "Personal Use License Terms" | [Sharadar pricing](https://sharadar.com/subscribe) |
| Sharadar Bundle (all 14 tables) | 5 years $29/month or $299/year; 10 years $49/month or $399/year; full history $69/month or $499/year | "Personal Use License Terms" | [Sharadar pricing](https://sharadar.com/subscribe) |
| Sharadar Fundamentals plan | full history $39/month or $399/year | "Personal Use License Terms" | [Sharadar pricing](https://sharadar.com/subscribe) |
| Norgate US Stocks Silver | $148.50 / 6 months; $270 / 12 months | links to Licensing Agreement only | [Norgate stock market packages](https://norgatedata.com/stockmarketpackages.php) |
| Norgate US Stocks Gold | $198 / 6 months; $360 / 12 months | as above | [Norgate stock market packages](https://norgatedata.com/stockmarketpackages.php) |
| Norgate US Stocks Platinum | $346.50 / 6 months; $630 / 12 months | as above | [Norgate stock market packages](https://norgatedata.com/stockmarketpackages.php) |
| Norgate US Stocks Diamond | $433.13 / 6 months; $787.50 / 12 months | as above | [Norgate stock market packages](https://norgatedata.com/stockmarketpackages.php) |
| Norgate US OTC add-on | $49.50 / 6 months; $90 / 12 months | — | [Norgate stock market packages](https://norgatedata.com/stockmarketpackages.php) |
| Alpha Vantage free | 25 requests/day | — | [Alpha Vantage premium](https://www.alphavantage.co/premium/) |
| Alpha Vantage premium | $49.99/month (75 req/min) up to $249.99/month (1,200 req/min); annual $499 to $2,499 ("2 months off") | index data "for personal use" | [Alpha Vantage premium](https://www.alphavantage.co/premium/) |
| FMP Basic / Starter / Premium / Ultimate | $0 / $29 / $69 / $139 per month; annual-billed $19 / $49 / $99 per month (third-party transcription, 2026-10-28) | separate commercial plan page exists | [apis.io transcription of FMP pricing](https://apis.io/plans/financial-modeling-prep/financial-modeling-prep-plans-pricing/); [FMP commercial plans URL](https://site.financialmodelingprep.com/pricing-plans?planType=commercial) |
| Databento usage-based | priced in $/GB; "$125 in free credits upon signup", credits expire after 6 months | — | [Databento usage pricing FAQ](https://databento.com/docs/faqs/usage-pricing-and-data-credits.md) |
| Databento US Equities Standard | $199/month at January 2025 launch | "no exchange license fees" for live data | [Databento US Equities launch post](https://databento.com/blog/introducing-databento-us-equities) |
| Alpaca Basic | free; IEX feed only; 200 calls/min | Trading API is for a personal trading app | [Alpaca market data overview](https://docs.alpaca.markets/docs/about-market-data-api) |
| Alpaca Algo Trader Plus | $99/month; all US exchanges; 10,000 calls/min | as above | [Alpaca market data overview](https://docs.alpaca.markets/docs/about-market-data-api) |
| FirstRate Data | one-off purchase; updates "between $59 and $119 per month for bundles"; annual = 10 months' price | licence "permits derivative works and commercial use"; redistribution of raw data not permitted | [FirstRate Data FAQ](https://firstratedata.com/about/faq) |

- Massive FAQ: "Individual plans (Basic → Advanced) are licensed for personal and non-professional use"; brokerage, redistribution, customer-facing display and 200+ user cases are directed to Business — [Massive stocks data](https://massive.com/stocks-data)
- Tiingo: "Internal use means you may only use the data for your own personal use" and "you may not display or share the data with another person or organization"; redistribution is a separate product at $250/month (start-ups) and $500/month (enterprise) — [Tiingo pricing](https://www.tiingo.com/about/pricing); [Tiingo EOD product page](https://www.tiingo.com/products/end-of-day-stock-price-data)
- Sharadar: "Subscriptions are subject to the Personal Use License Terms"; "Commercial users should contact" Sharadar; a free tier covers "company fundamentals and market data for all 30 Dow Jones Industrial Average companies" — [Sharadar pricing](https://sharadar.com/subscribe); [Sharadar home](https://www.sharadar.com/)
- A third-party comparison states Sharadar's retail licence is personal use by natural persons only and that commercial users are sent to Nasdaq Data Link, which does not publish a price (third party; UNVERIFIED on primary) — [Tradevo comparison page](https://tradevodata.com/alternatives/sharadar)
- Norgate: only 6- and 12-month terms are offered; "12 month subscriptions enjoy a 10% discount relative to 6 months" — [Norgate prices](https://norgatedata.com/prices.php)
- Databento notice dated May 29, 2026, effective June 22, 2026: new monthly rates include "Databento US Equities: $4,000" (tier not named in the post); "Existing Plus and Unlimited customers are not affected" — [Databento pricing update](https://databento.com/blog/updates-to-subscription-pricing)
- Third-party price ranges for FirstRate stock intraday bundles disagree: $299–$399 (NexusFi) versus about $500 for stocks and about $700 for the all-asset bundle (MarketParquet); neither is a FirstRate page (UNVERIFIED) — [NexusFi](https://nexusfi.com/d/data-providers/firstrate-data/); [MarketParquet](https://marketparquet.com/vs/firstrate)
- Interactive Brokers: historical data through the API "has the same market data subscription requirement as receiving streaming top-of-book live data"; a paid data subscription is required unless using delayed data (via search snippets) — [IBKR historical data](https://interactivebrokers.github.io/tws-api/historical_data.html)

### Inferences
- Cheapest one-month "download everything once" routes (taken from the prices above): Sharadar Prices full history $39 (daily prices, actions, tickers from December 1997); Sharadar full Bundle $69; EODHD EOD plan $19.99 (weaker pre-2018 delisted detail); Massive Advanced $199 (daily and minute bars plus trades and quotes from 2003).
- Norgate has no monthly option: the minimum outlay for delisted coverage is $346.50 (Platinum, 6 months).
- Whether a one-month subscription lawfully supports keeping the archive permanently is a licence-terms question that the plan pages do not answer; it is flagged for the separate licensing research.

### Gaps
- FMP prices were not confirmed on FMP's own pages (HTTP 403); a second third-party site gave different annual-billing figures ($22/$59/$149), so treat FMP pricing as UNVERIFIED.
- Databento's current Standard / Plus / Unlimited prices for US equities, and what history each includes after the June 2026 change, could not be confirmed.
- Norgate free-trial length and limits, and whether locally stored Norgate data remains usable after a subscription lapses, were not stated on the pages read.
- Data.nasdaq.com pricing for Sharadar (professional / commercial route) could not be read.
- Interactive Brokers market data subscription fees for US stocks were not retrieved.
- Stooq and Yahoo have no plan pages; no primary licence statement was retrieved for either.

## 6. Intraday (minute bar) history, historical quotes and tick-level trades (lower priority)

### Takeaway
Massive is the deepest individually priced intraday source (minute bars, trades and quotes back to 2003; trades need the $79 plan, quotes the $199 plan). Alternatives are EODHD and Alpha Vantage for minute bars from 2004 / 2000, Alpaca for trades and quotes from 2016, Databento for metered tick and book data, and FirstRate for one-off minute-bar bundles from 2000.

### Cited Findings
- Massive: "Tick-level trades and quotes go back to 2003"; minute aggregates on all plans (within each plan's history window); trades from Developer ($79) upward; quotes only on Advanced ($199); second aggregates not broken out on the page read — [Massive stocks data](https://massive.com/stocks-data)
- Massive minute-aggregate flat files exist from September 2003, at roughly 3.5–8.5 MB per day gzipped in 2003; trades and quotes are also delivered as daily S3 files (via search snippets) — [Massive minute aggregates listing 2003/09](https://massive.com/docs/flat-files/stocks/minute-aggregates/2003/09); [Massive flat files overview](https://massive.com/docs/flat-files/stocks/overview.md)
- EODHD: intraday only on the $29.99 EOD+Intraday and $99.99 All-In-One plans; US stocks at 1-minute from 2004, other intervals from October 2020 — [EODHD pricing](https://eodhd.com/pricing)
- EODHD: intraday for delisted tickers only where delisted after 2021 — [EODHD delisted data docs](https://eodhd.com/financial-apis/delisted-stock-companies-data-2)
- Alpha Vantage `TIME_SERIES_INTRADAY` (premium): 1, 5, 15, 30, 60-minute bars; `month` parameter supports any month since 2000-01; full output returns a full month per call — [Alpha Vantage documentation](https://www.alphavantage.co/documentation/)
- Alpaca: bars from 1-minute upward, history since 2016; free plan restricted to IEX (about 2.5% of market volume) and excludes the latest 15 minutes; SIP feed covers 100% of volume on the $99 plan — [Alpaca market data overview](https://docs.alpaca.markets/docs/about-market-data-api); [Alpaca historical stock data](https://docs.alpaca.markets/docs/historical-stock-data-1)
- Databento: `EQUS.MINI` offers MBP-1, BBO, TBBO, trades and OHLCV-1s/1m; usage-based historical data priced in $/GB with $125 free credit; Standard plan at launch included 12 months of L0/L1 and 1 month of L2/L3 history — [Databento EQUS.MINI docs](https://databento.com/docs/venues-and-datasets/equs-mini); [Databento usage pricing FAQ](https://databento.com/docs/faqs/usage-pricing-and-data-credits.md); [Databento US Equities launch post](https://databento.com/blog/introducing-databento-us-equities)
- Tiingo: intraday is the IEX feed; the pricing page lists "IEX Feed" without stating plan depth — [Tiingo pricing](https://www.tiingo.com/about/pricing)
- Interactive Brokers: bars of 30 seconds or less are unavailable when "older than six months"; `BID_ASK` requests count twice toward pacing — [IBKR TWS API historical limitations](https://interactivebrokers.github.io/tws-api/historical_limitations.html)
- FirstRate: 1-minute, 5-minute, 30-minute, 1-hour and daily bars; Stocks Complete 10,000+ tickers, ETF Complete 5,000+; unadjusted data only as 1-minute and daily bars (search snippet); no tick product is described on the FAQ page — [FirstRate Data FAQ](https://firstratedata.com/about/faq); [FirstRate Data home](https://firstratedata.com/)

### Inferences
- For tick-level trades and quotes, the realistic individual options are Massive Advanced at $199/month (flat files, from 2003) and Databento pay-per-GB; Alpaca's $99 plan is cheaper but starts in 2016.
- Historical bid/ask at daily granularity is not offered as a standard end-of-day field by any provider read here; it must be derived from quote data.

### Gaps
- Per-GB Databento prices and total download size for US equity trades/quotes were not obtainable.
- Whether Massive's Starter/Developer minute flat files are limited to 5 / 10 years (as the day files are) was not confirmed.
- Kibot, AlgoSeek, Tick Data LLC and similar tick vendors were not researched.

## 7. Total-return history for the S&P 500, NASDAQ Composite and NASDAQ-100

### Takeaway
FRED carries both Nasdaq total-return indices free of charge as daily series — NASDAQ-100 Total Return (XNDX) from 1999-03-04 and NASDAQ Composite Total Return (XCMP) from 2003-09-25 — but marks them copyrighted. No free, licensed source of the S&P 500 Total Return index was confirmed; FRED's S&P 500 is price-only and limited to 10 years, so the practical S&P route is a paid vendor series (Norgate `$SPXTR`) or dividend-adjusted ETFs.

### Cited Findings
- FRED `NASDAQXNDX` "NASDAQ-100 Total Return": daily, source Nasdaq, Inc., release "Nasdaq Daily Index Data", date range 1999-03-04 to 2026-12-07 — [FRED NASDAQXNDX data file](https://fred.stlouisfed.org/data/NASDAQXNDX.txt)
- FRED `NASDAQXCMP` "NASDAQ Composite Total Return": daily, date range 2003-09-25 to 2026-12-07, first value 1817.24 — [FRED NASDAQXCMP data file](https://fred.stlouisfed.org/data/NASDAQXCMP.txt)
- Both FRED total-return series are tagged "Copyrighted: Pre-Approval Required" with the warning "Data in this graph are copyrighted. Please review the copyright information in the series notes before sharing" — [FRED NASDAQXNDX](https://fred.stlouisfed.org/series/NASDAQXNDX); [FRED NASDAQXCMP](https://fred.stlouisfed.org/series/NASDAQXCMP)
- FRED price indices: `NASDAQCOM` 1971-02-05 to 2026-12-07 (Index Feb 5, 1971=100); `NASDAQ100` 1986-01-02 to 2026-12-07 — [FRED NASDAQCOM data file](https://fred.stlouisfed.org/data/NASDAQCOM.txt); [FRED NASDAQ100 data file](https://fred.stlouisfed.org/data/NASDAQ100.txt)
- FRED also lists Nasdaq net-total-return variants (`NASDAQXNDXNNR`, `NASDAQXCMPNNR`) (via search results) — [FRED NASDAQXNDXNNR](https://fred.stlouisfed.org/series/NASDAQXNDXNNR); [FRED NASDAQXCMPNNR](https://fred.stlouisfed.org/series/NASDAQXCMPNNR)
- FRED `SP500`: "FRED and its associated services will include 10 years of daily history for Standard & Poors and Dow Jones Averages series"; "Since this is a price index and not a total return index, the S&P 500 index here does not contain dividends"; "Permission to reproduce S&P 500 can be requested from index_services@spdji.com" — [FRED SP500](https://fred.stlouisfed.org/series/SP500)
- Nasdaq: XNDX "live date was March 4, 1999", base value 125.00; XCMP base value 100.00, launch date not stated; both pages have a Download button and a history view; back-tested values before launch "are merely indicative" and provided "AS IS" for informational and educational purposes; entitlement listed as "U.S. Classic (NASDAQ / PHLX)" — [Nasdaq index overview XNDX](https://indexes.nasdaq.com/Index/Overview/XNDX); [Nasdaq index overview XCMP](https://indexes.nasdaq.com/Index/Overview/XCMP)
- Nasdaq: "any Nasdaq Data that is intended to be used or accessed for benchmarking the performance of a given fund, product, or strategy requires an appropriate license"; Global Index Data Service is offered by direct feed, Nasdaq Data Link API or a data provider, with fees varying by usage and distribution (via search snippets) — [Nasdaq GIDS](https://www.nasdaq.com/solutions/global-indexes/data/gids)
- S&P Dow Jones Indices: licensing is handled through regional Commercial Services representatives; SPICE is "a web-based platform that allows individual users to access our data"; no public price list found (via search snippet) — [S&P DJI data and index licensing](https://www.spglobal.com/spdji/en/about-us/data-index-licensing)
- Dated reference only: a 2011 CME notice set an annual fee of $4,200 for the right to redistribute S&P index values received from CME — [CME advisory, 2011](https://www.cmegroup.com/tools-information/lookups/advisories/market-data/20110930-2.html)
- Norgate: the Zipline integration example ingests "the total return version of the S&P 500 ($SPXTR)"; a Russell equivalent `$RUATR` exists; the "$" prefix marks indices (via search snippets) — [zipline-norgatedata on PyPI](https://pypi.org/project/zipline-norgatedata/); [Norgate Wealth-Lab FAQ](https://norgatedata.com/wealth-lab-faq.php)
- Norgate historical index constituents (Platinum/Diamond): S&P 500 from March 1957, Nasdaq-100 from January 1990, Nasdaq Composite from January 1995, Russell 1000/2000/3000 from July 1990 — [Norgate data content tables](https://norgatedata.com/data-content-tables.php)
- Massive Indices: sources are "Nasdaq, Cboe Global Indices and CME Group"; all three plans list "1+ Year Historical Data"; SPX, DJI, RUT and VIX need a paid Indices tier; the page does not mention total-return indices — [Massive indices](https://massive.com/indices); [Massive KB: indices on Basic](https://massive.com/knowledge-base/article/are-all-indices-available-through-the-basic-subscription-tier)
- Alpha Vantage: `INDEX_DATA` (premium) documented for DJI, SPX and COMP at daily/weekly/monthly; premium page offers "historical index data for personal use"; no total-return series visible in the text read — [Alpha Vantage documentation](https://www.alphavantage.co/documentation/); [Alpha Vantage premium](https://www.alphavantage.co/premium/)
- EODHD holds an S&P 500 index series starting 1927-12-30 (price index; total-return variant not stated) — [EODHD EOD API docs](https://eodhd.com/financial-apis/api-for-historical-data-and-volumes)
- Yahoo: a third-party R package states Yahoo returns `^SP500TR` data from 1988 and `^GSPC` from 1950 (UNVERIFIED on Yahoo) — [sp500SlidingWindow R documentation](https://rdrr.io/cran/sp500SlidingWindow/man/SP500TR_1950.html)
- ETF fallbacks, inception dates: SPY January 22, 1993 and IVV May 15, 2000 (third-party page); SPY "launched in January 1993 ... the very first exchange-traded fund listed in the U.S." (S&P factbook); VOO 2010-09-07 (Vanguard fact sheet); QQQ March 10, 1999; ONEQ September 25, 2003 (via search snippets) — [ETF analysis page](https://stuhunter4.github.io/ETF_historical_analysis/stock_personal.html); [S&P Global investor factbook](https://investorfactbook.spglobal.com/?p=5350); [Vanguard VOO](https://investor.vanguard.com/investment-products/etfs/profile/VOO); [StockAnalysis QQQ](https://stockanalysis.com/etf/qqq); [StockAnalysis ONEQ](https://stockanalysis.com/stocks/oneq/)

### Inferences
- The XCMP series on FRED starts on the same day as ONEQ's inception (2003-09-25), so neither the official total-return index nor its ETF proxy offers NASDAQ Composite total-return history before late 2003; earlier periods would need the price index (from 1971) plus an estimated dividend yield, or a locally built total-return composite from constituent data.
- For the NASDAQ-100, XNDX (1999-03-04) and QQQ (1999-03-10) begin within a week of each other; pre-1999 total return is not available from the sources read.
- For the S&P 500, dividend-adjusted SPY gives total-return-like history from January 1993 (net of the fund's expenses and tracking differences); the index-level total return before that requires a licensed vendor series.
- FRED's "Pre-Approval Required" tag means the Nasdaq total-return data is fine to look at but its reuse terms need checking before the series is stored and published in outputs.

### Gaps
- No page read confirms which paid individual-tier provider (Massive, EODHD, Tiingo, Alpha Vantage, FMP) carries `SP500TR`, `XNDX` or `XCMP`; this needs a direct ticker lookup with each provider.
- The history start of Norgate's `$SPXTR` and whether Norgate carries Nasdaq total-return indices were not found.
- XCMP's official launch date is not stated on Nasdaq's overview page.
- No current S&P DJI or Nasdaq index-data price for an individual was found; both route to sales contacts.
- The ETF inception dates for SPY, IVV, QQQ and ONEQ were not read on issuer pages.

## 8. Size of the data: security counts, row counts and storage

### Takeaway
Roughly 5,500 companies and 4,500–5,400 ETFs are listed in the US today; survivorship-bias-free vendor universes since 1998–2003 hold about 21,000 stock tickers plus 10,000 fund tickers (Sharadar) or 32,000+ tickers in total (Massive). Daily bars for that universe amount to tens of millions of rows and fit in a few gigabytes.

### Cited Findings
- SIFMA Research Quarterly (2Q26 edition): 5,532 listed companies, +0.7% Q/Q and +2.1% Y/Y; the 1Q26 edition gave 5,492 (via search snippet) — [SIFMA Research Quarterly 2Q26](https://www.sifma.org/wp-content/uploads/2026/04/SIFMA-Research-Quarterly-Equity-and-Related-2Q26.pdf)
- ETFs domiciled in the US: 4,495 as of December 2025 (ICI FAQ, updated April 2026); 5,401 US-domiciled ETFs at end of June 2026 (Morningstar via InvestmentNews); 4,707 for March 2026 (YCharts) (via search snippets) — [ICI ETF market FAQ](https://www.ici.org/faqs/faqs_etfs_market); [InvestmentNews](https://www.investmentnews.com/etfs/etf-market-hits-16-trillion-as-risky-new-products-flood-the-field/268252); [YCharts](https://ycharts.com/indicators/us_number_of_etfs)
- Sharadar since December 1997: stocks table 21,000 tickers; funds table 10,000 tickers; fundamentals for nearly 18,000 companies — [Sharadar bundle](https://sharadar.com/bundle)
- Massive since September 2003: "32,345+ active and delisted tickers" — [Massive stocks data](https://massive.com/stocks-data)
- EODHD: 31,362 tickers reachable through the `US` bulk code, OTC and similar venues among them — [EODHD bulk API docs](https://eodhd.com/financial-apis/bulk-api-eod-splits-dividends)
- Norgate: 25,222 delisted securities from 1950 to September 2022 — [Norgate data content tables](https://norgatedata.com/data-content-tables.php)
- FirstRate: 16,272 tickers including over 7,000 delisted, from January 2000 (via search snippet) — [FirstRate Data home](https://firstratedata.com/)
- Massive file sizes in 2003: day-aggregate files about 117–132 kB per day gzipped; minute-aggregate files about 3.5–8.5 MB per day gzipped (via search snippets) — [Massive day aggregates listing 2003/09](https://massive.com/docs/flat-files/stocks/day-aggregates/2003/09); [Massive minute aggregates listing 2003/09](https://massive.com/docs/flat-files/stocks/minute-aggregates/2003/09)
- Stooq's US daily ASCII set: about 333 MB zipped, more than 1.4 GB unzipped (third party) — [MSSQLTips on Stooq](https://www.mssqltips.com/sqlservertip/6963/download-stooq-historical-stock-price-volume-data-sql-server/)
- SEC index files cover filings from 1994Q3 to the present — [SEC: Accessing EDGAR data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)

### Inferences
- Row-count estimate (an estimate, not a sourced figure): about 7,300 trading days from 1998 to 2026 (29 years × ~252) × an assumed average of 8,000–10,000 simultaneously listed stocks and funds ≈ 58–73 million daily rows. Cross-check: 31,000 Sharadar tickers × an assumed average listed life of 8–10 years (2,000–2,500 rows) ≈ 62–78 million rows. Both land in the 60–80 million range.
- Storage estimate: at roughly 60–100 bytes per CSV row that is about 4–8 GB uncompressed, and well under that in a columnar compressed format; this is consistent with Stooq's 1.4 GB unzipped for a smaller, survivors-leaning set.
- Minute bars are two to three orders of magnitude larger: 2003 minute files were already roughly 25–70 times the size of day files per day (3.5–8.5 MB versus 117–132 kB), and the ratio grows with later volumes; a full 2003–2026 minute archive should be planned in the hundreds of gigabytes.
- "Common stocks only" is smaller than these ticker counts: vendor ticker totals include preferreds, secondary share classes, units, ADRs and funds.

### Gaps
- No source read gives a clean count of US common stocks (excluding preferreds, units, warrants, ADRs) listed today or cumulatively since 1998–2000.
- No current file-size figure for a recent Massive day or minute flat file was retrieved.
- Jay Ritter's listed-firm series surfaced in search but its 2026 figure was not read.

## 9. Sector and industry classification history

### Takeaway
No individually priced source read here supplies true point-in-time GICS. Sharadar supplies SIC codes plus SIC-derived sector/industry and Fama-French industry, and records SIC changes as dated events; EODHD exposes GICS fields without stating whether they are historical; Norgate states it gives only the most recent classification.

### Cited Findings
- Sharadar tickers table: `siccode` (four-digit, "sourced from SEC filings"), `sicsector`, `sicindustry`, `famaindustry` (Fama and French scheme based on SIC), `sector` and `industry` ("GICS-approximate ... based on SIC codes") — [Sharadar tickers table docs](https://sharadar.com/docs/tickers)
- Sharadar actions table includes `sicchangefrom` and `sicchangeto` action types — [Sharadar actions docs](https://sharadar.com/docs/actions)
- Norgate: "only the most recently observed industrial classification is provided"; fundamentals are "last-reported (current) fundamentals only (historical data is not available)", provided by FactSet at Gold level and above — [Norgate data FAQ](https://norgatedata.com/data-package-faq.php); [Norgate data content tables](https://norgatedata.com/data-content-tables.php)
- EODHD fundamentals General block: `Sector`, `Industry`, `GicSector`, `GicGroup`, `GicIndustry`, `GicSubIndustry`; the page does not say whether these are current-only or historical; fundamentals are in the $59.99 and $99.99 plans — [EODHD fundamentals docs](https://eodhd.com/financial-apis/stock-etfs-fundamental-data-feeds)
- Tiingo fundamentals meta: `sector`, `industry`, `sicCode`, `sicSector`, `sicIndustry` (fundamentals are a paid add-on; DOW 30 free for evaluation) — [Tiingo fundamentals docs](https://www.tiingo.com/documentation/fundamentals)
- Sharadar S&P 500 constituents table has history from January 1998 — [Sharadar bundle](https://sharadar.com/bundle)

### Inferences
- A point-in-time industry history can be assembled from Sharadar's SIC change events (and cross-checked against the SIC code reported in each company's SEC filings over time); a GICS history cannot be assembled from the sources read.
- Sharadar's `sector`/`industry` are an approximation mapped from SIC, not licensed GICS, and should be labelled as such in any model.

### Gaps
- Whether the SIC value shown in the Sharadar tickers table is current-only (with history only via actions) is not stated explicitly.
- Massive's and FMP's classification fields (SIC code / sector / industry) were not confirmed in this session.
- No source for licensed historical GICS at an individual price point was found; GICS licensing terms (S&P / MSCI) were not researched.
- SEC EDGAR's SIC field in the submissions API was not checked for history.

## 10. Delisting returns: last price, delisting date and reason, post-delisting payouts (added by coordinator)

### Takeaway
CRSP is the reference: it stores a delisting date, a reason code, a post-delisting price or amount, and a computed delisting return. Among individually priced sources, only Sharadar (typed delisting events plus per-share cash and stock acquisition terms) and Alpaca's corporate-actions feed (cash, stock and stock-and-cash merger rates, worthless removals) give enough to reconstruct a delisting return; Norgate, Massive, EODHD, Tiingo, Alpha Vantage, Stooq and Yahoo provide only the final exchange price, at most with a date.

### Cited Findings
- CRSP (reference point): the delisting return is "the return of security after it is delisted", "calculated by comparing a value after delisting against the price on the security's last trading date"; if there is no opportunity to trade before the security is declared worthless "the value after delisting is zero"; delisting codes give the reason (for example 574 = delisted by exchange for bankruptcy / insolvency; 231 = merger where shareholders primarily receive common stock or ADRs) (via search snippet of the source document) — [SAFE data centre: CRSP data description](https://datacenter.safe-frankfurt.de/documents/Data_Description_CRSP_Shumway_20250317.pdf)
- CRSP fields shown together in WRDS material: PERMNO, DLSTDT (delisting date), DLSTCD (code), NEXTDT, DLAMT (amount after delisting), DLPRC (delisting price), DLPDT, DLRET (delisting return) (via search snippet) — [WRDS CRSP webinar](https://wrds-www.wharton.upenn.edu/documents/2084/Webinar.pdf)
- Common research practice where CRSP's delisting return is missing: impute −30% for NYSE/Amex and −55% for Nasdaq performance-related delisting codes (Shumway corrections) (via search snippet) — [SAFE data centre: CRSP data description](https://datacenter.safe-frankfurt.de/documents/Data_Description_CRSP_Shumway_20250317.pdf)
- Sharadar: action types `delisted`, `regulatorydelisting`, `voluntarydelisting`, `bankruptcyliquidation`, `acquisitionby`, `acquisitionof`, `mergerfrom`, `mergerto`; `acquisitioncash` — "The value field represents the cash consideration in US dollars per share"; `acquisitionstock` — number of contraticker shares received per share; `acquisitionelectcash` / `acquisitionelectstock` show alternative offers that should not be added together; cash and stock actions are additive when both are received; these terms cover about 99% of acquisition events — [Sharadar actions docs](https://sharadar.com/docs/actions)
- Sharadar tickers table gives `lastpricedate` and `isdelisted` — [Sharadar tickers table docs](https://sharadar.com/docs/tickers)
- Norgate: "Norgate Data does not provide information about the reason for delisting or delisting return"; users commonly close positions on the final available bar; merger terms and successor are not provided, though the price series is adjusted; in liquidations all payments except the final one are handled as special distributions; delisting means no longer tradeable in the equities market, so a move to OTC is not a delisting (formerly listed OTC trading is included at Platinum/Diamond) — [Norgate data FAQ](https://norgatedata.com/data-package-faq.php); [Norgate stock market packages](https://norgatedata.com/stockmarketpackages.php)
- Massive: only `delisted_utc`; "the reason is never in the response"; "When a company is acquired for cash, its symbol does not become another symbol. It stops."; no field provides deal terms — [Massive KB: ticker changes and acquisitions](https://massive.com/knowledge-base/article/how-does-massive-handle-ticker-changes-and-acquisitions)
- EODHD: neither delisting date nor reason is provided as a field; `General.IsDelisted` is true for a delisted company — [EODHD delisted data docs](https://eodhd.com/financial-apis/delisted-stock-companies-data-2)
- Tiingo: `isActive` false marks a delisted ticker in the fundamentals meta endpoint; no delisting reason or payout fields documented — [Tiingo fundamentals docs](https://www.tiingo.com/documentation/fundamentals)
- Alpha Vantage: `delistingDate` and status "Delisted" only (third-party description) — [Macroption on Alpha Vantage delisted](https://www.macroption.com/alpha-vantage-delisted-stocks/)
- Alpaca corporate actions: `cash_merger` (rate, acquiree symbol and CUSIP, effective and payable dates), `stock_merger` (acquirer/acquiree rates), `stock_and_cash_merger` (rates plus `cash_rate`), `worthless_removal`, `redemption`; the page does not state how far back the data goes — [Alpaca corporate actions reference](https://docs.alpaca.markets/reference/corporateactions-1)
- Databento corporate actions: over 60 event types including delistings, mergers, acquisitions, bankruptcy; "8 years" of point-in-time history; the page does not mention liquidations — [Databento corporate actions](https://databento.com/corporate-actions)
- Interactive Brokers: no historical data at all for "Securities that are no longer trading" — [IBKR TWS API historical limitations](https://interactivebrokers.github.io/tws-api/historical_limitations.html)

### Inferences
- With Sharadar, a merger delisting return can be computed as (cash per share + stock ratio × acquirer price) ÷ last traded price − 1; for regulatory delistings and bankruptcies Sharadar gives the type and date but, on the pages read, no recovery value, so a CRSP-style assumption (for example the Shumway −30% / −55% convention) is still needed.
- Norgate's handling partially embeds delisting economics in the adjusted price series (interim liquidation payments as special distributions) but omits the final payment and all merger consideration, so a backtest that exits at the last bar ignores any gap between the last price and the deal value.
- For Massive, EODHD, Tiingo and Alpha Vantage, delisting returns cannot be computed from the provider alone; the cause and terms would have to come from SEC filings (8-K, Form 25, Form 15) or a second vendor.

### Gaps
- No individually priced provider was found that supplies a ready-made delisting return or a liquidation/bankruptcy recovery value.
- The history depth of Alpaca's corporate-actions endpoint was not stated; whether it reaches before 2016 is unknown.
- Whether Sharadar's `bankruptcyliquidation` value field carries a per-share payout was not determined (the docs summary lists units by action but this action's unit was not captured).
- FMP's delisted-companies data could not be read.
- CRSP's official current field definitions (CIZ format, where delisting data is folded into the return series) were not read on a CRSP page.

## 11. Corporate-action detail beyond splits and cash dividends (added by coordinator)

### Takeaway
Sharadar and Alpaca expose the richest dated event sets at individual prices (spin-offs, mergers with cash and stock terms, ticker and name changes); Massive distinguishes special from recurring dividends and records ticker changes but has no merger or spin-off events; Norgate folds events into adjusted prices without exposing terms.

### Cited Findings

| Provider | Spin-offs | M&A with terms | Special vs regular dividends | Ticker / name changes as dated events | Source |
|---|---|---|---|---|---|
| Sharadar | `spinoff`, `spinoffdividend`, `spunofffrom` (ratio / value, contraticker = spun-off company) | `acquisitioncash` (USD/share), `acquisitionstock` (ratio), elect variants, `mergerfrom/to`, `spacmerger` | Not distinguished: single `dividend` action | `tickerchangefrom/to`, `namechangefrom/to`, `exchangefrom/to`; also `adrratiosplit`, `spacunitseparation`, `sicchangefrom/to` | [Sharadar actions docs](https://sharadar.com/docs/actions) |
| Alpaca | `spin_off` (source and new symbols, CUSIPs, rates) | `cash_merger`, `stock_merger`, `stock_and_cash_merger` with rates and `cash_rate` | `cash_dividend` has `special` and `foreign` booleans and `sub_type` (interest, return_of_capital) | `name_change` (old/new symbols and CUSIPs); also `unit_split`, `rights_distribution`, `redemption`, `worthless_removal`, `capital_gains_distribution`, `partial_call`, `reorganization` | [Alpaca corporate actions reference](https://docs.alpaca.markets/reference/corporateactions-1) |
| Massive | None | None ("no merger, acquisition, spin-off or delisting event type") | `distribution_type`: recurring, special, supplemental, irregular, unknown | `ticker_change` events only (experimental endpoint) | [Massive dividends docs](https://massive.com/docs/rest/stocks/corporate-actions/dividends); [Massive KB: ticker changes and acquisitions](https://massive.com/knowledge-base/article/how-does-massive-handle-ticker-changes-and-acquisitions) |
| Norgate | Treated as special distributions inside the price adjustment | Terms and successor not provided | Special dividends are a separate adjustment class ("special distributions") from normal distributions | Prior symbols and change dates not provided; only current name | [Norgate data FAQ](https://norgatedata.com/data-package-faq.php) |
| EODHD | Not documented on pages read | Not documented on pages read | Not documented on pages read | Symbol Change History endpoint (old_symbol, new_symbol, company_name, effective date), US only | [EODHD delisted data docs](https://eodhd.com/financial-apis/delisted-stock-companies-data-2) |
| Tiingo | Not documented | Not documented | Not documented | Not documented; EOD fields `divCash` and `splitFactor` only | [Tiingo EOD docs](https://www.tiingo.com/documentation/end-of-day) |
| Databento | "Mergers, acquisitions, demergers, and spinoffs" among 60+ event types | Listed as covered; terms not detailed on page | Not detailed on page | Name changes and other listing-continuity events | [Databento corporate actions](https://databento.com/corporate-actions) |
| Nasdaq Daily List | — | — | Cash dividends, stock dividends, stock splits | New listings, delistings, symbol and name changes for Nasdaq-listed securities since 1999 (paid subscription) | [Nasdaq Trader Daily List](https://www.nasdaqtrader.com/Trader.aspx?id=DailyListPD) |

- Alpaca cautions that corporate actions "may not be available immediately after announcement" because of provider and processing delays; request `limit` max 1,000 — [Alpaca corporate actions reference](https://docs.alpaca.markets/reference/corporateactions-1)
- Databento corporate actions pricing: the Standard plan includes 1,000 symbols, each additional symbol $1 per month, symbols counted by unique ISIN — [Databento corporate actions](https://databento.com/corporate-actions)
- Massive KB articles conflict on scope: one says the events endpoint "currently only tracks ticker changes", another describes it as covering delistings, mergers and acquisitions (via search snippet); the article read directly says symbol changes only — [Massive KB: ticker changes and acquisitions](https://massive.com/knowledge-base/article/how-does-massive-handle-ticker-changes-and-acquisitions)
- Tiingo has ticker-level and bulk corporate-actions endpoints for distributions and splits in its API spec, with bulk access requiring an eligible plan; the Business plan lists "Corporate Actions" (third-party mirror and product page) — [Composio Tiingo toolkit docs](https://docs.composio.dev/toolkits/tiingo.md); [Tiingo EOD product page](https://www.tiingo.com/products/end-of-day-stock-price-data)

### Inferences
- A combined design covers most needs: Sharadar for mergers, spin-offs, ticker/name changes and delisting types since 1998; Massive (or Alpaca) for the special-versus-regular dividend flag that Sharadar lacks.
- Alpaca's feed is the only one read that flags special dividends and gives merger cash rates in the same endpoint, and it is available on a free account, but its history depth is undocumented.

### Gaps
- EODHD's dividend feed fields (whether special dividends are flagged) were not read in detail.
- Whether Tiingo's distributions endpoint distinguishes special dividends was not confirmed on a Tiingo page.
- FMP's corporate-action endpoints (mergers and acquisitions, symbol changes) could not be read.
- Alpha Vantage's dedicated dividends and splits endpoints were not reached in the documentation text retrieved.

## 12. Trading calendars: authoritative and maintained sources (added by coordinator)

### Takeaway
The exchanges publish forward calendars (NYSE: holidays and early closes for 2026–2028); history, including unscheduled closures back to 1885, is best taken from the maintained open-source library `pandas_market_calendars` (5.7.1, released 2026-12-07), with `exchange_calendars` (4.13.4, released 2026-11-29) as the related alternative. Provider endpoints are either forward-looking only (Massive) or bounded (Alpaca, 1970–2029).

### Cited Findings
- NYSE core session 9:30 a.m. to 4:00 p.m. ET; page lists holidays for 2026, 2027 and 2028 and early closes at 1:00 p.m. ET (2026: Friday November 27 and Thursday December 24; 2027: Friday November 26; 2028: Monday July 3 and Friday November 24); the page does not list historical or unscheduled closures — [NYSE hours and calendars](https://www.nyse.com/markets/hours-calendars)
- NYSE 2026 holidays as published: Jan 1, Jan 19, Feb 16, Apr 3, May 25, Jun 19, Jul 3 (observed), Sep 7, Nov 26, Dec 25 — [NYSE hours and calendars](https://www.nyse.com/markets/hours-calendars)
- `pandas_market_calendars`: version 5.7.1 released Dec 7, 2026; requires Python >=3.10; classifier "Development Status: 5 - Production/Stable"; one listed maintainer; releases throughout 2026; "does not request market hours from a server at runtime" — corrections arrive only by installing a newer release — [pandas-market-calendars on PyPI](https://pypi.org/project/pandas-market-calendars/)
- `pandas_market_calendars` NYSE calendar: "Exchange calendar for NYSE from 1885-01-01"; models Saturday trading until 1952, changes in trading hours (for example 10am–4pm from 1974, 9:30am–4pm from 1985), early closes ("Until 1993, the standard early close time for the NYSE was 2:00 PM. From 1993 onward, it has been 1:00 PM"), and ad-hoc closures such as September 11–14, 2001, Hurricane Sandy on 10/29/2012 and 10/30/2012, and national days of mourning (Reagan 2004, Ford 2007); caveats: many historical intraday breaks are "NOT IMPLEMENTED" and some times are coded as unknown; sources cited in the code include NYSE's closings PDF and an archived NYSE timeline — [pandas_market_calendars nyse.py source](https://raw.githubusercontent.com/rsheftel/pandas_market_calendars/master/pandas_market_calendars/calendars/nyse.py)
- `pandas_market_calendars` US equity calendars listed: NYSE, NASDAQ, NYSE_Arca, IEX; "As of v2.0 this package provides a mirror of all the calendars from the exchange_calendars package, which itself is the now maintained fork of the original trading_calendars package" — [pandas_market_calendars calendar list](https://pandas-market-calendars.readthedocs.io/en/latest/calendars.html); [pandas-market-calendars on PyPI](https://pypi.org/project/pandas-market-calendars/)
- `exchange_calendars`: version 4.13.4 released November 29, 2026; Python >=3.10,<4; classifier "4 - Beta"; one listed maintainer; "Calendars for more than 50 exchanges"; XNYS included; "All of the exchange calendars are maintained by user contributions"; no separate XNAS calendar in the table — [exchange-calendars on PyPI](https://pypi.org/project/exchange-calendars/)
- Alpaca calendar API (`/v2/calendar`): serves market days from 1970 to 2029 with open and close times that take early closures into account (via search snippet) — [Alpaca calendar reference](https://docs.alpaca.markets/reference/calendar-5)
- Massive `GET /v1/marketstatus/upcoming`: upcoming holidays with status "closed" or "early-close" for NYSE, NASDAQ, OTC; "forward-looking only"; included in all Stocks plans — [Massive market holidays docs](https://massive.com/docs/rest/stocks/market-operations/market-holidays)
- Non-Python reference: MathWorks `nyseclosures` covers "all known or anticipated closures from January 1, 1885 to December 31, 2070" (via search snippet) — [MathWorks nyseclosures](https://www.mathworks.com/help/finance/nyseclosures.html)

### Inferences
- A sound local design derives the historical calendar from `pandas_market_calendars` (NYSE from 1885, including special closes), pins the library version for reproducibility, and reconciles future years against the NYSE page each year.
- The observed set of trading dates in a full-market price archive (days on which the market printed) is an independent check on any library calendar.
- NYSE and Nasdaq share the same holiday schedule for regular equities in practice, but this was not confirmed on a Nasdaq page in this session.

### Gaps
- The official Nasdaq trading-calendar page could not be retrieved (the URL tried returned a 404 redirect).
- NYSE's own historical closings document was not opened; it is known only as a source cited in the `pandas_market_calendars` code.
- `exchange_calendars`' default date range for XNYS and its coverage of pre-1990 special closes were not confirmed.
- Whether Tiingo, EODHD or FMP offer holiday/calendar endpoints was not checked.
