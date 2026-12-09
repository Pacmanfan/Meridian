> **Provenance.** Verbatim copy of the data-acquisition specification the user pasted in chat on
> 2026-12-08, with the instruction "we're going to start with etrade for now" (request
> REQ-CHAT-20261208-002). It is human input and is not edited here; a change arrives as a new
> request. The citable requirements derived from it are in
> [data-acquisition.md](data-acquisition.md); what is implemented and planned is in
> [docs/architecture/12-data-acquisition.md](../architecture/12-data-acquisition.md). Everything
> below the rule is the user's text.

---

# MERIDIAN — FREE DATA ACQUISITION ENGINE
## Comprehensive Development and Implementation Prompt

**Project:** Meridian  
**Workstream:** Phase 0 / Initial Data Infrastructure  
**Priority:** High  
**Objective:** Build the initial data acquisition infrastructure and populate Meridian with the largest practical collection of freely accessible US financial, market, corporate, economic, and analyst-related information.

---

# 1. Mission

Build a robust, extensible, local-first data acquisition system for Meridian.

The immediate goal is to acquire as much useful historical and ongoing financial information as possible from free and individually accessible sources, without exceeding provider rate limits, violating licensing terms, or jeopardizing API access.

Meridian should become a persistent, searchable, point-in-time financial research archive.

We want to collect:

1. US equity prices and market information.
2. Company identities, ticker histories, and security identifiers.
3. Corporate fundamentals and financial statements.
4. SEC filings and filing metadata.
5. Insider transactions.
6. Institutional ownership and position disclosures.
7. Short interest and short-sale activity.
8. Analyst recommendations where accessible.
9. Earnings estimates and consensus information.
10. Economic indicators and historical revisions.
11. Treasury rates, credit spreads, and macroeconomic data.
12. Commodity and futures positioning information.
13. Market benchmarks and index constituents where available.
14. E*TRADE account and market information through the existing authorized API integration.
15. Any additional high-value free datasets discovered during implementation.

The objective is not to collect everything indiscriminately. It is to build the most useful archive possible while preserving data provenance, legal compliance, historical accuracy, and operational reliability.

**Do not assume that free API access automatically grants unlimited archival, redistribution, commercial, model-training, or automated-trading rights.**

---

# 2. Mandatory Development Rules

Before implementing anything:

- Inspect the existing Meridian repository.
- Read its architecture, development instructions, documentation, existing schemas, and integration conventions.
- Identify existing ingestion, database, job-management, API, and UI functionality.
- Reuse existing components wherever possible.
- Do not rewrite working components unnecessarily.
- Identify conflicts with the current architecture before making changes.
- Produce an initial implementation plan and identify any decisions that require approval.

Follow an audit-first, minimal-change, evidence-based development approach.

Do not claim a source is integrated until a successful request has been made, its response parsed, its records persisted, and its ingestion results verified.

Do not fabricate historical coverage, provider capabilities, API permissions, or successful ingestion statistics.

Do not expose credentials in logs, reports, screenshots, exception messages, or generated documentation.

---

# 3. Data Sources to Integrate

Implement each source as an independent adapter.

Adapters must be replaceable without changing the rest of Meridian.

## A. SEC EDGAR

**Priority: Critical**

Official documentation:
https://www.sec.gov/edgar/sec-api-documentation

Acquire:

- Company submissions.
- Company CIK information.
- Company facts.
- XBRL financial statements.
- 10-K filings.
- 10-Q filings.
- 8-K filings.
- 20-F filings.
- 6-K filings.
- Form 3, 4, and 5 insider transactions.
- Form 13F institutional holdings.
- Schedule 13D and 13G filings.
- Relevant proxy filings.
- Filing amendments and restatements.
- Filing acceptance timestamps.
- Filing accession numbers.
- Document metadata and references.

Where practical, acquire both structured XBRL information and the original filing documents.

Important requirements:

