# 9. Web Application Structure

**Status:** PROPOSED — awaiting user review (REQ-CHAT-20261208-001, WORK-000001)
**Covers specification section 45 item:** 22 (web application structure); specification section 25
**Requirements:** MER-ARCH-001, MER-SEC-001, MER-TRADE-001 ([platform.md](../requirements/platform.md))

## 9.1 Shape

A single-page application in React and TypeScript, built to static files and served by the
Meridian server from the same origin as the API. It contains **no financial logic**: every number
on screen is a field of an API response, and every action is a REST call to a service operation
(MER-ARCH-001). Its API types are generated from the server's OpenAPI document, so a contract
change that the client has not followed fails the build instead of failing in the browser.

Technology choices and their reasons are in [1.3](01-architecture-overview.md).

## 9.2 Application shell

| Element | Purpose |
|---|---|
| Navigation rail | The fourteen areas of the specification |
| Command palette | Jump to any security, analyst, firm, experiment, strategy or job by name or identifier |
| Context bar | The current security, date range and benchmark, shared by the panels of a workspace |
| Environment badge | **PAPER** or **LIVE**, always visible, with distinct colouring across Portfolio, Risk and Trading (MER-TRADE-001) |
| Job tray | Running and recent jobs with progress and cancel |
| Assistant panel | A collapsible conversation that knows what is on screen ([9.5](#95-contextual-ai)) |
| Status strip | Data freshness, provider health, worker state, and from Phase 5 the kill-switch state |

**Workspaces.** Research is done in dockable panels — a price chart, an event list, a result
table, a distribution — that the user arranges and saves by name. Panels in a workspace are
linked through the context bar: choosing a security in one updates the others.

## 9.3 Navigation areas

| # | Area | Main screens | First available |
|---|---|---|---|
| 1 | Overview | Market conditions, notable analyst events, recent revisions, watchlists, acquisition and automation health; later top signals, strategy and portfolio status, AI summaries | 0.5 (system health), grows each phase |
| 2 | Markets | Security search and profile, price chart with corporate actions, benchmarks, sectors | 1 |
| 3 | Analyst Intelligence | Upgrade/downgrade feed, price-target changes, estimate revisions, analyst and firm histories, consensus trends, security-level view | 1 (feeds), 2 (performance) |
| 4 | Research Lab | Event-study builder, filters, group and signal comparison, benchmark comparison, sector analysis, experiment history, export | 2 |
| 5 | Predictions | Current predictions with probability, expected return and historical frequency shown separately; calibration; model comparison; outcome tracking | 3 |
| 6 | Strategy Lab | Strategy versions, backtests, parameter sweeps, walk-forward, comparison, promotion status | 3 |
| 7 | Live Monitor | Incoming events, live signals, automated research results, alerts, provider health | 4 |
| 8 | Portfolio | Holdings, cash, exposure, concentration, correlation, P&L, dividends, tax lots, attribution | 5 |
| 9 | Risk | Limits and their utilisation, risk checks and rejections, kill switch | 5 |
| 10 | Trading | Account state, proposals, approval queue, open orders, order and execution history, broker connectivity, reconciliation | 5 (paper), 6 (live) |
| 11 | Automation | Workflows, schedules, runs, job queue, dead letters, retry controls | 0.5 (jobs), 4 (workflows) |
| 12 | AI Workspace | Conversations, agents and their activity, tool-call history, model routing, approval requests, research continuity | 0.5 (models, tool log), 2 (research) |
| 13 | Data Center | Providers and licences, coverage, acquisition jobs, data quality, storage, ingestion history | 1 |
| 14 | System | Configuration, principals and keys, logs, backups and restore tests, health | 0.5 |

An area appears in navigation when its phase delivers it. An unbuilt area is not shown as a
disabled placeholder (MER-GOV-002).

## 9.4 Contextual navigation

Relationships are first-class: every identifier on screen is a link, and every entity page offers
its neighbours. Selecting an analyst upgrade, as in the specification's example, opens an event
page from which the user reaches:

| Link | Destination |
|---|---|
| The underlying event | Normalized fields, the three timestamps with their precision, the availability rule applied, corrections, and the raw provider record |
| Price behaviour | The security's chart with this and neighbouring events marked |
| Related revisions | Estimate and target changes for the security in a window around the event |
| The analyst | Their previous recommendations and point-in-time track record |
| Similar historical events | A pre-filled event study on the matching filter |
| Predictions | What the active models produced for this event, and the outcome once known |
| Strategies | Which strategy versions selected or ignored it, and why |

Three conventions make hours of investigation tolerable:

* **Provenance on demand.** Any figure can be expanded to show where it came from: the
  experiment, its snapshot, the sample size, and the caveats block.
* **Uncertainty is displayed, not footnoted.** Results show sample size and interval beside the
  estimate, and an insufficient sample is shown as such instead of as a number.
* **Shareable state.** The filter and view of every screen are encoded in its address, so a
  finding can be bookmarked, linked from a research note, or opened by an agent.

## 9.5 Contextual AI

The assistant panel is available on every screen and receives a structured description of what
the user is looking at — the entity identifiers, the filter, the experiment — not a screenshot or
scraped text. It works through the same tool catalogue as any external AI client
([6.2](06-interfaces.md)), under the user's permissions or a narrower agent profile, and:

* every figure it quotes is rendered as a link to the record it came from, and a figure without a
  source record is not rendered as a figure;
* anything consequential it prepares — a workflow, a strategy draft, later a trade proposal —
  appears as a proposal card that the user approves or rejects in the normal approval queue;
* it can be switched off entirely, and no screen depends on it (MER-ARCH-005).

## 9.6 Access and safety in the interface

* **Sign-in is required even locally.** The server listens on localhost by default, but other
  local processes and browser pages can reach localhost; a session cookie with same-site
  protection and an anti-forgery token on state-changing requests closes that route.
* **The interface reflects permissions; it does not enforce them.** A control the user's levels
  do not allow is hidden or disabled, and the server refuses the call regardless (MER-SEC-001).
* **Consequential actions are explicit.** Enabling a workflow, activating a model, approving a
  trade and, above all, enabling live trading each use a confirmation that states exactly what
  will happen, and are recorded in the audit trail.

## 9.7 Delivery by phase

| Phase | Web deliverable |
|---|---|
| 0.5 | Shell, sign-in, System and a basic health dashboard, job tray, AI model settings and tool-call log |
| 1 | Data Center, Markets, the Analyst Intelligence feeds, data-quality dashboard |
| 2 | Research Lab, analyst performance, saved workspaces, the assistant with research tools |
| 3 | Predictions and Strategy Lab |
| 4 | Live Monitor, the workflow builder, alerts |
| 5 | Portfolio, Risk, Trading in paper mode |
| 6 | Live trading controls and the approval flow for real orders |
