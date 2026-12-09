> **Provenance.** Verbatim copy of the master specification supplied by the user in chat on
> 2026-12-08 (request REQ-CHAT-20261208-001). It is human input and is not edited here; a change to
> the specification arrives as a new request. The citable requirements derived from it are in
> [platform.md](platform.md); the response to section 45 is in
> [docs/architecture/](../architecture/00-index.md). Everything below the rule is the user's text.

---

# MERIDIAN
# MASTER PROJECT ARCHITECTURE & DEVELOPMENT SPECIFICATION

**Project:** Meridian  
**Project Type:** AI-native quantitative financial research, intelligence, and algorithmic trading platform  
**Primary Language:** Python  
**Deployment:** Local-first, self-hosted  
**Primary Interface:** Comprehensive browser-based web application  
**AI Architecture:** Provider-independent AI Gateway, MCP server, agent orchestration, automation engine  
**External Interfaces:** REST API, MCP, Python SDK  
**Initial Investment Universe:** US-listed equities — NYSE, NASDAQ, and NYSE American  
**Initial Research Focus:** Historical market data, analyst upgrades, downgrades, earnings estimate revisions, price target revisions, and predictive performance  
**Long-Term Objective:** A sophisticated AI-assisted quantitative research and automated trading environment

---

# PART I — PROJECT VISION

## 1. What We Are Building

Meridian is a locally operated financial intelligence and algorithmic trading platform.

It is designed to acquire, preserve, analyze, and interpret financial information, discover predictive relationships, develop trading strategies, monitor financial markets, and eventually execute approved trading strategies through external brokerage APIs.

However, Meridian is not simply a stock screener, trading bot, or financial dashboard.

Its central purpose is to provide a persistent, intelligent research environment where both humans and AI agents can investigate financial markets and operate sophisticated quantitative tools.

The system must be designed around three primary capabilities:

### A. Financial intelligence

- Acquire large historical financial datasets.
- Preserve historical market prices and corporate actions.
- Acquire analyst recommendations and earnings estimates.
- Preserve every observable information change.
- Identify significant financial information events.
- Reconstruct what was known at any historical point in time.
- Investigate relationships between information events and subsequent market performance.
- Generate and evaluate predictive signals.

### B. AI-assisted research and automation

- Connect to local and hosted AI models.
- Expose application capabilities through MCP.
- Provide a comprehensive REST API.
- Provide a Python SDK.
- Allow AI agents to query data and launch research.
- Automate recurring investigations.
- Monitor market information.
- Develop and evaluate candidate strategies.
- Maintain persistent research history.
- Generate reports and recommendations.
- Operate application workflows with configurable permissions.

### C. Algorithmic trading

- Develop configurable trading strategies.
- Evaluate portfolio opportunities.
- Manage positions and risk.
- Support multiple brokerage integrations.
- Provide paper trading.
- Track orders, executions, and account state.
- Eventually execute approved trading strategies automatically.

**The central architectural principle: AI should be at the heart of Meridian, but the financial engine must remain deterministic, auditable, and independently authoritative.**

AI should be able to operate the platform, not replace the financial systems responsible for calculating and validating its results.

## 2. Development Philosophy

Build Meridian incrementally.

The complete architecture must accommodate the long-term vision, but initial development should focus on the historical data and research foundation.

Do not attempt to implement the entire system in one development cycle.

Do not build premature infrastructure simply because it might be useful someday.

At the same time, establish clean subsystem boundaries and interfaces so later capabilities can be added without extensive rewrites.

The system should be useful even if live trading is never enabled.

Priorities:

1. Historical data quality.
2. Historical analyst information availability.
3. Reproducible quantitative research.
4. Predictive validation.
5. AI-assisted operation.
6. Live intelligence and automation.
7. Portfolio and risk management.
8. Paper trading.
9. Controlled live trading.

---

# PART II — OVERALL SYSTEM ARCHITECTURE

## 3. Architectural Overview

Design Meridian as a modular Python application with independently testable services.

Start with a modular monolith rather than premature microservices.

Use background workers and event-driven communication where appropriate.

The architecture must expose the same underlying application services to:

- Web dashboard.
- REST API.
- MCP server.
- Python SDK.
- Internal automation engine.
- AI agents.

The interfaces must not implement independent financial calculations.

They must invoke shared application services.

### Proposed architectural layers

**Layer 1 — User and AI interfaces**

- Web application.
- REST API.
- MCP server.
- Python SDK.
- AI assistant interface.
- Automation management interface.

**Layer 2 — Application services**

- Data acquisition services.
- Security master.
- Financial research services.
- Prediction services.
- Strategy services.
- Portfolio services.
- Risk services.
- Trading services.
- Reporting services.

**Layer 3 — Intelligence and orchestration**

- AI Gateway.
- Agent manager.
- Research orchestrator.
- Automation engine.
- Event bus.
- Workflow scheduler.
- Background job workers.

**Layer 4 — Financial data infrastructure**

- PostgreSQL.
- Parquet analytical archives.
- Historical event records.
- Market data.
- Corporate actions.
- Research experiments.
- Model artifacts.
- Trading ledger.
- Audit records.

**Layer 5 — External providers**

- Market data vendors.
- Analyst data vendors.
- Financial information providers.
- AI model providers.
- Brokerage APIs.
- Notification providers.

## 4. Technology Stack

Evaluate the following stack and recommend changes only where justified.

### Backend

- Python.
- FastAPI.
- Pydantic.
- SQLAlchemy or equivalent database abstraction.
- Alembic database migrations.
- Async processing where appropriate.

### Quantitative engine

- NumPy.
- Polars.
- Pandas where useful.
- SciPy.
- Statsmodels.
- Scikit-learn.
- XGBoost.
- LightGBM.
- Specialized financial libraries where justified.

### Database and storage