- Preserve original filing timestamps.
- Distinguish filing date from period end.
- Preserve amendments.
- Do not overwrite previously acquired filing information.
- Preserve the distinction between reported facts and later restatements.
- Normalize financial facts while retaining the original SEC context.
- Identify the company and security separately.

Explore SEC bulk archives before implementing large-scale individual requests.

Use the official SEC access policies and applicable request identification requirements.

SEC access policies:
https://www.sec.gov/about/developer-resources

Implement a conservative request scheduler. Never exceed published SEC request limits.

## B. FINRA

**Priority: High**

Developer catalog:
https://developer.finra.org/catalog

Investigate and integrate available public datasets covering:

- Short interest.
- Daily short-sale volume.
- OTC trading.
- Alternative Trading System aggregate volume.
- Market activity.
- Relevant historical downloadable datasets.

Preserve reporting dates, publication dates, settlement dates, and measurement types.

Do not conflate short interest with short-sale volume.

Determine which datasets offer historical bulk downloads and which require incremental API acquisition.

## C. Tiingo

**Priority: High**

Website:
https://www.tiingo.com/

Investigate available free individual-plan access.

Acquire where authorized:

- Daily OHLCV.
- Adjusted prices.
- Dividend information.
- Split information.
- Available historical data.
- Security metadata.

Important:

- Determine the actual free-plan limits before acquisition.
- Track unique-symbol limits.
- Track hourly and daily request limits.
- Avoid redundant requests.
- Identify delisted securities and recycled ticker limitations.
- Do not assume a free-plan entitlement includes permanent archival rights.

Prioritize a broad, useful universe rather than exhausting the quota on a handful of symbols.

## D. Alpaca

**Priority: High**

Website:
https://alpaca.markets/

Acquire available free-plan market information:

- Historical stock bars.
- Available live IEX data.
- Symbol metadata.
- Trading calendars.
- Available corporate actions.
- Other publicly accessible endpoints permitted by the account.

Understand the distinction between IEX data and consolidated US market data.

Never label IEX observations as consolidated market prices.

Investigate available historical coverage and the actual free-plan limits.

The existing Alpaca paper-trading capability may be useful for later integration testing, but do not create or submit orders as part of this acquisition project.

## E. FRED and ALFRED

**Priority: Critical**

Websites:
https://fred.stlouisfed.org/
https://alfred.stlouisfed.org/

Investigate the official API and acquire useful economic datasets.

Prioritize:

- Federal Funds Rate.
- Treasury yields.
- Treasury yield curve.
- CPI.
- PCE inflation.
- PPI.
- Unemployment.
- Payrolls.
- Initial jobless claims.
- GDP.
- Industrial production.
- Consumer sentiment.
- Retail sales.
- Housing starts.
- Existing home sales.
- Credit spreads.
- Financial conditions.
- Money supply.
- Recession indicators.
- Relevant foreign exchange series.
- Other relevant macroeconomic indicators.

Use ALFRED wherever possible to preserve historical vintages.

For every observation, preserve:

- Observation date.
- Original publication date where available.
- Vintage date.
- Retrieval timestamp.
- Revision history.
- Source series identifier.

**Important licensing restriction:**

FRED includes third-party copyrighted data. Do not assume all FRED series can be archived or used for model training.

Maintain series-specific licensing metadata.

Do not use a restricted FRED series as an unrestricted permanent archive.

## F. OpenFIGI

**Priority: High**

Documentation:
https://www.openfigi.com/api

Use for security identification and mapping.

Acquire and maintain mappings among:

- Ticker.
- FIGI.
- Composite FIGI.
- Share-class FIGI.
- Exchange.
- Security type.
- CUSIP where authorized and supplied.
- ISIN where authorized and supplied.

Use it to improve the Meridian security master.

Respect API request limits, batch limits, and authentication requirements.

Never assume a ticker uniquely identifies a security across time.

## G. Alpha Vantage

**Priority: High**

Website:
https://www.alphavantage.co/

Investigate the available free and individually accessible endpoints.

Prioritize:

- Earnings estimates.
- EPS estimates.
- Revenue estimates.
- Estimate ranges.
- Analyst counts.
- Available historical estimate snapshots.
- Earnings calendars.
- Earnings history.
- Fundamental data.
- Daily and weekly price data where useful.

Pay special attention to the consensus endpoints.

We want to establish a point-in-time consensus archive.

For every snapshot:

- Store the complete raw response.
- Store the local acquisition timestamp.
- Store the provider's own timestamps if available.
- Preserve fiscal period identifiers.
- Never overwrite previous snapshots.
- Track changes between successive snapshots.
- Preserve the exact endpoint and request parameters.

Determine whether the free plan can support the desired universe.

If the request budget is insufficient, design a prioritized collection schedule rather than exceeding the limits.

Do not treat a historical value returned today as proof that it was available on that historical date.

**Important:** Alpha Vantage's retention and model-training terms must be checked. Flag unresolved permissions before long-term archival.

## H. CFTC

**Priority: Medium**

Website:
https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm

Acquire historical Commitments of Traders datasets where available.

Prioritize:

- Futures positioning.
- Managed money positions.
- Commercial positions.
- Non-commercial positions.
- Changes in positioning.
- Relevant commodity and financial futures.

Preserve reporting dates and publication dates.

These datasets can support macroeconomic and market-regime analysis.

## I. Bureau of Labor Statistics

**Priority: High**

Website:
https://www.bls.gov/developers/

Acquire:

- CPI.
- PPI.
- Employment.
- Unemployment.
- Wage growth.
- Productivity.
- Industry employment.
- Relevant inflation and labor-market indicators.

Use official APIs and published bulk datasets.

Preserve historical revisions and release timing wherever available.

## J. Bureau of Economic Analysis

**Priority: High**

Website:
https://www.bea.gov/

Acquire:

- GDP.
- Personal consumption expenditures.
- Corporate profits.
- Personal income.
- Disposable income.
- Relevant industry-level data.
- International trade.
- Other useful macroeconomic datasets.

Preserve vintage and publication information where available.

## K. E*TRADE

**Priority: Critical for broker integration**

The user already has an E*TRADE brokerage account and has supplied developer credentials to the development AI.

Integrate using the authorized E*TRADE developer API.

Official developer portal:
https://developer.etrade.com/

The existing credentials are sensitive secrets.

Requirements:

- Do not print, echo, or expose credentials.
- Do not commit secrets to Git.
- Do not put credentials in configuration examples.
- Store secrets in environment variables or an appropriate local secrets store.
- Do not log OAuth signatures, tokens, or account identifiers.
- Keep brokerage credentials separate from market-data provider credentials.
- Use the existing account only after verifying authorization and permissions.

Investigate and implement permitted read-only operations:

- Account list.
- Account balances.
- Buying power.
- Positions.
- Account status.
- Order history.
- Open orders.
- Order status.
- Available market quotes.
- Trading calendar information.

The acquisition engine must not place, modify, or cancel orders.

Do not initiate any transaction, transfer, withdrawal, or other account-changing operation.

Use the sandbox for any necessary API behavior tests.

The production account must remain read-only during this workstream.

Account data is sensitive and must receive separate access controls and encryption protections.

Record the E*TRADE authentication lifecycle and midnight Eastern expiration behavior. Design token refresh and reauthorization handling explicitly rather than assuming a permanent session.

## L. Additional Free Sources to Investigate

Do not limit discovery to the list above.

Investigate whether these provide useful, legally accessible datasets:

- Nasdaq Data Link free datasets.
- Nasdaq Trader symbol directories and reference data.
- NYSE published reference data.
- Treasury Fiscal Data.
- US Census Bureau economic datasets.
- Federal Reserve Board data.
- US Energy Information Administration.
- USDA datasets where relevant.
- Public company investor-relations historical earnings releases.
- Company-hosted SEC filing mirrors, where permitted.
- Official exchange calendars.
- Public corporate action announcements.
- Official government statistical releases.

