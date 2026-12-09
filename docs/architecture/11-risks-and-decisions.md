# 11. Technical Risks and Open Decisions

**Status:** PROPOSED — awaiting user review (REQ-CHAT-20261208-001, WORK-000001)
**Covers specification section 45 items:** 26 (technical risks), 27 (open architectural decisions); the Phase 0 deliverable "unresolved decision register"
**Requirements:** MER-GOV-001, MER-GOV-003, MER-GOV-004 ([platform.md](../requirements/platform.md))

## 11.1 Technical risks

Ordered by how much each could damage the project's purpose: reaching evidence-based conclusions
that are true.

### Risks to the validity of the research

| # | Risk | Why it matters | Mitigation | Early signal |
|---|---|---|---|---|
| R-01 | **The affordable analyst data is weaker than it appears**: survivorship in the event log, timestamps that are capture times of uncertain zone, a start date that may be a rolling window | Every Phase 2 conclusion rests on this one dataset | The paid pilot of [3.8](03-data-providers.md) measures each point before any backfill; caveats travel with every result | Share of delisted companies with events; outcome of the pre-2011 query |
| R-02 | **No point-in-time consensus history can be bought at low cost** | The specification's central combination — upgrades with estimate revisions — cannot be studied properly on history | Start snapshot collection early ([D-05](#112-decision-register)); pursue the one open inquiry (Zacks); state the limit on affected results | — |
| R-03 | **Look-ahead through a coding error** | Produces a convincing edge that does not exist | One access path for point-in-time data, enforced by an architecture rule; property tests; the look-ahead canary ([10.3](10-roadmap-and-testing.md)) | A result that survives no cost model or reverses under the stricter entry rule |
| R-04 | **False discovery from many trials** | A research workbench makes it effortless to test hundreds of variants | Trial registry, locked holdout, adjusted significance ([4.3](04-research-engine.md)) | Count of trials per family; number of holdout looks |
| R-05 | **Reconstructed values**: as-traded prices derived from a split-adjusted source; delisting returns from deal terms or an assumption; sector labels not point-in-time | Small systematic errors in returns, concentrated in exactly the names that matter for survivorship | Pilot check against independently known values; the assumption is a recorded parameter; sensitivity is reported | Disagreement between two sources on the same security |
| R-06 | **Provider history is rewritten silently** | Documented at the institutional level; plausible at retail vendors | Every download kept as a vintage; restatement detection; a second source as cross-check | Restatement rate per dataset |

### Risks from licences and vendors

