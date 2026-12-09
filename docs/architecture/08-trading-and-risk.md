# 8. Broker Integration, Order Management, Risk and Permissions

**Status:** PROPOSED — awaiting user review (REQ-CHAT-20261208-001, WORK-000001)
**Covers specification section 45 items:** 19 (broker integration architecture), 20 (order management design), 21 (risk and permission architecture); specification Parts X, XI and section 35
**Requirements:** MER-TRADE-001..008, MER-SEC-001..005, MER-AI-004 ([platform.md](../requirements/platform.md))

Nothing in this document is built before Phase 5, and no broker is selected by it. It is specified
now for two reasons: the permission model and the audit trail must exist from Phase 0.5 and must
already be strong enough for trading; and the research showed that broker APIs differ in ways
that shape the order model, which is cheaper to know before the first table is designed.

Broker facts were read from the brokers' documentation on 2026-12-08.

## 8.1 Separation of financial authority

```mermaid
flowchart LR
  SIG["Strategy signal"] --> PROP["Trade proposal"]
  AG["AI agent or user"] -->|"may prepare"| PROP
  PROP --> PORT["Portfolio evaluation"]
  PORT --> RISK["Risk validation"]
  RISK -->|"rejects"| STOP["Rejected, with reasons"]
  RISK -->|"passes"| APPR["Approval policy"]
  APPR -->|"human approval, or an enabled automatic policy"| INTENT["Order intent"]
  INTENT --> RISK2["Risk re-check at submission"]
  RISK2 --> SUB["Broker submission"]
  SUB --> TRACK["Execution tracking"]
  TRACK --> LEDGER["Ledger and portfolio accounting"]
  TRACK --> RECON["Reconciliation with the broker"]
```

| Subsystem | Decides | Cannot |
|---|---|---|
| AI agents | Nothing. They research, interpret, recommend and prepare proposals | Approve, submit, change limits, change their own permissions |
| Prediction and strategy engines | Forecasts and signals, deterministically | Size or send orders |
| Portfolio engine | Target allocation and order quantities | Override a risk rejection |
| Risk engine | Whether exposure is allowed | Be bypassed, configured or reasoned with by a model |
| Approval policy | Whether an allowed trade is authorized | Authorize what risk rejected |
| Execution engine | How an authorized order is sent and tracked | Create an order without an approved intent |
| Broker | What actually happened in the account | — |

Each arrow is a call to a deterministic service with its own permission level. The pipeline has no
branch that an agent's text can open: the risk engine takes structured input only and has no
dependency on the `ai` package (MER-TRADE-003).

## 8.2 Broker comparison

Seven brokers were found to offer a documented, currently available trading API for an
individual's own account.

| | Interactive Brokers | Alpaca | Tradier | tastytrade | Public | Schwab | E*TRADE |
|---|---|---|---|---|---|---|---|
| Runs unattended | Partly: a local gateway program, restarted daily, with a human login weekly | Yes: static keys | Yes: non-expiring token | Yes: durable refresh token | Yes: secret key | No: browser login every 7 days | No: login daily |
| Paper environment in the same API shape | Yes, after funding a live account | Yes | Yes | Yes | None found | None found | Sandbox with canned responses |
| Client order identifier | Yes | Yes, with a lookup endpoint | A free-form tag | Yes | Yes; it is the order's identity | None found | Yes, never returned |
| Server refuses a duplicate submission | Not documented | Not documented | No | No, stated | **Yes, stated** | No | A duplicate check is stated |
| Order events pushed | Yes; duplicates are normal | Yes; no replay documented | Yes, beta | Yes | Yes; at most once | Yes | None: polling only |
| Order types beyond the basics | The widest set, with venue control | Brackets, trailing stops, auction orders | Brackets | Brackets | Brackets, auction orders | Broad | Broad |
| US equity commission | Per share with a minimum of $0.35 or $1.00 per order | $0 | $0.35 per trade, or $0 on a monthly plan | $0 | $0 | Not found | Not found |
| Market data included | Non-consolidated; consolidated feed for a few dollars a month | One venue only; consolidated feed $99/month | Level 1 | Real-time | Real-time quotes | Not found | Not found |

Cells for Schwab and E*TRADE are the least certain, because their developer portals could not be
read directly; a further two brokers with APIs were examined only briefly and are omitted.