For every additional source, document its value, access method, historical depth, licensing, request limits, and operational cost.

Do not add a source merely because it exists. It should contribute meaningful information.

---

# 4. Analyst Intelligence Discovery

This is a particularly important research area.

The existing Phase 0 report identified historical analyst-event information as one of Meridian's largest data gaps.

Investigate every legitimate free or low-cost source for:

- Analyst upgrades.
- Analyst downgrades.
- Initiations.
- Suspensions.
- Price-target increases.
- Price-target decreases.
- Consensus ratings.
- Consensus price targets.
- EPS estimate changes.
- Revenue estimate changes.
- Earnings surprises.
- Analyst identities.
- Brokerage identities.

Investigate:

- Publicly available Benzinga material.
- Alpha Vantage endpoints.
- Finnhub free-tier capabilities.
- Financial Modeling Prep free-tier capabilities.
- Nasdaq Data Link.
- Company earnings releases.
- Public broker research summaries.
- Publicly available analyst recommendation records.

For each source, establish:

1. Is there a documented API?
2. Is historical data available?
3. How far back?
4. Are publication timestamps available?
5. Are analyst and brokerage identities available?
6. Are original and revised values available?
7. Can the data be retained?
8. Can the data be used in personal statistical models?
9. Can it be sent to local or hosted AI?
10. What are the free-tier limits?

Do not scrape websites or bypass paywalls, authentication, anti-bot protections, or access controls.

Do not assume that a public web page grants permission to collect and permanently archive its contents.

If a source is only useful through an undocumented or prohibited scraping method, document it as unavailable rather than implementing it.

**A critical objective is to identify which analyst-related datasets we can begin collecting prospectively, even if historical data is unavailable.**

---

# 5. Acquisition Architecture

Build a reusable acquisition framework rather than a collection of one-off scripts.

Recommended logical structure:

- Provider registry.
- Provider adapters.
- Dataset registry.
- Request scheduler.
- Rate-limit manager.
- Acquisition job manager.
- Historical backfill engine.
- Incremental update engine.
- Raw response archive.
- Normalization pipeline.
- Validation engine.
- Provenance and licensing registry.
- Retry and recovery system.
- Monitoring and reporting.
- API and dashboard integration.

Every provider adapter must implement a consistent interface.

Conceptually:

- Discover available datasets.
- Report provider capabilities.
- Report current request limits.
- Estimate acquisition scope.
- Submit an acquisition job.
- Fetch a batch of records.
- Validate the response.
- Persist raw records.
- Normalize records.
- Report progress.
- Report failures.
- Resume interrupted jobs.
- Support incremental updates.

Provider-specific behavior must remain inside its adapter.

Do not spread vendor-specific API assumptions throughout Meridian.

---

# 6. Rate Limiting and Responsible Acquisition

This is a mandatory requirement, not an optional optimization.

We must protect every provider relationship.

## A. Centralized rate-limit manager

Implement a shared rate-limit manager that understands:

- Requests per second.
- Requests per minute.
- Requests per hour.
- Requests per day.
- Monthly unique-symbol limits.
- Concurrent request limits.
- Batch-size limits.
- Endpoint-specific limits.
- Provider-wide limits.

Do not assume all endpoints share the same quota.

The rate limiter must operate across all workers. Multiple simultaneous jobs must never independently consume the full provider quota.

## B. Conservative operating defaults

When a provider publishes a maximum request rate:

- Begin at no more than 50% of the published maximum.
- Reduce further if the provider has unstable responses.
- Use a conservative daily budget.
- Reserve capacity for incremental updates and retries.
- Avoid using the entire monthly quota on historical backfills.

When no official rate limit is published:

- Begin with one request every two seconds.
- Use no more than one concurrent request per provider.
- Increase only after confirming that the provider explicitly permits higher throughput.

These are starting defaults, not permission to exceed any stricter provider restriction.

## C. Backoff

Implement exponential backoff with jitter for transient errors.

Handle:

- HTTP 429.
- HTTP 500.
- HTTP 502.
- HTTP 503.
- HTTP 504.
- Connection timeouts.
- Temporary DNS or network failures.
- Provider maintenance.

Honor Retry-After headers.

If a provider returns 429:

1. Stop issuing requests to the affected endpoint or quota scope.
2. Record the event.
3. Honor the requested waiting period.
4. Resume cautiously.
5. Reduce the effective request rate if throttling repeats.

Never rotate API keys, IP addresses, or accounts to bypass a provider's restrictions.

Never evade a rate limit by distributing requests across multiple credentials.

## D. Cache and deduplicate

Before issuing a request:

- Check whether the requested data is already stored.
- Check the last successful acquisition.
- Determine whether the provider's record has changed.
- Avoid fetching unchanged historical data repeatedly.
- Use conditional requests where supported.
- Reuse downloaded bulk archives when permitted.

Implement request fingerprints and idempotent ingestion.

## E. Scheduling

Prioritize acquisition:

1. Initial historical backfills.
2. Daily incremental updates.
3. Time-sensitive events.
4. Lower-priority supplementary datasets.

Maintain a configurable schedule for each provider.

Do not launch all backfills simultaneously.

Provide a global pause/resume control and individual provider pause/resume controls.

---

# 7. Historical Backfill Strategy

The initial acquisition should cover the broadest practical US equity universe.

Build the universe using:

- NYSE.
- NASDAQ.
- NYSE American.
- Available ETFs and relevant funds.
- Delisted securities wherever available.

Do not limit the archive to today's active tickers.

Preserve delisted and bankrupt companies where source coverage permits.

Use stable security identifiers rather than ticker symbols as primary keys.

The historical backfill engine must:

- Determine the provider's available historical range.
- Divide acquisition into manageable date ranges.
- Respect batch limits.
- Resume from the last successfully completed range.
- Avoid duplicate records.
- Track missing periods.
- Report provider coverage gaps.
- Avoid repeatedly downloading already archived data.

Build an acquisition coverage matrix for each provider and dataset.

Example:

| Dataset | Earliest date | Latest date | Securities | Missing periods | Status |
|---|---|---|---|---|---|
| Daily prices | Provider-specific | Current | Count | Count | Status |
| SEC filings | Provider-specific | Current | Count | Count | Status |
| Insider activity | Provider-specific | Current | Count | Count | Status |
| Earnings estimates | Provider-specific | Current | Count | Count | Status |
| Short interest | Provider-specific | Current | Count | Count | Status |

All values must be calculated from actual ingestion results.

---

# 8. Data Storage and Provenance

Meridian must preserve original records.

Do not store only normalized values.

For each acquired record, preserve as applicable:

- Provider.
- Provider product.
- Dataset.
- Endpoint.
- Provider record ID.
- Security identifier.
- Original ticker.
- Event timestamp.
- Publication timestamp.
- Observation timestamp.
- Retrieval timestamp.
- Historical period.
- Raw payload.
- Normalized payload.
- Data version.
- License identifier.
- Acquisition job ID.
- Validation status.
- Transformation history.

Distinguish:

**Event time:** When something happened.

**Publication time:** When the source made the information available.

**Observation time:** The historical period the data describes.

**Retrieval time:** When Meridian acquired the information.

These timestamps are essential for point-in-time backtesting.

A historical financial fact published after a trading date must never appear in a simulation before it was actually available.

## Raw archive

Use immutable raw records wherever permitted by the source agreement.

Prefer:

- PostgreSQL for structured operational data.
- Parquet for analytical archives.
- Object storage or a local filesystem abstraction for large raw payloads.

Preserve raw response payloads in a format that can be reprocessed after normalization code improves.

Do not modify original records when correcting normalization logic.

---

# 9. Licensing and Data Rights Enforcement

Implement a provider and dataset licensing registry.

For every dataset, record:

- Terms URL.
- Agreement date.
- Account type.
- Personal or professional status.
- Retention permissions.
- Cancellation deletion obligations.
- Model-training permissions.
- Hosted AI permissions.
- Local AI permissions.
- Derived-data restrictions.
- Redistribution restrictions.
- Automated trading permissions.
- Non-display use restrictions.
- Applicable request limits.
- Unresolved questions.

Represent permissions explicitly:

- Allowed.
- Prohibited.
- Conditional.
- Unknown.

Unknown must never be interpreted as Allowed.

Build deletion lineage so Meridian can identify records and derived artifacts affected by an expired license or a deletion requirement.

This includes:

- Raw files.
- Normalized tables.
- Analytical features.
- Derived datasets.
- Embeddings.
- Caches.
- Exports.
- AI prompts and outputs where required.
- Backups, subject to applicable contractual requirements.

Do not begin large-scale collection from a source with unresolved retention rights until the terms have been reviewed.

For datasets whose terms permit only temporary access, implement expiration and deletion controls.

Do not assume that a free API is automatically suitable for permanent storage.

---

# 10. Data Quality and Validation

Every acquisition pipeline must validate its output.

Checks should include:

- Missing fields.
- Invalid timestamps.
- Duplicate records.
- Invalid security identifiers.
- Impossible prices.
- Negative volume.
- Invalid financial values.
- Currency mismatches.
- Corporate-action inconsistencies.
- Unexpected gaps.
- Unexpected changes in record counts.
- Historical coverage discontinuities.
- Provider schema changes.

Cross-check overlapping datasets where possible.

Examples:

- Tiingo versus Alpaca daily bars.
- SEC XBRL facts versus reported financial statements.
- FRED versus original government statistical sources.
- OpenFIGI versus SEC CIK mappings.

Do not silently merge conflicting records.

Preserve source-specific values and record discrepancies.

Provide a quality score and validation report for every dataset.

---

# 11. Consensus Snapshot Collector

This is one of the highest-priority components.

We have identified a substantial historical gap in analyst earnings estimates.

Build a collector capable of capturing periodic snapshots of available consensus data.

For every covered security and fiscal period, preserve:

- EPS consensus.
- EPS high estimate.
- EPS low estimate.
- Analyst count.
- Revenue consensus.
- Revenue high estimate.
- Revenue low estimate.
- Analyst count where available.
- Fiscal period.
- Provider.
- Retrieval timestamp.
- Provider timestamp.
- Raw response.

Never overwrite a previous snapshot.

Build revision comparisons between snapshots.

Track:

- Consensus increases.
- Consensus decreases.
- Revision magnitude.
- Revision frequency.
- Revision breadth.
- Changes in analyst coverage.
- Time since last revision.

Store the original snapshot even if later snapshots contain revised values.

Use a prioritized universe if request quotas prevent full coverage.

The collector should be designed to operate continuously, with scheduling configurable by universe and provider.

Before persistent acquisition, verify retention rights for the selected source.

---

# 12. E*TRADE Integration Requirements

The user has supplied E*TRADE developer credentials to the development AI.

Integrate with the existing authorized API credentials.

Do not ask the user to paste them into source files or documentation.

Implement:

- OAuth lifecycle.
- Credential validation.
- Read-only account access.
- Account balance retrieval.
- Position retrieval.
- Open order retrieval.
- Order history retrieval.
- Market quote retrieval where permitted.
- Connection-health monitoring.
- Token expiration monitoring.
- Reauthorization notifications.

**Absolutely no order placement or modification in this workstream.**

Do not enable trade-related MCP tools.

Do not modify account settings.

Do not transfer funds.

Do not place test orders in the real account.

If the API supports a sandbox, use it for any necessary write-operation testing.

Keep E*TRADE account information encrypted and isolated from general market-data records.

---

# 13. Dashboard and Operational Visibility

Add a Data Acquisition section to Meridian's web dashboard.

It should display:

### Provider status

- Provider name.
- Connection status.
- Authentication status.
- Last successful request.
- Last failure.
- Rate-limit status.
- Available quota if known.
- Current acquisition activity.