| # | Risk | Why it matters | Mitigation |
|---|---|---|---|
| R-07 | **Most licences end the right to the data when the subscription ends** | The archive the specification calls permanent is, legally, mostly rented | The primary market source is the one licence with a retention right; licence records per dataset; a purge procedure; results kept separately from data |
| R-08 | **Model training on the analyst data is prohibited on the personal plan as written** | Blocks Phase 3 for the most valuable features | Written question to the vendor before Phase 3 ([D-04](#112-decision-register)); Phase 2 is unaffected |
| R-09 | **Terms and prices change often**: several agreements read were revised within five weeks of the research; one major vendor was renamed this year | An assessment made today can be wrong at purchase | Re-read before each purchase; store the dated terms with the licence record; a yearly licence review |
| R-10 | **Personal, non-professional status is a condition of every affordable plan** | Holding subscriptions through a company, or using the system for others, moves everything to business terms | Subscriptions in the user's own name; single-user by design ([D-17](#112-decision-register)) |
| R-11 | **Dependence on single vendors** for market data and for analyst events | A discontinued product ends acquisition | Adapters behind one interface; the raw archive; reference data cross-checked against public sources |

### Risks from the technology

| # | Risk | Why it matters | Mitigation |
|---|---|---|---|
| R-12 | **The AI tool protocol is changing fast**: a stateless redesign in mid-2026, several features deprecated, uneven client support | Clients may break or lag | Tools only; both protocol eras served; the protocol layer isolated behind the operation registry; explicit job tools instead of the optional task mechanism ([6.3](06-interfaces.md)) |
| R-13 | **Supply-chain compromise of a dependency**: a widely used model-gateway library was compromised twice in 2026 | The system will hold provider, model and eventually broker credentials | Few dependencies; lock file with hashes; no automatic upgrades; upgrades delayed until a release has aged; credentials encrypted and isolated by process ([8.7](08-trading-and-risk.md)) |
| R-14 | **Prompt injection through financial text** | An agent that reads filings and can act is the classic unsafe combination | Capability separation, server-side authority, out-of-band approval, no egress tools ([5.7](05-ai-architecture.md)) |
| R-15 | **Own job queue and event outbox** | Subtle concurrency errors lose or duplicate work | Small, standard patterns; crash and duplicate-delivery tests; a library fallback ([D-14](#112-decision-register)) |
| R-16 | **Unmeasured performance** at the estimated volumes | Event studies over millions of rows, daily consensus snapshots | Columnar snapshots for research; yearly partitions; measured in Phases 1 and 2 before the design hardens |
| R-17 | **Very new versions** near the stack: a database major release three weeks old and a vector-extension major release dated on the research day | Early defects | Use the previous stable database line until the new one has maintenance releases; adopt the extension only when needed; versions pinned |
| R-18 | **Broker APIs differ in safety-critical ways**: no duplicate rejection, lossy streams, sessions that expire on a schedule | Duplicate or unknown orders | The order model of [8.4](08-trading-and-risk.md); a simulated broker that misbehaves on purpose; reconciliation as a gate |

### Risks from the environment and the project itself

| # | Risk | Why it matters | Mitigation |
|---|---|---|---|
| R-19 | **Disk space**: 141 GB free on a drive that is 92 % full | Enough for daily data and backups for a while; not for intraday history; a full disk stops the database | Storage decision ([D-12](#112-decision-register)); a free-space alarm; snapshots are the first thing deleted |
| R-20 | **One machine, and it is a laptop** | Backups on the same disk do not survive it; scheduled jobs do not run while it sleeps | Backups on a second device; a missed-schedule policy; restore tests |
| R-21 | **Modest GPU memory** (8 GiB) | Local models are limited to the small class, or slow | Routing by task; hosted models optional and governed by policy ([D-08](#112-decision-register)) |
| R-22 | **Scope**: the specification describes a very large system | Building breadth before evidence would repeat the mistake it warns against | Phase gates with demonstrations; Phase 3 starts only if Phase 2 finds an effect worth modelling; no placeholders |
| R-23 | **Market structure is moving**: overnight trading sessions began on several exchanges in December 2026 and the trade date changed accordingly; day-trading margin rules are in transition until October 2027 | Session assignment of events and account rules may shift | Sessions come from a maintained calendar library, never hard-coded; availability rules are versioned; account restrictions are read from the broker |

## 11.2 Decision register

Each decision has a recommendation and its reason in the referenced section. **Approval** says
whether the user must decide (money, legal commitments, disclosure of data, risk appetite, or
anything hard to reverse) or whether it is a technical default that proceeds unless the user
objects. Accepted decisions are recorded as ADRs under `docs/decisions/` when implementation
begins.

### Decisions that need the user's approval

| ID | Decision | Recommendation | Needed before | Section |
|---|---|---|---|---|
| D-01 | Architecture shape and core stack | **Approved 2026-12-09 by the user** ("I aprrove A-1"); the database runs ([ADR-000205](../decisions/ADR-000205-postgresql-database-and-disk-budget.md)). One modular application in Python over a single PostgreSQL database, with Parquet for research snapshots; no time-series extension, no separate cache or message broker, no microservices | Phase 0.5 | [1.1–1.4](01-architecture-overview.md) |
| D-03 | Provider strategy and the paid pilot | Sharadar bought directly for market and reference data; Benzinga analyst ratings through Massive for events; a one-to-two-month pilot on monthly billing (about $168 per month) before any annual commitment or backfill | Phase 1 | [3.6](03-data-providers.md), [3.8](03-data-providers.md) |
| D-04 | Licence basis for training models on analyst data | Ask the vendor in writing; do not train on that data until answered; if refused, look for another source or licence | Phase 3 | [3.5](03-data-providers.md) |
| D-05 | Start collecting consensus snapshots now | Yes, from the start of Phase 1, at about $50 to $60 per month; the source chosen for the clearest storage terms | Phase 1 | [3.4](03-data-providers.md) |
| D-06 | Benchmarks | Total-return proxies computed from index-tracking funds, labelled as proxies; buy vendor index series only if a study needs them | Phase 2 | [3.2](03-data-providers.md) |
| D-07 | Broker | **Decided 2026-12-08 by the user: E*TRADE**, where the user already holds an account. Read-only now ([ADR-000204](../decisions/ADR-000204-etrade-read-only-integration-and-acquisition-foundation.md)); order entry waits for Phase 5 and MER-TRADE-001. Its daily sign-in rules out unattended trading | Decided | [8.2](08-trading-and-risk.md), [12](12-data-acquisition.md) |
| D-08 | Hosted AI models | Allowed for the user to enable per endpoint; licensed provider data denied to them by default; local model for routine tasks | Phase 0.5 | [5.4–5.5](05-ai-architecture.md) |
| D-10 | Network exposure | Loopback only; sign-in required even locally; remote access later through a private overlay, never an open port | Phase 0.5 | [8.7](08-trading-and-risk.md) |
| D-12 | Where backups and the raw archive live | A second physical storage device for backups; decide whether data moves there too. Until then the data stays on the workstation's disk under a 50 GiB budget and a 75 GiB free-space floor ([ADR-000205](../decisions/ADR-000205-postgresql-database-and-disk-budget.md)) | Phase 1 | [2.9–2.10](02-data-architecture.md) |
| D-16 | Data budget ceiling | About $200 per month in steady state, as itemized; the user sets the actual limit | Phase 1 | [3.6](03-data-providers.md) |
| D-17 | Subscriptions held personally | In the user's own name, as an individual; revisit every licence before involving a company or other people | Phase 1 | [3.5](03-data-providers.md) |
| D-18 | Initial universe and period | US common stocks listed on NYSE, NASDAQ and NYSE American, including delisted, with daily bars from 1998; analyst events from their first available date; funds only as benchmark proxies | Phase 1 | [2.6](02-data-architecture.md), [3.7](03-data-providers.md) |
| D-19 | Conservative timing defaults | Date-only events become usable at the next session's open; entry is the open after availability; both recorded per experiment and changeable per study | Phase 2 | [2.3](02-data-architecture.md), [4.2](04-research-engine.md) |
| D-20 | Delisting-return assumption | Reconstruct from deal terms where known; otherwise a stated conservative assumption, reported with the count of affected observations | Phase 2 | [2.7](02-data-architecture.md) |
| D-21 | Project settings of the development process | Fill the project-specific sections of `AGENTS.md` and `devsys.json` (build, test suites, architecture rules) through a process-change request when the first code lands | Phase 0.5 | [10.2](10-roadmap-and-testing.md) |
| D-22 | Trading approvals and limits | Every live order approved by the user; initial risk limits set by the user; automatic execution only later, per strategy, by explicit policy | Phase 6 | [8.5–8.6](08-trading-and-risk.md) |

### Technical defaults (proceed unless the user objects)

| ID | Decision | Default | Reversible | Section |
|---|---|---|---|---|
| D-02 | Repository layout | One package with domain sub-packages and enforced dependency rules; the SDK in the same distribution | Yes, early | [1.8](01-architecture-overview.md) |
| D-09 | Frontend libraries | React and TypeScript with the component, table, charting and docking libraries named in the overview | Per library | [1.3](01-architecture-overview.md) |
| D-11 | Credential storage | Encrypted in the database under a master key kept in a file outside the data directory and the backups. **Interim since 2026-12-08:** the desktop keyring, with environment variables as override, until the database exists ([ADR-000204](../decisions/ADR-000204-etrade-read-only-integration-and-acquisition-foundation.md)) | Yes | [8.7](08-trading-and-risk.md), [12](12-data-acquisition.md) |
| D-13 | AI tool protocol implementation | The official protocol SDK; both protocol eras; local HTTP plus a forwarding stdio bridge; explicit job tools | Yes: one adapter module | [6.3](06-interfaces.md) |
| D-14 | Job queue and event delivery | Own tables in PostgreSQL | Yes, before Phase 0.5 ends | [7.1](07-automation-and-events.md) |
| D-15 | Model gateway | Thin adapters written in the project, not a gateway product | Yes | [5.3](05-ai-architecture.md) |
| D-23 | Semantic search | Deferred; structured search over research records first | Yes | [5.9](05-ai-architecture.md) |
| D-24 | Gradient-boosting libraries | Deferred to Phase 3; begin with transparent models | Yes | [4.4](04-research-engine.md) |

## 11.3 Open questions this proposal could not close

These are facts, not choices; each has an owner action.

| Question | How it gets answered |
|---|---|
| Price, depth and licence of Zacks consensus history on the data marketplace | The user views the product pages in a browser, or asks the vendor; an automated read was refused by this environment's access controls and was not pursued |
| Whether the analyst event history is a fixed archive or a rolling fifteen-year window | One query in the pilot |
| The time zone of the analyst event timestamps | The pilot, against known events |
| Whether a private predictive model counts as prohibited model training | Written answer from the vendor |
| Terms for storing index levels privately | The index owners, only if index series are wanted |
| Actual row counts and sizes | Measured in the pilot; replaces the estimates of [2.9](02-data-architecture.md) |
| Speed of local models on this workstation | Measured in Phase 0.5 |

The complete list of statements that could not be verified from a primary source is in
[3.9](03-data-providers.md).