### Assessment

* **For a paper-first path that later becomes controlled live trading, three brokers have both a
  paper environment with the live API's shape and credentials that work unattended:** Alpaca,
  Tradier and tastytrade.
* **Interactive Brokers offers the most control** over order types and venues and inexpensive
  consolidated data, at the price of running and supervising a local gateway and logging in by
  hand every week. Its terms treat a company account as professional.
* **Schwab and E\*TRADE require recurring manual authentication,** which rules out unattended
  operation, whatever the quality of the rest of their APIs.
* **Only one broker documents that a repeated submission is refused by the server.** For all the
  others, duplicate-order protection is Meridian's job — which is why the order model below does
  not rely on the broker for it.
* **Every paper environment documents unrealistic fills** — ignoring order size, filling at the
  top of the book or at the mid-price, random partial fills, no fees. A broker's paper account
  tests the adapter, not the strategy.

**No broker is recommended for selection now** (MER-TRADE-007). The decision belongs to Phase 5
and depends on facts this research could not know, above all where the user already holds an
account ([D-07](11-risks-and-decisions.md)). Development starts against Meridian's own simulated
broker (8.9), so no choice is needed until the first real adapter is written.

**Update 2026-12-08:** the user holds an E*TRADE account and chose E*TRADE (D-07 decided). A
read-only integration — accounts, balances, positions, orders, transactions, quotes — is built
([12](12-data-acquisition.md),
[ADR-000204](../decisions/ADR-000204-etrade-read-only-integration-and-acquisition-foundation.md)).
The adapter contract of 8.3 and the order-management rules of this chapter apply when order entry
is added in Phase 5; E*TRADE's daily sign-in means live orders stay human-approved.

One licensing point from [3.5](03-data-providers.md) carries over: a broker's bundled market data
comes with its own terms, some of which restrict use in automated systems or with AI tools.
Meridian's separation of execution from market data (below) means the decision data can come from
a source whose licence fits.

## 8.3 Broker integration layer

Two independent interfaces, each with its own adapters, so that historical data, live data and
execution can come from three different vendors (MER-TRADE-002):

| Interface | Covers |
|---|---|
| `MarketDataSource` | Historical bars, intraday bars, quotes, trades, corporate actions, calendars |
| `BrokerAdapter` | Account, balances, buying power, positions, open orders, submit, cancel, replace, executions, account history, event stream |

Strategy, portfolio and risk code see neither; they deal in Meridian's own order and position
models.

The research identified eight behaviours that differ between brokers and cannot be hidden behind
a common call. The adapter contract therefore models each explicitly:

| Behaviour | How brokers differ | In the contract |
|---|---|---|
| Who names the order | Client-assigned integer, client UUID, server-assigned identifier, or none usable | Every order carries Meridian's own intent identifier plus the broker's identifier, which may arrive later and may change on a replace. The adapter maps the intent identifier to whatever field the broker accepts |
| Acknowledgement | Synchronous response; later callback; a question that must be answered first; a mandatory preview step | `submit` returns "sent, unconfirmed". Acknowledgement is always an event |
| Retry safety | Safe to resend; look up by client identifier, then resend; match by attributes only | Declared per adapter as one of those three policies; the order manager follows it and never improvises |
| Modification | In place; or a new order replacing the old, which can lose the race with a fill | Modelled as *replace*: may yield a new broker identifier, may fail because the original filled; changeable fields are listed per broker |
| Fills | One event per execution; or whole-order snapshots with cumulative quantities; later corrections and reversals | Both accepted. Executions are derived from cumulative changes where needed, de-duplicated on the execution identifier, and may be corrected by a later event |
| Event stream | No replay; at-most-once; duplicates; connection lifetime caps; or no stream at all | **Every stream is treated as lossy.** State is re-read after each connect, on a timer, and whenever an order stays unacknowledged too long |
| Session | Static keys; short tokens renewed from a secret; daily or weekly human login; maintenance windows | Session health is an adapter state: connected, read-only, needs human login, maintenance. Trading stops cleanly in the last three |
| Sessions, time in force, order types | The same intent is a flag, a duration, an order type or a routing field depending on the broker; "good till cancelled" may mean ninety days | A normalized pair (trading session × time in force) plus a **capability table per adapter**, as data: order types, sessions, fractional quantities, short selling, replaceable fields. The portfolio engine asks before it sends |