### Dataset status

- Dataset name.
- Historical coverage.
- Number of records.
- Number of securities.
- Last update.
- Data quality.
- Licensing status.
- Acquisition progress.

### Job controls

- Start acquisition.
- Pause acquisition.
- Resume acquisition.
- Cancel job.
- Retry failed batches.
- View detailed logs.

### Global overview

- Total records acquired.
- Total historical coverage.
- Number of securities covered.
- Number of datasets.
- Storage consumed.
- Provider errors.
- Missing-data warnings.
- Upcoming scheduled jobs.

Never expose API secrets or account credentials in the dashboard.

Include an emergency global pause button that stops new acquisition requests without corrupting in-progress data.

---

# 14. API and MCP Integration

Expose acquisition functionality through Meridian's existing application services.

REST API capabilities should include:

- List providers.
- Get provider status.
- List datasets.
- Get dataset coverage.
- Start acquisition.
- Get job status.
- Pause/resume job.
- Cancel job.
- Retrieve data-quality reports.
- Retrieve acquisition history.
- Retrieve licensing metadata.

MCP tools should include carefully scoped equivalents:

- `list_data_providers`
- `get_provider_status`
- `list_available_datasets`
- `get_dataset_coverage`
- `start_data_acquisition`
- `get_acquisition_job_status`
- `pause_acquisition_job`
- `resume_acquisition_job`
- `cancel_acquisition_job`
- `get_data_quality_report`
- `get_data_license_status`

All operations must use the same application services as the dashboard and REST API.

Acquisition jobs should return opaque job IDs rather than holding an MCP request open for lengthy downloads.

The acquisition system must never grant an AI agent permission to bypass rate limits, licensing controls, or provider restrictions.

---

# 15. Additional Data Source Discovery

After implementing the known sources, conduct a structured search for additional free datasets.

Look for:

- Public market data.
- Historical equity information.
- Corporate actions.
- Analyst recommendation information.
- Earnings estimates.
- Financial statement data.
- Insider activity.
- Institutional ownership.
- Short interest.
- Macroeconomic information.
- Sector and industry classifications.
- Historical index constituents.
- Market calendars.
- Corporate event calendars.

Investigate official government, exchange, academic, and public-data repositories.

For every candidate source, create a discovery record:

| Field | Description |
|---|---|
| Provider | Organization |
| Dataset | Available information |
| Historical depth | Earliest available date |
| Access | API, bulk download, or other permitted method |
| Cost | Free or paid |
| Rate limits | Published limits |
| Authentication | Required or not |
| Retention | Permitted, prohibited, or unknown |
| Model training | Permitted, prohibited, or unknown |
| Coverage | Instruments and geography |
| Recommendation | Integrate, investigate, or reject |

Do not scrape sites indiscriminately.

Prefer official APIs and downloadable public datasets.

Do not bypass paywalls, CAPTCHAs, anti-bot measures, login restrictions, or technical access controls.

If automated website collection is considered, require explicit confirmation that the site permits it.

---

# 16. Testing Requirements

Implement tests for:

- Provider authentication.
- Rate-limit enforcement.
- Concurrent job scheduling.
- HTTP 429 handling.
- Retry-After handling.
- Exponential backoff.
- Interrupted downloads.
- Job recovery.
- Duplicate prevention.
- Idempotent ingestion.
- Schema changes.
- Data validation.
- Timestamp normalization.
- License enforcement.
- Deletion lineage.
- Credential redaction.
- E*TRADE token expiration.
- Read-only brokerage permissions.

Use mocked responses and sandbox environments for tests.

Never test by exceeding real provider rate limits.

Never use the production E*TRADE account to test order submission.

Create repeatable integration tests that can run without real API credentials.

---

# 17. Implementation Sequence

Work in the following order.

## Stage 1 — Audit and foundation

- Inspect the repository.
- Identify current architecture and existing ingestion components.
- Establish provider registry.
- Establish dataset registry.
- Implement centralized rate-limit manager.
- Implement acquisition job model.
- Implement provenance and licensing metadata.
- Implement secure credential configuration.

