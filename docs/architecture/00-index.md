# Meridian Architecture

**Status: PROPOSED — Phase 0 architecture and feasibility proposal, awaiting user review.**
Request REQ-CHAT-20261208-001, work record WORK-000001. Research date: 2026-12-08.

This index and the documents it lists are the "current system explanation" layer of the
authority chain in `AGENTS.md`. (`README.md` in this directory is the development-control
system's own template and is left unchanged, because the system copies it into new projects.)
At this stage it describes a system that is **designed, not built**: there is no application code
in the repository. Each document becomes a description of what exists as its phase is
implemented. The normative requirements are in
[../requirements/platform.md](../requirements/platform.md); the specification they were derived
from is kept verbatim in
[../requirements/project-specification.md](../requirements/project-specification.md).

## The proposal in one page

**What Meridian is.** A local-first platform that first answers, with evidence, whether analyst
upgrades, price-target changes and estimate revisions carry a measurable predictive advantage —
and only then builds prediction, automation and trading on what the evidence supports.

**How it is built.** One Python application over one PostgreSQL database. Every capability is a
single typed service operation; the web application, the REST API, the Python SDK and the AI tool
interface are thin surfaces over the same operations, with permission checks and audit in one
place. History is append-only and queried only "as of" a market time and a system time, so
look-ahead is a property the system prevents instead of one the researcher must remember. AI
agents are ordinary principals with explicit permissions; they prepare and explain, and never
compute a figure, approve a trade or change their own rights.

**What the research found.**

* Suitable **market data** is affordable: daily history from 1997 including delisted companies,
  with stable identifiers and deal terms, for about $500 per year — from the one vendor whose
  personal licence also permits keeping the data, training personal models and automated trading
  of one's own account.
* Suitable **analyst event data** is affordable but shallow: rating and price-target changes from
  about 2012, for about $1,200 per year, with open questions about timestamps and survivorship
  that a small paid pilot must settle.
* **Point-in-time consensus estimate history is not obtainable at low cost.** The institutional
  databases are closed to individuals. The practical answer is to start collecting daily
  snapshots now.
* **Licences are the binding constraint, not technology.** Most require deleting the data when
  the subscription ends; the analyst source, as written, prohibits training machine-learning
  models on a personal plan.
* A realistic data budget is about **$200 per month**.

**What is asked of the user.** To review the proposal and decide the items in the
[decision register](11-risks-and-decisions.md) — first of all the architecture (D-01), the
provider strategy with its paid pilot (D-03), and the use of hosted AI models (D-08). No money has
been spent, no account opened and no data acquired.

**Since the proposal (2026-12-08).** The user chose E*TRADE as the broker (D-07) and started the
data-acquisition workstream with it. The acquisition foundation and a read-only E*TRADE
integration exist; see [12. Data acquisition](12-data-acquisition.md). On 2026-12-09 the user
approved D-01: the PostgreSQL database runs with the initial schema, and Meridian's disk use is
held to a budget ([ADR-000205](../decisions/ADR-000205-postgresql-database-and-disk-budget.md),
[deploy/README.md](../../deploy/README.md)).

## Documents

| # | Document | Contents |
|---|---|---|
| 1 | [Architecture overview](01-architecture-overview.md) | Executive summary, technology stack with reasons, component and data-flow diagrams, processes, repository layout |
| 2 | [Data architecture](02-data-architecture.md) | Stores, the time model, immutability and corrections, event model, security master, corporate actions, storage estimates, protection |
| 3 | [Data providers, licensing and cost](03-data-providers.md) | Market and analyst data comparisons, licence assessment, recommended combination, costs, limits, pilot, unverified items |
| 4 | [Research, prediction and backtesting](04-research-engine.md) | Event studies, safeguards against false discovery, prediction engine, backtesting, strategy lifecycle |
| 5 | [AI architecture](05-ai-architecture.md) | Position of AI, the AI Gateway, local models, data-sharing policy, agents, prompt injection, grounding, research memory |
| 6 | [Interfaces](06-interfaces.md) | Operation and tool catalogue, the AI tool server, long-running operations, REST API, Python SDK |
| 7 | [Automation and events](07-automation-and-events.md) | Jobs, domain events and the outbox, workflows, scheduling |
| 8 | [Trading and risk](08-trading-and-risk.md) | Broker comparison and adapter contract, order management, approval, risk controls, permissions, secrets, ledger, paper trading |
| 9 | [Web application](09-web-application.md) | Shell, navigation areas, contextual navigation and AI |
| 10 | [Roadmap and testing](10-roadmap-and-testing.md) | Phases with entry conditions and exit demonstrations, testing strategy, engineering standards |
| 11 | [Risks and decisions](11-risks-and-decisions.md) | Technical risks, decision register, open questions |
| 12 | [Data acquisition](12-data-acquisition.md) | What is built (acquisition foundation, read-only E*TRADE, database and disk budget), its status, the stage plan and the decisions it needs (added 2026-12-08, after the proposal) |
| — | [Initial schema](schema/initial-schema.sql), [smoke test](schema/schema-smoke-test.sql) | Executable PostgreSQL DDL for Phases 0.5 to 2, and the checks that were run against it |

## The 27 items of the required initial response

Specification section 45 lists what the first response must contain.

| # | Item | Where |
|---|---|---|
| 1 | Executive architecture summary | [1.1](01-architecture-overview.md) |
| 2 | Proposed technology stack | [1.3–1.4](01-architecture-overview.md) |
| 3 | System component diagram | [1.5](01-architecture-overview.md) |
| 4 | Application data flow | [1.6](01-architecture-overview.md) |
| 5 | Database architecture | [2.1–2.2](02-data-architecture.md) |
| 6 | Initial database schema | [schema/initial-schema.sql](schema/initial-schema.sql), [2.11](02-data-architecture.md) |
| 7 | Historical event model | [2.3–2.5](02-data-architecture.md) |
| 8 | Security master model | [2.6](02-data-architecture.md) |
| 9 | Historical market data provider comparison | [3.2](03-data-providers.md) |
| 10 | Historical analyst data provider comparison | [3.3–3.4](03-data-providers.md) |
| 11 | Licensing and retention assessment | [3.5](03-data-providers.md) |
| 12 | Estimated data costs | [3.6](03-data-providers.md) |
| 13 | Estimated storage requirements | [2.9](02-data-architecture.md) |
| 14 | AI Gateway architecture | [5.2–5.5](05-ai-architecture.md) |
| 15 | MCP tool architecture | [6.2–6.4](06-interfaces.md) |
| 16 | REST API design | [6.5](06-interfaces.md) |
| 17 | Python SDK design | [6.6](06-interfaces.md) |
| 18 | Automation and event architecture | [7](07-automation-and-events.md) |
| 19 | Broker integration architecture | [8.2–8.3](08-trading-and-risk.md) |
| 20 | Order management design | [8.4–8.5](08-trading-and-risk.md) |
| 21 | Risk and permission architecture | [8.6–8.7](08-trading-and-risk.md) |
| 22 | Web application structure | [9](09-web-application.md) |
| 23 | Repository layout | [1.8](01-architecture-overview.md) |
| 24 | Phased implementation plan | [10.1–10.2](10-roadmap-and-testing.md) |
| 25 | Testing and validation strategy | [10.3](10-roadmap-and-testing.md) |
| 26 | Technical risks | [11.1](11-risks-and-decisions.md) |
| 27 | Open architectural decisions | [11.2–11.3](11-risks-and-decisions.md) |

## Phase 0 deliverables

| Deliverable (specification, Phase 0) | Where |
|---|---|
| Architecture document | This directory |
| System diagrams | [1.5](01-architecture-overview.md), [5.1](05-ai-architecture.md), [8.1](08-trading-and-risk.md) |
| Data flow diagrams | [1.6](01-architecture-overview.md), [4.2](04-research-engine.md), [6.4](06-interfaces.md) |
| Provider comparison | [3.2–3.4](03-data-providers.md), [8.2](08-trading-and-risk.md) |
| Licensing assessment | [3.5](03-data-providers.md) |
| Database schema | [schema/initial-schema.sql](schema/initial-schema.sql) |
| API specification | [6.2](06-interfaces.md), [6.5](06-interfaces.md) |
| MCP tool catalog | [6.2](06-interfaces.md) |
| AI architecture | [5](05-ai-architecture.md) |
| Security model | [8.7](08-trading-and-risk.md), [5.7](05-ai-architecture.md) |
| Implementation roadmap | [10.2](10-roadmap-and-testing.md) |
| Unresolved decision register | [11.2](11-risks-and-decisions.md) |

## What was verified, and what was not

| Claim | Basis |
|---|---|
| The initial schema is executable and its central rules hold | Applied to PostgreSQL 18.7 in a throwaway container; ten smoke checks passed ([2.11](02-data-architecture.md)) |
| Provider coverage, prices and licence terms | Read from vendor pages and published terms on the research date; not tested with real data. Items that could not be confirmed are listed in [3.9](03-data-providers.md) |
| Protocol, library and broker facts | Read from primary documentation on the research date |
| Storage and cost figures | Arithmetic on published counts and prices; to be replaced by measurements |
| Performance, data quality, research results | **Nothing is claimed.** No data was acquired and no analysis was run |

The research notes and the synthesized research report are stored with the evidence record of
WORK-000001 under `evidence/`.