- PostgreSQL.
- Evaluate TimescaleDB versus native partitioning.
- Parquet for analytical datasets.
- Local filesystem or compatible object storage.
- Redis only where it provides a meaningful benefit.
- Persistent job and event records.

### Frontend

Evaluate a modern web stack such as:

- React.
- TypeScript.
- A suitable component framework.
- Plotly or equivalent charting.
- Responsive dashboard layouts.

The frontend must support a sophisticated research and trading interface rather than a simple administrative panel.

### Deployment

- Local Python application.
- Docker Compose where beneficial.
- Local PostgreSQL.
- Configurable data directories.
- Background workers.
- Local browser access.
- Secure optional remote access.

Avoid requiring a cloud-hosted backend.

### Engineering requirements

- Typed interfaces.
- Dependency management.
- Database migrations.
- Structured logging.
- Automated tests.
- Linting and formatting.
- Documentation.
- Configuration management.
- Reproducible builds.

---

# PART III — FINANCIAL DATA INFRASTRUCTURE

## 5. Historical Financial Data Acquisition

Historical data acquisition is the first major engineering priority.

Meridian must support multiple data providers through interchangeable adapters.

Do not hardcode the application around a single vendor.

### Market data

Acquire, where available:

- Daily OHLCV.
- Intraday prices.
- Historical trades.
- Bid and ask.
- Trading volume.
- Adjusted prices.
- Unadjusted prices.
- Benchmark index data.
- Corporate actions.
- Trading calendars.

### Analyst information

Acquire:

- Analyst upgrades.
- Analyst downgrades.
- Recommendation initiations.
- Recommendation terminations.
- Recommendation reversals.
- Buy, Hold, Sell classifications.
- Overweight, Neutral, Underweight classifications.
- Price target changes.
- Historical analyst identities.
- Brokerage information.
- Historical recommendation history.

### Earnings estimates

Acquire:

- EPS estimates.
- Revenue estimates.
- EBITDA estimates.
- Fiscal period identifiers.
- Individual analyst estimates where available.
- Consensus estimates.
- Historical consensus snapshots.
- Number of contributing analysts.
- Estimate dispersion.
- Upward and downward revisions.
- Revision magnitude.
- Revision timestamps.

### Additional financial information

Design for later integration of:

- SEC filings.
- Earnings announcements.
- Earnings surprises.
- Corporate guidance.
- Financial statements.
- Fundamental metrics.
- Institutional ownership.
- Sector and industry classifications.
- Macroeconomic indicators.
- Relevant financial news.

## 6. Provider Research and Evaluation

Before selecting providers, conduct a dedicated investigation.

Candidates include:

- LSEG / Refinitiv.
- FactSet.
- S&P Capital IQ.
- Zacks.
- Financial Modeling Prep.
- Massive.
- Nasdaq Data Link.
- Alpha Vantage.
- Other institutional and independent sources.

Evaluate each provider on:

- Historical depth.
- Analyst recommendation coverage.
- Historical earnings estimate coverage.
- Publication timestamps.
- Analyst identity availability.
- API capabilities.
- Bulk download capabilities.
- Historical completeness.
- Data quality.
- Pricing.
- Licensing.
- Retention rights.
- Model training permissions.
- Automated trading permissions.
- Redistribution restrictions.

Do not assume that an API's ability to return historical data grants the right to archive, train models on, share, or use that information for automated trading.

Create a provider comparison matrix.

Identify a practical initial combination that balances data quality, affordability, coverage, and licensing.

Estimate the financial cost of obtaining meaningful historical analyst information.

Do not begin large-scale acquisition until the provider strategy has been reviewed.

## 7. Immutable Event-Centric Data Architecture

Preserve financial information changes as historical events.

Do not store only the latest analyst recommendation or estimate.

Example:

An analyst changes a recommendation:

- Previous: Hold.
- New: Buy.
- Analyst.
- Brokerage.
- Security.
- Event timestamp.
- Publication timestamp.
- Observation timestamp.
- Provider.
- Source reference.

An earnings estimate changes:

- Previous EPS estimate.
- New EPS estimate.
- Revision percentage.
- Fiscal period.
- Analyst identity where available.
- Consensus before and after.
- Number of contributing analysts.
- Source and timestamps.

Maintain three separate timestamps:

1. Event time.
2. Publication time.
3. Observation time.

The distinction is mandatory.

Meridian must be capable of reconstructing what information was actually available to an investor at a historical moment.

Preserve:

- Original source records.
- Normalized records.
- Provider identifiers.
- Correction history.
- Data provenance.
- Validation status.
- Ingestion history.

Corrections must not silently erase the original historical record.

## 8. Security Master

Implement permanent security identities independent of tickers.

Support:

- Ticker changes.
- Company name changes.
- Multiple share classes.
- ADRs.
- Mergers.
- Acquisitions.
- Spin-offs.
- Delisted securities.
- Bankruptcies.
- Corporate reorganizations.

Historical universes must include companies that no longer exist.

Avoid survivorship bias.

Initially support US-listed equities across NYSE, NASDAQ, and NYSE American.

The architecture should allow expansion into ETFs, options, and other instruments later.

## 9. Corporate Actions and Total Returns

Implement a robust corporate actions model.

Account for:

- Stock splits.
- Reverse splits.
- Cash dividends.
- Special dividends.
- Spin-offs.
- Mergers.
- Acquisitions.
- Delistings.
- Ticker changes.
- Delisting returns.
- Distributions.

Maintain the ability to distinguish adjusted prices, raw prices, and total-return calculations.

Dividend reinvestment and cash-dividend treatment must be explicit.

---

# PART IV — QUANTITATIVE RESEARCH

## 10. Historical Research Engine

The Research Engine is the initial center of gravity.

Build an environment that allows the user and AI agents to investigate relationships between financial information events and subsequent market performance.