Deliver a concise architecture and implementation report.

## Stage 2 — Highest-value free sources

Integrate:

1. SEC EDGAR.
2. FRED/ALFRED.
3. BLS.
4. BEA.
5. FINRA.
6. OpenFIGI.
7. CFTC.

Use official APIs and bulk downloads where permitted.

Test each adapter with a small sample before starting historical acquisition.

## Stage 3 — Equity data

Integrate:

1. Tiingo.
2. Alpaca.

Determine actual free-plan entitlements and historical coverage.

Build a broad security universe.

Start historical acquisition using conservative request budgets.

## Stage 4 — Estimates and analyst intelligence

Integrate accessible Alpha Vantage endpoints.

Investigate Finnhub, FMP, Nasdaq Data Link, and other legitimate sources.

Build the consensus snapshot collector.

Document historical gaps and unresolved licensing questions.

## Stage 5 — E*TRADE

Validate existing developer credentials.

Implement read-only account and market-data access.

Confirm token lifecycle and API permissions.

Do not enable live order operations.

## Stage 6 — Historical acquisition

Once the individual adapters have passed testing:

- Begin historical backfills.
- Use conservative request budgets.
- Persist raw responses.
- Normalize and validate data.
- Track coverage.
- Resume interrupted jobs.
- Begin recurring incremental collection.

## Stage 7 — Operational interface

Implement the Data Acquisition dashboard and MCP/REST interfaces.

Provide clear visibility into progress, failures, quota consumption, and data coverage.

---

# 18. Required Deliverables

At completion, provide:

1. Repository audit summary.
2. Implemented acquisition architecture.
3. List of integrated providers.
4. List of integrated datasets.
5. Provider capability matrix.
6. Rate-limit configuration and enforcement details.
7. Licensing and retention matrix.
8. Historical coverage report.
9. Security master status.
10. Database schema changes.
11. Raw archive layout.
12. Acquisition job architecture.
13. Data validation results.
14. E*TRADE integration status.
15. Dashboard functionality.
16. REST API documentation.
17. MCP tool documentation.
18. Automated test results.
19. Storage consumption report.
20. Outstanding licensing questions.
21. Failed or inaccessible data sources.
22. Recommended next integrations.

For every dataset, report actual measured results, not estimates presented as completed work.

---

# 19. Acceptance Criteria

The initial workstream is successful when:

- Multiple independent data sources are integrated.
- Each adapter respects its published rate limits.
- Multiple jobs share a centralized rate-limit manager.
- Historical backfills can be resumed.
- Duplicate records are prevented.
- Raw responses are preserved where permitted.
- Every record has appropriate source and timestamp metadata.
- Licensing restrictions are represented in the system.
- Data quality checks operate.
- Acquisition progress is visible in the dashboard.
- REST and MCP can initiate and monitor jobs.
- E*TRADE can be accessed through its authorized read-only API integration.
- No production brokerage order has been submitted.
- A repeatable test suite verifies the essential behavior.

---

# 20. Final Instructions

Do not build an enormous collection of disconnected scripts.

Build Meridian's reusable data acquisition infrastructure.

The first objective is to establish a reliable, compliant, continuously operating data foundation.

The second objective is to maximize historical coverage.

The third objective is to begin accumulating information that cannot be recovered later, especially consensus estimate snapshots and prospective analyst events.

Be aggressive about discovering free information, but conservative about provider access, retention, and permissions.

Do not spend money without presenting the gap that the purchase would close.

Do not silently upgrade to paid plans.

Do not subscribe to services, create new accounts, or accept contractual terms on the user's behalf.

If a source requires payment, professional status, special authorization, or unresolved licensing permission, document the limitation and continue with other sources.

**The desired outcome is a growing, locally controlled, historically useful financial intelligence archive that can eventually support Meridian's quantitative research, predictive models, portfolio analysis, and trading infrastructure.**