## 8.4 Order management

```mermaid
stateDiagram-v2
  [*] --> created
  created --> pending_approval : risk passed
  created --> rejected : risk rejected
  pending_approval --> approved
  pending_approval --> rejected : declined or expired
  approved --> submitted : intent recorded, then sent
  approved --> rejected : risk re-check failed
  submitted --> acknowledged
  submitted --> broker_rejected
  submitted --> unknown : timeout or lost connection
  acknowledged --> partially_filled
  acknowledged --> filled
  partially_filled --> filled
  acknowledged --> cancel_requested
  partially_filled --> cancel_requested
  cancel_requested --> cancelled
  cancel_requested --> filled : fill won the race
  acknowledged --> expired
  partially_filled --> expired
  unknown --> acknowledged : found at the broker
  unknown --> filled : found at the broker
  unknown --> broker_rejected : confirmed absent or rejected
  filled --> [*]
  cancelled --> [*]
  expired --> [*]
  rejected --> [*]
  broker_rejected --> [*]
```

These are the thirteen states of the specification. The rules that make them safe:

1. **An order intent is unique and durable before anything is sent.** The intent identifier is
   created with the approval and committed, together with a submission record, *before* the
   network call. A crash between commit and send leaves an intent that reconciliation finds
   unsent; a crash after the send leaves one that reconciliation finds at the broker
   (MER-TRADE-004).
2. **A time-out proves nothing.** A submission with no answer moves to `unknown`. From there the
   only exits are evidence from the broker: the order is found by its client identifier, or the
   broker's records show it absent after the adapter's stated settling time. Nothing is resent
   from `unknown` except under the adapter's declared retry policy.
3. **Transitions are events.** Each change of state is an appended row with its cause — a broker
   message, a user action, a reconciliation finding — so an order's history can be replayed and
   audited. Transitions not in the diagram are refused and raise an alert.
4. **Startup is a gate.** After a restart, and after any loss of the broker session, trading for
   an account is blocked until reconciliation has compared open orders, positions and recent
   executions with the broker and resolved every `unknown` (MER-TRADE-005).
5. **One writer.** A single execution worker holds the broker session and performs submissions,
   serialized per account. The web server and the agents enqueue; they never talk to a broker.
6. **Duplicate protection does not depend on the broker.** In addition to the unique intent, a
   pre-submission check refuses an order that matches an open order for the same account,
   security, side and quantity within a short window, unless the proposal says the repetition is
   intended.

## 8.5 Approval and execution policy

**Proposals are immutable once validated.** A trade proposal — account, security, side, quantity,
order type, limits, the strategy version and the evidence behind it — receives a content hash when
it passes validation. Approval refers to that hash, and expires after a configured time or when
the market state it was validated against has moved beyond a tolerance.

**Approval is a human act outside any model's reach.** It happens in the web application, in the
approval queue, by the signed-in user. There is no tool for it. Approving a live order asks for
recent re-authentication ([6.2](06-interfaces.md)).

**Submission carries no parameters.** `submit_approved_order` takes the identifier of an approved
proposal and nothing else, so what is sent is exactly what was approved. It requires the Trade
level, which no agent profile holds.

| Mode | Who authorizes | When |
|---|---|---|
| Paper, manual | The user approves each proposal | Phase 5 default |
| Paper, automatic | A policy authorizes proposals of a named strategy version in a paper account | Phase 5, to exercise the pipeline unattended |
| Live, manual | The user approves every order | Phase 6 start: **every live trade** |
| Live, automatic | An **execution policy** the user has explicitly enabled: one strategy version, one account, with its own ceilings (order size, daily count, daily notional), a validity period, and immediate suspension on any risk-limit breach or reconciliation break | Later, per strategy, by explicit decision |

An execution policy is the only way an order is created without a person approving it. It is
configuration owned by the user; it is not grantable to, editable by or visible as a tool to any
agent, and it authorizes only proposals that the strategy engine produced — never one prepared by
a model.

**Live trading is off unless three independent things are true** (MER-TRADE-001): the deployment
configuration enables it, which cannot be changed through any API; live broker credentials have
been installed by the user; and the account has been switched to live in the web application with
re-authentication. Every trading record carries its environment, paper and live accounts are
separate accounts, and the interface shows which one is active at all times.