Examples:

- How do stocks perform after analyst upgrades?
- Do upgrades accompanied by positive EPS revisions perform better?
- Does a large price target increase predict stronger performance?
- Do multiple analyst upgrades create a stronger signal?
- Does analyst historical accuracy matter?
- Does consensus estimate acceleration provide predictive value?
- How quickly does the information lose predictive value?
- Do these relationships change by sector?
- Do they change across market regimes?

### Forward-looking horizons

Support:

- 1 trading day.
- 5 trading days.
- 10 trading days.
- 21 trading days.
- 63 trading days.
- 126 trading days.
- 252 trading days.
- Custom horizons.

### Performance calculations

Calculate:

- Absolute returns.
- Benchmark-relative returns.
- Excess returns.
- Win rate.
- Mean return.
- Median return.
- Return distributions.
- Volatility.
- Maximum adverse excursion.
- Maximum favorable excursion.
- Drawdown.
- Risk-adjusted performance.

### Research filters

Allow filtering by:

- Sector.
- Industry.
- Market capitalization.
- Security.
- Analyst.
- Brokerage.
- Upgrade magnitude.
- Revision magnitude.
- Price target changes.
- Number of analysts.
- Market regime.
- Date range.
- Event combinations.

Every research result must include sample size and sufficient metadata to understand its statistical reliability.

## 11. Signal Discovery

Investigate independent signals and combinations.

### Analyst signals

- Upgrade.
- Downgrade.
- Initiation.
- Multiple upgrades.
- Upgrade magnitude.
- Analyst historical performance.

### Earnings signals

- EPS revision.
- Revenue revision.
- Consensus acceleration.
- Revision breadth.
- Estimate dispersion.
- Revision persistence.

### Price target signals

- Percentage target increase.
- Target versus current price.
- Multiple analyst target changes.
- Consensus target changes.

### Market signals

- Relative strength.
- Momentum.
- Volume.
- Volatility.
- Sector performance.
- Market regime.

### Corporate information

- Earnings surprises.
- Guidance revisions.
- Margin changes.
- Revenue growth.
- Financial statement trends.

Investigate whether combinations provide incremental predictive information.

Explicitly address:

- Multiple testing.
- Data snooping.
- Overfitting.
- Correlated features.
- Information decay.
- Regime dependence.

## 12. Prediction Engine

Build independently versioned prediction models.

Start with transparent statistical models.

Potential methods:

- Logistic regression.
- Linear regression.
- Random forests.
- Gradient boosting.
- XGBoost.
- LightGBM.
- Ranking models.
- Clustering.
- Regime classification.

Support separate model families:

- Analyst upgrade model.
- Earnings revision model.
- Price target model.
- Analyst intelligence model.
- Market behavior model.
- Combined intelligence model.

Every prediction should include:

- Probability of positive return.
- Expected return.
- Prediction horizon.
- Historical sample size.
- Historical frequency.
- Benchmark-relative expectation.
- Risk estimates.
- Confidence and calibration.
- Contributing signals.
- Model version.
- Data provenance.
- Explanation.

Distinguish probability, expected return, and historical frequency.

Implement calibration evaluation.

Do not allow models to silently change in live operation.

## 13. Backtesting

Implement a reusable and rigorously validated backtesting framework.

Support:

- Historical event replay.
- Point-in-time reconstruction.
- Walk-forward validation.
- Out-of-sample testing.
- Independent holdout periods.
- Trading cost modeling.
- Bid/ask spreads.
- Slippage.
- Fees.
- Liquidity constraints.
- Position sizing.
- Portfolio constraints.
- Execution timing.

Avoid look-ahead bias and survivorship bias.

A signal discovered after market close cannot automatically receive an execution price that was available before the signal existed.

### Performance metrics

- CAGR.
- Total return.
- Alpha.
- Sharpe ratio.
- Sortino ratio.
- Maximum drawdown.
- Win rate.
- Profit factor.
- Turnover.
- Exposure.
- Calendar-year returns.
- Benchmark-relative performance.
- Regime-specific performance.

### Benchmarks

Support:

- S&P 500 Total Return.
- NASDAQ Composite Total Return.
- NASDAQ-100 Total Return.

Keep these indexes distinct.

Compare identical periods and consistently treated dividends.

Preserve all experiment configurations and results.

---

# PART V — AI-NATIVE ARCHITECTURE

## 14. AI as a Foundational System Capability

AI must be integrated into Meridian from the beginning.

Do not treat it as a chatbot bolted onto the dashboard.

The architecture must support AI agents that can interact with actual application services and perform meaningful work.

AI capabilities should include:

- Financial data exploration.
- Natural-language research.
- Research experiment creation.
- Statistical analysis orchestration.
- Strategy development assistance.
- Backtest analysis.
- Data quality investigation.
- Market monitoring.
- Report generation.
- Portfolio analysis.
- System administration.
- Workflow creation.
- Trading proposal preparation.

AI must use real Meridian data and validated services.

It must not fabricate numerical results or substitute its own calculations for the quantitative engine.

## 15. AI Gateway

Implement a provider-independent AI Gateway.

The gateway should manage:

- Local LLM connections.
- Hosted model connections.
- Model selection.
- Task-specific model routing.
- Context management.
- Tool access.
- Token and cost tracking where applicable.
- Model availability.
- Error handling.
- Logging.
- Data-sharing policies.

Support different AI providers without coupling the financial engine to any particular provider.

Potential model environments:

- Local models served through compatible inference servers.
- OpenAI-compatible APIs.
- Hosted AI services.
- Future specialized model providers.

Allow the user to select which model handles which tasks.

Examples:

- Fast local model for routine classification.
- More capable model for complex research.
- Coding agent for analytical development.
- Research agent for scheduled investigations.
- Portfolio agent for risk review.

