# Meridian Platform Requirements

**Source:** [project-specification.md](project-specification.md) (master specification, 2026-12-08, REQ-CHAT-20261208-001)
**Status:** baseline derived from the specification; no requirement here is an agent design choice

This document turns the specification's binding statements — its "must", "never" and "do not"
rules — into stable, citable requirement IDs. It is not a feature catalogue: the capability lists
of the specification (data categories, signals, screens, tools) stay in the specification and
become requirements in the phase that implements them, each added here or in a domain document
under this directory.

* The **Spec** column gives the section of the master specification. `draft` marks a statement
  made only in the first, shorter draft of the specification pasted on the same day; the master
  specification does not contradict it, so it is kept until the user says otherwise.
* Where this document and the specification differ, the difference is a conflict to resolve
  explicitly (`AGENTS.md`, "If requirements, architecture, tests, or code conflict").
* **Verification** of each requirement is defined by the phase that implements it; the planned
  test families are in
  [docs/architecture/10-roadmap-and-testing.md](../architecture/10-roadmap-and-testing.md).

## Governance and phasing (MER-GOV)

| ID | Requirement | Spec |
|---|---|---|
| MER-GOV-001 | Before substantial application code is written, an architecture and feasibility proposal containing the 27 items of section 45 exists and has been reviewed by the user. It explains each recommendation and identifies the decisions that need user approval. | §45, Phase 0 |
| MER-GOV-002 | Phases are implemented in order. A phase is complete only with a working implementation, tests, a demonstration, documentation, known limitations and outstanding decisions. Placeholder functionality is never presented as complete. | §44, Part XIV |
| MER-GOV-003 | No large-scale data acquisition starts before the user has reviewed the provider strategy: sources, licensing, expected coverage, cost and storage. | §6, Phase 0 |
| MER-GOV-004 | Data coverage, provider capabilities, test results and trading performance are never invented. A statement that was not verified is marked as unverified. | §44 |
| MER-GOV-005 | Development is incremental: no speculative infrastructure, no empty modules, a modular monolith before any microservice, no distributed messaging system unless scale requires it. | §2, §3, §22, §41 |
| MER-GOV-006 | The platform is useful without live trading. Live trading is never a prerequisite for the research platform. | §2 |

## Architecture (MER-ARCH)

| ID | Requirement | Spec |
|---|---|---|
| MER-ARCH-001 | The web application, REST API, MCP server, Python SDK, automation engine and AI agents all invoke the same application services. No interface implements a financial calculation of its own. | §3, §18, §19, §20 |
| MER-ARCH-002 | Core capabilities run on the user's own machine. No cloud-hosted backend is required. | §4 |
| MER-ARCH-003 | Data vendors, AI model providers and brokers are reached through interchangeable adapters. No application logic is hard-coded to one vendor. | §5, §15, §26 |
| MER-ARCH-004 | Historical market data, live market data and trade execution are independent interfaces that different vendors may serve. A broker's data feed is not assumed sufficient for research. | §26, §28 |
| MER-ARCH-005 | The quantitative engine is the only source of numerical results. AI never substitutes its own calculation and never fabricates a number. The loss of every AI model disables no deterministic calculation and no trading safety control. | §1, §14, §15 |
| MER-ARCH-006 | Long-running operations are asynchronous jobs that return an identifier, initial status, operation type, creation time and metadata; status and results are retrieved separately; cancellation is supported where safe. No interface holds a request open for them. | §18, §19 |
| MER-ARCH-007 | Domain events have stable schemas and unique identifiers. Handling of consequential events is durable and safe under duplicate delivery and retry. | §22 |

## Data (MER-DATA)