## 8.6 Risk engine and safety controls

The risk engine is a set of pure, versioned rules evaluated over a proposal and the current state
of the account. It runs twice — when a proposal is validated and again immediately before
submission, because prices, positions and limits may have changed in between. Each evaluation is
stored with its inputs, the rule versions and every individual result.

**It fails closed.** A rule that cannot be evaluated — missing price, stale position, unreachable
broker — rejects the order.

| Control (specification section 33) | Implementation |
|---|---|
| Global kill switch | A persistent flag checked by the execution worker before every submission. Engaging is immediate and available to the user everywhere; optionally cancels open orders. Releasing requires the user and re-authentication. Risk-reducing cancellations remain possible while engaged |
| Maximum order size | By shares, by notional and by share of average daily volume |
| Maximum position size | By notional and by share of portfolio value |
| Maximum daily loss | Realized and unrealized against the day's opening equity; a breach suspends new opening orders |
| Maximum portfolio exposure | Gross and net |
| Sector concentration | By the sector classification in use, with its known limitation ([3.7](03-data-providers.md)) |
| Stale-data detection | Every price used carries its time; a price older than a limit that depends on the session rejects the order |
| Market-hours validation | From the exchange calendar and the adapter's capability table |
| Broker health | Adapter session state and time since the last successful reconciliation |
| Duplicate-order protection | 8.4, rule 6 |
| Position reconciliation | 8.8; a material break blocks the account |
| Complete audit logs | Every proposal, check, decision, order event and configuration change |
| Explicit live-trading enablement | 8.5 |

Limits are configuration that only the user can change. Changes are versioned and audited, and a
loosening takes effect only after a confirmation step. A recommendation from a model is never an
input to a rule (MER-TRADE-003).

## 8.7 Permissions, secrets and audit

This part exists from Phase 0.5.

### Principals and levels

| Element | Design |
|---|---|
| Principals | `user` (the owner), `agent` (owned by a user) and `service` (the worker, the scheduler) |
| Levels | Read, Analyze, Research, Prepare, Operate, Trade — **granted individually, not as a ladder**. Operate does not imply Prepare, and nothing implies Trade |
| Scope | Each grant can be narrowed: to datasets, to strategies, to accounts, to the paper environment, to an amount |
| Ceiling | An agent can never hold more than its owner. An API key carries its own maximum, which can only be narrower than its principal's grants |
| No self-escalation | Grants are changed only by a signed-in user. A database constraint additionally refuses a grant whose grantor is its own recipient — demonstrated by the schema smoke test |
| Enforcement | In the service layer, by the decorator around every operation, on the server, for every interface (MER-SEC-001). Interfaces only reflect it |
| Sign-in | Password hashed with a memory-hard function; session cookie; re-authentication for consequential actions. A second factor is offered and recommended before Phase 6 |

### Secrets

| Rule | Design |
|---|---|
| Never in the repository, configuration files, logs, job parameters, events or test fixtures | Log and audit writers redact known secret fields; a test scans fixtures and logs |
| API keys issued by Meridian | Shown once; only a hash is stored |
| Credentials Meridian holds for others — data providers, model services, brokers | Stored encrypted with authenticated encryption under a master key. The master key lives in a file readable only by the service account, outside the data directory and **outside the backups**, so a copy of the database alone exposes no credential |
| Separation of the most sensitive | Live broker credentials use a separate key and are loaded only by the execution worker, only when live trading is enabled. The web server process never holds them |
| Disclosure to models | Credentials are a data class that no model, local or hosted, ever receives ([5.5](05-ai-architecture.md)) |
| Rotation | Each credential records when it was set; the System screen lists them by age; replacing one is a single operation |

Losing the master key means re-entering the credentials, not losing data. That trade is
deliberate, and the recovery note says so.

### Network exposure

The server binds to the loopback address by default, and PostgreSQL in its container likewise.
Access from another device is an explicit choice, recommended through a private network overlay
with TLS, never by opening a port to the internet (MER-SEC-002). Authentication is required on
every interface regardless of where the request comes from.

### Audit

One append-only log records every operation with the principal, the interface, the required
level, the outcome and a digest of the parameters; denials are recorded as well as successes.
Each entry includes the hash of the previous one, so removal or alteration of history is
detectable, and the latest hash is written into each backup. For trading, the audit entry, the
order event and the ledger entry of an action share one correlation identifier.