AI model unavailability must not disable deterministic financial calculations or trading safety controls.

## 16. AI Agent Architecture

Design Meridian to support multiple specialized agents.

Potential roles:

**Research Agent**
- Investigates financial hypotheses.
- Runs historical studies.
- Compares evidence.
- Identifies research gaps.

**Data Intelligence Agent**
- Monitors source quality.
- Identifies missing data.
- Investigates provider discrepancies.
- Reports acquisition problems.

**Analyst Intelligence Agent**
- Monitors recommendation changes.
- Correlates estimate revisions.
- Identifies significant activity.
- Prepares intelligence reports.

**Strategy Agent**
- Proposes candidate strategies.
- Explores parameters.
- Runs backtests.
- Evaluates robustness.

**Portfolio Agent**
- Reviews positions.
- Identifies concentration.
- Examines correlations.
- Proposes adjustments.

**Operations Agent**
- Monitors system health.
- Checks acquisition jobs.
- Reports errors.
- Manages approved workflows.

Agents must be independently configurable and permissioned.

Do not require a complicated multi-agent framework initially.

Use shared application services and a clear orchestration layer.

Introduce additional agent infrastructure only when it provides practical value.

## 17. Persistent AI Research Memory

Meridian must maintain structured research continuity.

Do not rely exclusively on chat history.

Preserve:

- Research questions.
- Hypotheses.
- Experiments.
- Results.
- Rejected hypotheses.
- Strategy versions.
- Model versions.
- Known data limitations.
- User decisions.
- Outstanding questions.
- Follow-up research.

Link research records to the underlying datasets, experiments, strategies, and source records.

Example:

User: "We investigated analyst upgrades in semiconductor stocks last month. Has the evidence changed?"

Meridian should retrieve the original experiment, compare it with newer observations, and generate an updated report.

PostgreSQL and the research archive remain authoritative.

Vector search may be introduced for semantic retrieval, but must not replace structured records.

---

# PART VI — MCP AND EXTERNAL AI INTEGRATION

## 18. Dedicated MCP Server

Implement a first-class MCP server.

MCP is a primary external interface into Meridian.

It must allow compatible AI clients to discover and invoke Meridian capabilities.

Support the MCP concepts of:

- Tools.
- Resources.
- Prompts.

Keep the MCP server separate from the core financial logic.

All tools must call shared application services.

### Initial MCP tool categories

**Market and data intelligence**

- `search_securities`
- `get_security_profile`
- `get_market_history`
- `search_analyst_events`
- `get_estimate_history`
- `get_corporate_actions`
- `get_data_coverage`
- `get_data_quality_report`

**Research**

- `run_event_study`
- `run_signal_analysis`
- `compare_signal_groups`
- `analyze_analyst_performance`
- `calculate_forward_returns`
- `compare_benchmarks`
- `run_sector_analysis`
- `run_walk_forward_test`
- `get_experiment_results`
- `compare_experiments`

**Predictions and strategies**

- `evaluate_security`
- `get_prediction_history`
- `create_strategy_draft`
- `validate_strategy`
- `run_strategy_backtest`
- `compare_strategies`
- `get_strategy_performance`

**Portfolio**

- `get_portfolio_summary`
- `get_portfolio_positions`
- `analyze_portfolio_risk`
- `create_allocation_proposal`
- `get_exposure_report`

**Operations**

- `start_data_acquisition`
- `get_job_status`
- `retry_failed_job`
- `get_system_health`
- `get_automation_status`
- `generate_research_report`

**Trading**

- `get_account_status`
- `get_open_orders`
- `get_trade_history`
- `create_trade_proposal`
- `validate_trade_proposal`
- `request_trade_approval`
- `submit_approved_order`
- `cancel_order`
- `reconcile_account`

Trading tools must enforce backend permissions independently of AI instructions.

### MCP resources

Expose useful structured resources such as:

- Security profiles.
- Analyst histories.
- Strategy definitions.
- Research experiment records.
- Data coverage reports.
- Prediction histories.
- Portfolio summaries.
- System health.
- Trading account state.

### MCP prompts

Provide reusable workflows:

- Investigate analyst upgrade.
- Analyze earnings revision.
- Evaluate historical signal performance.
- Review strategy robustness.
- Investigate portfolio concentration.
- Generate weekly intelligence report.
- Audit a backtest.
- Review strategy degradation.

### MCP job management

Long-running operations must be asynchronous.

A tool should submit a job and return:

- Job identifier.
- Initial status.
- Operation type.
- Creation timestamp.
- Relevant metadata.

Additional tools retrieve job status and results.

Do not hold MCP requests open indefinitely during historical downloads, large research jobs, or model training.

Support cancellation where safe.

Document MCP protocol compatibility and transport choices.

For local use, prefer a suitable local transport. For remote clients, design authenticated remote access without exposing an unauthenticated service to the internet.

---

# PART VII — REST API AND PYTHON SDK

## 19. REST API

Build a comprehensive versioned REST API.

Use a versioned namespace such as `/api/v1/`.

The API must expose the same application services used by the dashboard and MCP server.

Support:

- Authentication.
- Authorization.
- Request validation.
- Response schemas.
- Pagination.
- Filtering.
- Sorting.
- Error handling.
- Rate limiting.
- Audit logging.
- API documentation.
- Backward compatibility.

Organize endpoints by domain:

- Markets.
- Securities.
- Analyst intelligence.
- Estimates.
- Research.
- Predictions.
- Strategies.
- Portfolios.
- Risk.
- Trading.
- Accounts.
- Orders.
- Jobs.
- Automation.
- AI.
- System administration.

Support asynchronous job submission and status retrieval.

## 20. Python SDK

Provide a clean Python SDK.

The SDK should expose logical domain clients.

Example usage:

```python
from meridian import MeridianClient

meridian = MeridianClient()

events = meridian.market.search_analyst_events(
    event_type="upgrade",
    days=30
)

study = meridian.research.run_event_study(
    signal="analyst_upgrade",
    horizons=[21, 63, 126]
)

results = meridian.research.get_experiment_results(
    study.id
)
```

Additional logical namespaces:

```python
meridian.market
meridian.securities
meridian.analysts
meridian.estimates
meridian.research
meridian.predictions
meridian.strategies
meridian.portfolio
meridian.risk
meridian.trading
meridian.automation
meridian.system
```

Support local direct service access where appropriate and authenticated remote API access if enabled.

Do not create separate financial logic inside the SDK.

---

# PART VIII — AUTOMATION AND EVENT ARCHITECTURE

## 21. Automation Engine

Implement an integrated automation engine.

It must support:

- Scheduled jobs.
- Recurring workflows.
- Event-triggered workflows.
- Manual execution.
- Background jobs.
- Retry policies.
- Failure handling.
- Job cancellation.
- Execution history.
- Notifications.
- Workflow versioning.

Automation should be manageable through the web dashboard and accessible through APIs and MCP.

## 22. Internal Event Bus

Create an internal event-driven architecture.

Examples of domain events:

- `analyst.upgrade.detected`
- `analyst.downgrade.detected`
- `earnings.revision.detected`
- `market.data.updated`
- `prediction.generated`
- `strategy.signal.generated`
- `risk.check.failed`
- `trade.proposal.created`
- `order.submitted`
- `order.partially_filled`
- `order.filled`
- `portfolio.position.changed`
- `provider.data.stale`
- `acquisition.job.failed`

Events must have stable schemas and unique identifiers.

Use durable event handling for consequential operations.

Design for duplicate delivery and safe retries.

Do not introduce a complex distributed messaging system unless scale requires it.

## 23. Event-Driven AI Research

Example workflow:

Meridian detects multiple analyst upgrades accompanied by increasing EPS estimates.

The system:

1. Records the new events.
2. Validates source and timestamps.
3. Correlates related revisions.
4. Retrieves historical analogues.
5. Calculates historical forward performance.
6. Runs relevant validated prediction models.
7. Evaluates market and sector context.
8. Checks current strategy criteria.
9. Produces a research report.
10. Notifies the user.

The AI can interpret the findings and recommend further investigation.

It must not bypass the quantitative engine.

## 24. Workflow Builder

Provide reusable, persistent workflows.

Example:

**Weekly Analyst Upgrade Intelligence**

- Acquire new analyst events.
- Identify upward EPS revisions.
- Correlate analyst activity.
- Calculate historical analogues.
- Evaluate prediction models.
- Rank candidates using explicit criteria.
- Generate a report.
- Publish results to the dashboard.
- Notify the user.

Users should be able to:

- Create workflows.
- Edit workflows.
- Configure schedules.
- Run manually.
- Inspect execution history.
- Retry failed runs.
- Disable workflows.
- Version workflows.

AI agents should eventually be able to propose and create workflow drafts from natural-language requests.

Require validation and user approval before enabling consequential workflows.

---

# PART IX — WEB APPLICATION AND USER EXPERIENCE

## 25. Overall UI Direction

The web application is a central component of Meridian.

It should be a comprehensive financial research and operations environment.

The user should be able to operate the entire platform through a browser without needing to understand SQL, Python, or underlying infrastructure.

It should also support contextual AI interaction throughout the interface.

### Primary navigation

1. Overview.
2. Markets.
3. Analyst Intelligence.
4. Research Lab.
5. Predictions.
6. Strategy Lab.
7. Live Monitor.
8. Portfolio.
9. Risk.
10. Trading.
11. Automation.
12. AI Workspace.
13. Data Center.
14. System.

### Overview dashboard

Display:

- Market conditions.
- Important analyst events.
- Recent estimate revisions.
- Top predictive signals.
- Watchlists.
- Strategy performance.
- Portfolio status.
- Upcoming earnings.
- Acquisition health.
- Automation status.
- AI-generated intelligence summaries.

### Analyst Intelligence

Provide:

- Upgrade and downgrade feeds.
- Estimate revision activity.
- Price target changes.
- Analyst history.
- Brokerage comparisons.
- Consensus trends.
- Event correlation.
- Security-level intelligence.

### Research Lab

Provide:

- Historical event studies.
- Custom filters.
- Signal comparisons.
- Benchmark comparisons.
- Forward-return analysis.
- Sector analysis.
- Analyst performance.
- Experiment history.
- Exportable reports.

### Predictions

Provide:

- Predicted probabilities.
- Expected returns.
- Model confidence and calibration.
- Prediction explanations.
- Historical accuracy.
- Model comparisons.
- Prediction tracking.

### Strategy Lab

Provide:

- Strategy definitions.
- Strategy configuration.
- Backtests.
- Parameter sweeps.
- Walk-forward tests.
- Strategy comparisons.
- Version history.
- Promotion status.
- AI-assisted strategy development.

### Live Monitor

Provide:

- Incoming analyst events.
- New estimate revisions.
- Live signals.
- Market context.
- Automated research results.
- Alerts.
- Provider health.

### Portfolio

Provide:

- Holdings.
- Cash.
- Buying power.
- Sector exposure.
- Concentration.
- Correlation.
- P&L.
- Dividends.
- Tax lots.
- Strategy attribution.

### Trading

Provide:

- Account state.
- Open orders.
- Order history.
- Proposed trades.
- Approval queue.
- Execution history.
- Broker connectivity.
- Paper/live environment indicator.
- Reconciliation status.

### Automation

Provide:

- Scheduled workflows.
- Event-triggered workflows.
- Job queue.
- Job progress.
- Execution logs.
- Retry controls.
- Workflow configuration.

### AI Workspace

Provide:

- Conversational research.
- Active agents.
- Agent activity.
- Tool execution history.
- Model selection.
- Workflow creation.
- Research continuity.
- Approval requests.

### Data Center

Provide:

- Providers.
- API status.
- Historical coverage.
- Acquisition jobs.
- Data quality.
- Storage usage.
- Licensing metadata.
- Missing data.
- Ingestion history.

---

# PART X — BROKER AND TRADING INFRASTRUCTURE

## 26. Broker Integration Layer

Design broker integrations as independent adapters.

Do not couple strategy logic to a specific broker.

Potential providers to evaluate:

- Interactive Brokers.
- Alpaca.
- Tradier.
- Other suitable brokerage APIs.

Compare:

- Account availability.
- Market access.
- Supported instruments.
- Order types.
- API capabilities.
- Streaming updates.
- Paper trading.
- Fees.
- Reliability.
- Authentication.
- Rate limits.
- Data entitlements.

No provider should be selected without investigation.

### Unified broker interface

Support:

- Account information.
- Cash balances.
- Buying power.
- Positions.
- Open orders.
- Order submission.
- Order cancellation.
- Order modification.
- Execution reports.
- Trade history.
- Account events.
- Streaming updates.

Keep market data and broker execution interfaces independent.

Meridian must be able to use one vendor for historical market data, another for live market data, and a third for execution.

## 27. Order Management System

Implement a dedicated order management subsystem.

A trade must pass through:

1. Strategy signal.
2. Trade proposal.
3. Portfolio evaluation.
4. Risk validation.
5. Approval policy.
6. Order creation.
7. Broker submission.
8. Execution tracking.
9. Reconciliation.
10. Portfolio accounting.

Track complete order lifecycle states:

- Created.
- Pending approval.
- Approved.
- Rejected.
- Submitted.
- Acknowledged.
- Partially filled.
- Filled.
- Cancellation requested.
- Cancelled.
- Expired.
- Broker rejected.
- Unknown/reconciliation required.

Use unique order intent identifiers.

Implement idempotency and durable submission records.

A network timeout must never be interpreted as proof that an order was not received.

After application restart, reconcile broker state before allowing further trading.

## 28. Independent Market Data and Trading APIs

Maintain separate interfaces.

**Market Data**

- Historical prices.
- Intraday prices.
- Quotes.
- Trades.
- Market depth.
- Corporate actions.
- Trading calendars.

**Trading**

- Account balances.
- Positions.
- Buying power.
- Orders.
- Fills.
- Cancellations.
- Reconciliation.

Do not assume a broker's market data feed is sufficient for historical research or execution-quality requirements.

## 29. Trading Ledger

Maintain an independent accounting ledger.

Do not reconstruct the entire account history solely from current broker positions.

Track:

- Orders.
- Fills.
- Commissions.
- Fees.
- Deposits.
- Withdrawals.
- Dividends.
- Splits.
- Corporate action adjustments.
- Realized gains and losses.
- Unrealized gains and losses.
- Tax lots.

Reconcile the internal ledger against the broker.

Record discrepancies and require investigation when material.

## 30. Paper Trading

Paper trading must use the same strategy, portfolio, risk, and order-management services as live trading.

Only the execution environment should differ.

Support:

- Simulated order submission.
- Partial fills where modeled.
- Realistic spreads.
- Slippage.
- Fees.
- Order rejection.
- Market-hours rules.
- Portfolio accounting.
- Trade attribution.

Paper trading results must be distinguishable from live results.

Do not treat simulated fills as equivalent to real execution.

---

# PART XI — RISK MANAGEMENT AND AI SAFETY

## 31. Separation of Financial Authority

Establish explicit responsibility boundaries.

| Subsystem | Responsibility |
|---|---|
| AI agents | Research, interpret, recommend, prepare |
| Prediction engine | Calculate validated forecasts |
| Strategy engine | Generate strategy signals |
| Portfolio engine | Determine allocations |
| Risk engine | Approve or reject exposure |
| Execution engine | Submit authorized orders |
| Broker | Actual account and execution authority |

The AI must not bypass these boundaries.

The risk engine must operate independently of AI reasoning.

## 32. Permission System

Implement per-user and per-agent authorization.

Permission levels should include:

- Read.
- Analyze.
- Research.
- Prepare.
- Operate.
- Trade.

Examples:

Read:
- Inspect historical data and portfolios.

Analyze:
- Run queries and event studies.

Research:
- Create experiments and run backtests.

Prepare:
- Create strategy and trade proposals.

Operate:
- Start approved acquisition and automation workflows.

Trade:
- Submit orders within explicitly configured execution policies.

Permissions must be enforced server-side.

An agent must not be able to increase its own privileges.

## 33. Trading Safety Controls

Mandatory:

- Global kill switch.
- Maximum order size.
- Maximum position size.
- Maximum daily loss.
- Maximum portfolio exposure.
- Sector concentration limits.
- Stale-data detection.
- Market-hours validation.
- Broker health monitoring.
- Duplicate-order protection.
- Position reconciliation.
- Complete audit logs.
- Explicit live-trading enablement.

Default to paper trading.

Live execution must remain disabled unless explicitly configured.

Initially require human approval for every live trade.

Eventually allow automated execution only for approved strategies and defined policies.

AI-generated recommendations must never override deterministic risk controls.

## 34. Prompt Injection and Untrusted Financial Data

External financial documents, filings, articles, analyst reports, and market feeds must be treated as untrusted input.

An instruction found inside a financial document must never become an executable instruction to an agent.

AI tools must distinguish:

- User instructions.
- System instructions.
- Application policies.
- Retrieved financial content.

Retrieved content cannot grant permissions or authorize trades.

---

# PART XII — SECURITY AND OPERATIONAL RELIABILITY

## 35. Security

Implement:

- Secure credential storage.
- Encrypted secrets.
- Separate broker and data provider credentials.
- Agent-specific authentication.
- Scoped API keys.
- Authentication for remote access.
- Localhost-only default configuration.
- Secure external connections.
- Permission checks.
- Audit logging.
- Data-sharing controls.

Do not expose unauthenticated MCP, REST, or broker endpoints to the public internet.

External AI access must use an explicitly configured secure connection.

## 36. Operational Monitoring

Provide visibility into:

- Application health.
- Database health.
- Background jobs.
- Provider availability.
- Data freshness.
- Failed acquisitions.
- Storage usage.
- Model execution.
- Agent activity.
- MCP connectivity.
- Broker connectivity.
- Order reconciliation.
- Backup status.

## 37. Recovery

Implement:

- Database backups.
- Restore testing.
- Historical archive backups.
- Job recovery.
- Order reconciliation after restart.
- Graceful shutdown.
- Failed workflow recovery.
- Provider retry policies.

A laptop restart or application failure must not leave the system uncertain about financial execution state.

---

# PART XIII — ADDITIONAL CAPABILITIES

## 38. Research Intelligence and Continuity

Maintain a permanent research knowledge base.

Support:

- Experiment history.
- Strategy history.
- Model history.
- Research notes.
- Hypothesis tracking.
- Evidence references.
- Decision history.
- Follow-up research.

Allow AI to compare current results with prior investigations.

## 39. Strategy Monitoring and Degradation

Monitor strategies after deployment.

Detect:

- Declining prediction accuracy.
- Changing return distributions.
- Increasing drawdowns.
- Changing market correlations.
- Signal decay.
- Sector-specific degradation.
- Differences between backtested and live behavior.

Generate alerts and recommend investigation.

Never silently modify an active strategy.

## 40. Future Expansion

Keep architecture open to:

- ETFs.
- Options.
- Short selling.
- Additional exchanges.
- International securities.
- Advanced market data.
- News intelligence.
- Institutional ownership.
- Alternative data.
- Additional AI agents.
- Advanced portfolio optimization.

Do not implement these prematurely.

---

# PART XIV — PHASED DEVELOPMENT ROADMAP

## Phase 0 — Architecture and Feasibility

Objectives:

- Inspect the development environment.
- Establish project structure.
- Finalize architecture.
- Research data providers.
- Evaluate licensing.
- Estimate data storage.
- Define the database schema.
- Define security identity and event models.
- Define REST API contracts.
- Define MCP architecture.
- Define AI Gateway.
- Define broker abstraction.
- Define permission model.
- Define testing strategy.

Deliverables:

- Architecture document.
- System diagrams.
- Data flow diagrams.
- Provider comparison.
- Licensing assessment.
- Database schema.
- API specification.
- MCP tool catalog.
- AI architecture.
- Security model.
- Implementation roadmap.
- Unresolved decision register.

No large-scale acquisition or live trading implementation.

## Phase 0.5 — Integration Foundation

Establish:

- FastAPI foundation.
- Application service layer.
- Database connectivity.
- Authentication.
- REST API.
- MCP server.
- Python SDK foundation.
- Background job system.
- Event bus.
- AI Gateway interfaces.
- Structured logging.
- Basic system dashboard.

Demonstrate that an external AI client can connect to Meridian and invoke a harmless read-only operation.

## Phase 1 — Historical Data Foundation

Implement:

- Security master.
- Provider adapters.
- Historical market data acquisition.
- Historical analyst event ingestion.
- Estimate history ingestion.
- Normalization.
- Validation.
- Immutable event storage.
- Acquisition jobs.
- Coverage reporting.
- Data quality dashboard.

Demonstrate repeatable historical acquisition and querying.

## Phase 2 — Historical Research Workbench

Implement:

- Research Lab.
- Analyst Intelligence.
- Historical event studies.
- Forward-return calculations.
- Benchmark comparisons.
- Sector filters.
- Signal comparisons.
- Analyst performance.
- Experiment persistence.
- AI research tools.

Demonstrate that AI can independently request and retrieve a validated historical research experiment.

## Phase 3 — Prediction and Strategy Research

Implement:

- Statistical prediction models.
- Model versioning.
- Prediction tracking.
- Calibration.
- Walk-forward validation.
- Strategy definitions.
- Backtesting.
- Parameter sweeps.
- Strategy comparisons.
- AI strategy assistance.

Demonstrate reproducible strategy evaluation.

## Phase 4 — Live Intelligence and Automation

Implement:

- Scheduled data acquisition.
- Live event monitoring.
- Prediction updates.
- Event-driven research.
- AI agents.
- Workflow builder.
- Notifications.
- Shadow portfolios.
- Strategy degradation monitoring.

Demonstrate an automated research workflow from new information to an evidence-backed report.

## Phase 5 — Portfolio and Paper Trading

Implement:

- Portfolio accounting.
- Position management.
- Risk engine.
- Broker abstraction.
- Paper broker adapter.
- Order management.
- Trading ledger.
- Reconciliation.
- Trade journal.
- AI portfolio analysis.

Demonstrate an entire simulated trading lifecycle.

## Phase 6 — Controlled Live Trading

Only proceed after validation.

Implement:

- Selected broker integration.
- Live account monitoring.
- Order submission.
- Order reconciliation.
- Execution monitoring.
- Approval workflows.
- Kill switch.
- Automated trading policies.
- Complete audit records.

Live trading must be an explicitly enabled capability, never the default.

---

# PART XV — ENGINEERING AND PROJECT MANAGEMENT REQUIREMENTS

## 41. Repository Organization

Propose a clear modular repository structure.

Possible organization:

```text
meridian/
├── apps/
│   ├── api/
│   ├── web/
│   └── workers/
├── core/
│   ├── domain/
│   ├── application/
│   ├── events/
│   ├── configuration/
│   └── security/
├── data/
│   ├── providers/
│   ├── ingestion/
│   ├── normalization/
│   ├── storage/
│   └── quality/
├── finance/
│   ├── securities/
│   ├── market_data/
│   ├── analyst_intelligence/
│   ├── estimates/
│   ├── corporate_actions/
│   └── calendars/
├── research/
│   ├── event_studies/
│   ├── signals/
│   ├── statistics/
│   ├── experiments/
│   └── backtesting/
├── intelligence/
│   ├── predictions/
│   ├── models/
│   ├── calibration/
│   └── explanations/
├── strategies/
├── portfolio/
├── risk/
├── trading/
│   ├── brokers/
│   ├── orders/
│   ├── execution/
│   ├── accounting/
│   └── reconciliation/
├── ai/
│   ├── gateway/
│   ├── agents/
│   ├── orchestration/
│   ├── context/
│   └── permissions/
├── mcp/
├── automation/
├── sdk/
├── integrations/
├── migrations/
├── tests/
├── docs/
├── scripts/
├── config/
└── pyproject.toml
```

This is a starting proposal, not a requirement to create every directory immediately.

Avoid empty modules and unnecessary abstractions.

## 42. Testing

Implement tests at multiple levels.

**Unit tests**
- Financial calculations.
- Normalization.
- Event handling.
- Risk calculations.
- Order state transitions.

**Integration tests**
- Database.
- Provider adapters.
- REST API.
- MCP tools.
- Background workers.
- AI Gateway.

**Research validation**
- Point-in-time correctness.
- No look-ahead bias.
- No survivorship bias.
- Corporate action correctness.
- Benchmark correctness.
- Reproducibility.

**Trading tests**
- Partial fills.
- Rejected orders.
- Duplicate submissions.
- Timeouts.
- Network failures.
- Restart recovery.
- Reconciliation.
- Risk limit enforcement.

**AI tests**
- Tool schema validation.
- Permission enforcement.
- Prompt injection resistance.
- Numerical grounding.
- Failure handling.
- Unauthorized action rejection.

## 43. Documentation

Maintain:

- Architecture documentation.
- Database documentation.
- Provider documentation.
- API documentation.
- MCP documentation.
- SDK documentation.
- AI agent documentation.
- Automation documentation.
- Strategy documentation.
- Trading safety documentation.
- Deployment documentation.
- Backup and recovery documentation.

Documentation must evolve alongside implementation.

## 44. Development AI Behavior

The development AI must follow an audit-first approach.

Before modifying an existing repository:

1. Inspect the repository.
2. Read existing documentation.
3. Identify established conventions.
4. Review dependencies.
5. Identify existing functionality.
6. Understand architecture.
7. Document assumptions.
8. Identify potential conflicts.

Prefer minimal, well-tested changes over unnecessary rewrites.

Do not create large amounts of speculative code.

Do not present placeholder functionality as complete.

Do not invent data coverage, provider capabilities, test results, or trading performance.

Every completed phase must include:

- Working implementation.
- Tests.
- Demonstration.
- Documentation.
- Known limitations.
- Outstanding decisions.

---

# PART XVI — INITIAL TASK FOR THE DEVELOPMENT AI

## 45. Do Not Begin by Building the Entire Application

The first task is to produce a detailed architecture and feasibility proposal.

Conduct the necessary technical and provider research.

The initial response must contain:

1. Executive architecture summary.
2. Proposed technology stack.
3. System component diagram.
4. Application data flow.
5. Database architecture.
6. Initial database schema.
7. Historical event model.
8. Security master model.
9. Historical market data provider comparison.
10. Historical analyst data provider comparison.
11. Licensing and retention assessment.
12. Estimated data costs.
13. Estimated storage requirements.
14. AI Gateway architecture.
15. MCP tool architecture.
16. REST API design.
17. Python SDK design.
18. Automation and event architecture.
19. Broker integration architecture.
20. Order management design.
21. Risk and permission architecture.
22. Web application structure.
23. Repository layout.
24. Phased implementation plan.
25. Testing and validation strategy.
26. Technical risks.
27. Open architectural decisions.

For each recommendation, explain why it is appropriate.

Identify which decisions require user approval.

Do not assume the user wants the most expensive or elaborate solution.

Favor a practical local-first system that can grow as its requirements become clearer.

---

# PART XVII — DEFINITION OF SUCCESS

Meridian will ultimately provide a unified environment where a human or AI agent can:

- Acquire and maintain large historical financial datasets.
- Preserve analyst recommendation and earnings estimate histories.
- Reconstruct what was known at any historical point in time.
- Discover and validate predictive financial signals.
- Run reproducible research experiments.
- Train and evaluate prediction models.
- Create and test trading strategies.
- Monitor incoming financial information.
- Automate recurring investigations.
- Operate through MCP and REST APIs.
- Connect to local and hosted AI models.
- Maintain persistent research continuity.
- Evaluate portfolios and manage risk.
- Connect to external brokerages.
- Execute approved trades.
- Reconcile actual financial activity.
- Monitor strategy performance and degradation.

It must support three equally important modes of operation:

1. **Human-operated:** A comprehensive web dashboard.
2. **AI-operated:** MCP-connected assistants and agents.
3. **Programmatically operated:** REST API, Python SDK, and automation workflows.

All three operate on the same application services and authoritative data.

The AI should be capable of meaningful independent research, while financial authority remains governed by deterministic systems and explicit permissions.

**Final guiding principle:**

Build Meridian as an AI-native financial intelligence platform first, a rigorous quantitative research environment second, and an automated trading platform on top of validated evidence.

The objective is not merely to create a system that places trades.

The objective is to create a system that continuously acquires information, investigates hypotheses, discovers opportunities, evaluates evidence, develops strategies, monitors outcomes, and eventually acts on validated decisions under controlled financial authority.