| ID | Requirement | Spec |
|---|---|---|
| MER-DATA-001 | Every information event stores three separate timestamps: event time, publication time and observation time. | §7 |
| MER-DATA-002 | Every observable change of financial information is preserved as a historical event; the system never stores only the latest value. Original source records are retained beside normalized records. | §7 |
| MER-DATA-003 | A correction or provider revision is recorded as a new record linked to what it corrects. It never silently overwrites or erases the earlier record. | §7 |
| MER-DATA-004 | Every record keeps its provenance: provider, provider identifier or source reference, ingestion run, normalization version and validation status. | §7 |
| MER-DATA-005 | The system can reconstruct what was known at any historical moment. No research or backtest query returns information that became available after its as-of time. | §7, §13 |
| MER-DATA-006 | A security has a permanent identity independent of its ticker, with the history of its tickers, names, share classes and listings. Delisted, merged and bankrupt securities remain in the security master. | §8 |
| MER-DATA-007 | The eligible investment universe can be reconstructed as of any historical date, including securities that no longer exist. | §8, §13 |
| MER-DATA-008 | Raw prices, adjusted prices and total returns are distinguishable. Dividend reinvestment and cash-dividend treatment are explicit. Delisting returns are accounted for. | §9 |
| MER-DATA-009 | Data is archived, used to train models, shared (including with a hosted AI service) or used for automated trading only as its provider's licence permits. Licence terms are recorded per provider and dataset and enforced by the system. | §6, §15, §25 |
| MER-DATA-010 | The system detects missing dates, duplicate events, invalid prices, inconsistent corporate actions, unexpected ticker changes, missing coverage, stale data and conflicting provider information. | draft §11, §36 |
| MER-DATA-011 | The initial universe is US-listed equities on NYSE, NASDAQ and NYSE American. The architecture stays open to ETFs, options and other instruments without implementing them prematurely. | §8, §40 |
| MER-DATA-012 | The system of record is one PostgreSQL database on the user's machine, reachable on the loopback address only. Its schema changes only through versioned migrations applied by an owner role. Meridian's services connect as an application role that cannot change the schema and cannot update, delete or truncate append-only records. Database passwords are generated, kept in the secret store and never sent to the server in clear. | D-01, ADR-000205 |

## Research, prediction and backtesting (MER-RES)

| ID | Requirement | Spec |
|---|---|---|
| MER-RES-001 | Every experiment is reproducible: its dataset version, code version, parameters, assumptions and results are stored. | §13, draft §4.8 |
| MER-RES-002 | Every research result includes its sample size and the metadata needed to judge its statistical reliability. | §10 |
| MER-RES-003 | A simulated trade never executes at a price that existed before its signal was available. A signal that becomes available after the close executes no earlier than the next available price. | §13 |
| MER-RES-004 | Signal discovery explicitly addresses multiple testing, data snooping, overfitting, correlated features, information decay and regime dependence. | §11 |
| MER-RES-005 | The benchmarks S&P 500 Total Return, NASDAQ Composite Total Return and NASDAQ-100 Total Return are kept distinct and compared over identical periods with consistently treated dividends. | §13 |
| MER-RES-006 | Strategy results are reported per calendar year against each benchmark, so that it can be determined whether a strategy outperformed in every individual year and not only on average. | §13, draft §4.8 |
| MER-RES-007 | A prediction carries: probability of positive return, expected return, horizon, historical sample size, historical frequency, benchmark-relative expectation, risk estimate, confidence and calibration, contributing signals, model version, data provenance and an explanation. Probability, expected return and historical frequency stay distinct, and calibration is evaluated. | §12 |
| MER-RES-008 | Models and strategies are versioned. An active model or strategy never changes silently: any change to model, parameters, data inputs or trading logic creates a new version that is evaluated independently. | §12, §39, draft §6 |
| MER-RES-009 | Forward horizons of 1, 5, 10, 21, 63, 126 and 252 trading days are supported, plus custom horizons. | §10 |
| MER-RES-010 | A strategy is promoted through explicit stages: research, backtested, out-of-sample validated, paper trading, approved for live trading. | draft §6, §25 |
| MER-RES-011 | Research questions, hypotheses (including rejected ones), experiments, results, decisions and known data limitations are persisted as structured records linked to their datasets and experiments. PostgreSQL and the research archive are authoritative; vector search may assist retrieval and never replaces structured records. | §17, §38 |