## 8.8 Ledger and reconciliation

Meridian keeps its own books and compares them with the broker's; it does not derive history from
the broker's current positions (MER-TRADE-006).

| Element | Design |
|---|---|
| Journal | Append-only entries per account: fills, commissions, fees, deposits, withdrawals, dividends, interest, splits and other corporate-action adjustments. A correction is a reversing entry, never an edit |
| Positions and cash | Derived from the journal; cached for speed, rebuildable at any time |
| Tax lots | Opened by buys, closed by sells under the account's lot-selection method, which is set to match the broker's. Realized gain and loss come from lot closures; unrealized from current marks |
| Costs | Commissions and fees arrive separately from fills at some brokers and a day later at others; they are separate entries linked to the execution |
| Reconciliation | At startup, after every reconnect, and on a schedule: open orders, positions, cash and executions are compared with the broker |
| Breaks | Each difference is recorded with its size and a classification. An immaterial timing difference is noted; a **material break blocks trading on the account** until the user has investigated and recorded a resolution. Meridian never adjusts its books to match the broker automatically |

Tax-lot records are bookkeeping for analysis. They are not tax advice and are not a substitute for
the broker's tax documents.

## 8.9 Paper trading

Paper trading uses the same strategy, portfolio, risk, approval and order-management services as
live trading. Only the adapter behind `BrokerAdapter` differs (MER-TRADE-008).

| Stage | Adapter | Purpose |
|---|---|---|
| 1 | **Meridian's simulated broker**: deterministic, using the execution model of the backtester — spread, slippage, participation limits, partial fills, fees, rejections, market hours | Develops and tests the whole pipeline, including scripted failures: time-outs, duplicates, lost events, restarts in every state. A paper run can be reconciled against the strategy's backtest line by line |
| 2 | A real broker's paper environment | Tests the adapter: authentication, order formats, event handling, session expiry. Its fills are not evidence of strategy performance, for the reasons in 8.2 |

Paper results are stored in paper accounts and can never be mixed with live results in a report.
Every paper figure is labelled as simulated.

## 8.10 Rules of the market and of the account

Rules an automated retail system has to respect, and how the design treats them:

| Rule | Status on the research date | Treatment |
|---|---|---|
| Day-trading margin rules | The long-standing pattern-day-trader rule was replaced in 2026 by an intraday margin standard; brokers may take until October 2027 to switch, so which regime applies depends on the broker and the date | Meridian does not model the rule itself. It uses the buying power and restrictions the broker reports, and refuses an order the broker's figures do not support |
| Settlement | One business day after the trade | Settled and unsettled cash are tracked separately |
| Cash-account restrictions | Selling a security bought with unsettled funds can restrict the account for ninety days | A risk rule for cash accounts refuses orders that would cause it |
| Short sales | A locate is required, and a price test applies after a sharp fall | Out of initial scope: the first version is long-only. The capability table records what each broker supports |
| Brokers' API terms | Most restrict API use to the account owner's personal trading | Meridian is single-user by design; trading for others is out of scope |
| Market data for automated decisions | Real-time data used by a program is a distinct licence category at some sources | Examined when a live data source is chosen for Phase 4 ([3.5](03-data-providers.md)) |

## 8.11 Entities of the `trade` schema

Specified here; the DDL is written in Phase 5 against the experience of the earlier phases.

`account`, `portfolio`, `trade_proposal`, `risk_evaluation`, `risk_result`, `approval_request`,
`approval_decision`, `execution_policy`, `order_intent`, `order`, `order_event`,
`submission_attempt`, `execution`, `journal_entry`, `tax_lot`, `lot_closure`,
`reconciliation_run`, `reconciliation_break`, `risk_limit`, `kill_switch`.

## 8.12 Phasing

| Phase | Delivered |
|---|---|
| 0.5 | Principals, grants, API keys, sign-in, the permission decorator, the audit log, encrypted credential storage |
| 5 | Portfolio accounting, the risk engine, the order manager, the ledger, reconciliation, the simulated broker, then one real paper adapter |
| 6 | The live adapter, live enablement, the approval flow with re-authentication, the kill switch in live use, execution policies per strategy |