## AI integration (MER-AI)

| ID | Requirement | Spec |
|---|---|---|
| MER-AI-001 | AI models are reached through a provider-independent gateway that supports local and hosted models, user-selected routing of tasks to models, token and cost tracking, and data-sharing policies. | §15 |
| MER-AI-002 | The MCP server is a first-class interface that exposes tools, resources and prompts, and is separate from the financial logic. | §18 |
| MER-AI-003 | External financial content is untrusted input. An instruction found inside retrieved content is never executed, and retrieved content can neither grant a permission nor authorize a trade. User instructions, system instructions, application policies and retrieved content are kept distinguishable. | §34 |
| MER-AI-004 | Agents are independently configured and permissioned. No agent can raise its own privileges. | §16, §32 |
| MER-AI-005 | A consequential workflow drafted or proposed by AI is validated and approved by the user before it is enabled. | §24 |

## Security and operations (MER-SEC)

| ID | Requirement | Spec |
|---|---|---|
| MER-SEC-001 | Authorization uses the levels Read, Analyze, Research, Prepare, Operate and Trade, assigned per user and per agent and enforced on the server. | §32 |
| MER-SEC-002 | The default configuration listens on localhost only. No unauthenticated MCP, REST or broker endpoint is exposed to the internet; remote access is explicit, authenticated and encrypted. | §35 |
| MER-SEC-003 | Credentials are stored encrypted and apart from configuration. Broker and data-provider credentials are separate; API keys are scoped; each agent authenticates as itself. | §35 |
| MER-SEC-004 | Data acquisition, corrections, experiments, model training, strategy changes, portfolio decisions, orders, executions, API calls and AI tool calls leave an audit trail. | §19, §33, draft §11 |
| MER-SEC-005 | The database and the historical archive are backed up, restores are tested, shutdown is graceful, and interrupted jobs and workflows recover. | §37 |

## Trading (MER-TRADE)

| ID | Requirement | Spec |
|---|---|---|
| MER-TRADE-001 | Paper trading is the default. Live execution stays disabled until explicitly configured, and every live trade initially needs human approval. | §33 |
| MER-TRADE-002 | A trade passes, in order, through strategy signal, trade proposal, portfolio evaluation, risk validation, approval policy, order creation, broker submission, execution tracking, reconciliation and portfolio accounting. No step is skipped. | §27 |
| MER-TRADE-003 | Order submission is idempotent: each order has a unique intent identifier and a durable submission record. A timeout is never treated as proof that the broker did not receive the order, and an order is never blindly resubmitted. | §27 |
| MER-TRADE-004 | After a restart, broker state is reconciled before any further trading. An order in an unknown state requires reconciliation. | §27, §37 |
| MER-TRADE-005 | These controls are mandatory: global kill switch, maximum order size, maximum position size, maximum daily loss, maximum portfolio exposure, sector concentration limits, stale-data detection, market-hours validation, broker health monitoring, duplicate-order protection, position reconciliation and complete audit logs. | §33 |
| MER-TRADE-006 | The risk engine operates independently of AI reasoning. An AI recommendation never overrides a deterministic risk control, and AI does not bypass the authority boundaries of section 31. | §31, §33 |
| MER-TRADE-007 | An independent ledger records orders, fills, commissions, fees, deposits, withdrawals, dividends, splits, corporate-action adjustments, realized and unrealized gains and tax lots. It is reconciled against the broker, and discrepancies are recorded. | §29 |
| MER-TRADE-008 | Paper trading uses the same strategy, portfolio, risk and order-management services as live trading; only the execution environment differs. Paper results are distinguishable from live results. | §30 |
