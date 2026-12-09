# 6. Interfaces: MCP, REST API and Python SDK

**Status:** PROPOSED — awaiting user review (REQ-CHAT-20261208-001, WORK-000001)
**Covers specification section 45 items:** 15 (MCP tool architecture), 16 (REST API design), 17 (Python SDK design); specification Parts VI and VII
**Requirements:** MER-ARCH-001..004, MER-ARCH-006, MER-AI-001, MER-AI-004, MER-SEC-001..003 ([platform.md](../requirements/platform.md))

Protocol and package facts in this document were read from primary sources on 2026-12-08.

## 6.1 One operation, four surfaces

Every capability is one **service operation**: a typed function in a domain package with a
request model, a response model, a required permission level, and a mode (answers immediately, or
submits a job). Operations are listed in one registry. The four external surfaces are produced
from that registry and contain no logic of their own:

| Surface | What it adds to the operation |
|---|---|
| REST endpoint | A path and verb, HTTP status codes, pagination parameters |
| MCP tool | A name, a description written for a model, the input and output JSON Schema, behaviour annotations |
| SDK method | A Python signature and typed return value |
| CLI command | Argument parsing and table or JSON output |

A test fails the build when an operation in the registry is missing from a surface without a
recorded reason, or when two surfaces return different data for the same call. That test is what
keeps the dashboard, the API, the SDK and the AI tools from drifting apart (MER-ARCH-001).

**Naming rule.** The MCP tool name and the SDK method name are the same word, and the operation
identifier is the namespace plus that name: the tool `run_event_study` is
`meridian.research.run_event_study(...)` in Python and `research.run_event_study` in the audit
log. The namespaces are those of the specification, plus `data`, `jobs` and `ai`, which the
specification's endpoint list implies but its SDK list does not name.

## 6.2 Operation and tool catalogue

All tool names of specification section 18 are kept. **Level** is the permission the server
requires. **Mode** is `S` (synchronous, bounded) or `J` (submits a job and returns a handle).
**Phase** is when the operation first exists.

### Market and data intelligence

| MCP tool / SDK method | Namespace | REST | Level | Mode | Phase |
|---|---|---|---|---|---|
| `search_securities` | `securities` | `GET /securities` | Read | S | 1 |
| `get_security_profile` | `securities` | `GET /securities/{id}` | Read | S | 1 |
| `get_market_history` | `market` | `GET /securities/{id}/bars` | Read | S | 1 |
| `search_analyst_events` | `market` | `GET /analyst-events` | Read | S | 1 |
| `get_analyst_history` * | `analysts` | `GET /analysts/{id}/events` | Read | S | 1 |
| `get_estimate_history` | `estimates` | `GET /securities/{id}/estimates` | Read | S | 1 |
| `get_corporate_actions` | `market` | `GET /securities/{id}/corporate-actions` | Read | S | 1 |
| `get_data_coverage` | `data` | `GET /data/coverage` | Read | S | 1 |
| `get_data_quality_report` | `data` | `GET /data/quality` | Read | S | 1 |

### Research

| MCP tool / SDK method | Namespace | REST | Level | Mode | Phase |
|---|---|---|---|---|---|
| `run_event_study` | `research` | `POST /research/event-studies` | Analyze | J | 2 |
| `run_signal_analysis` | `research` | `POST /research/signal-analyses` | Analyze | J | 2 |
| `compare_signal_groups` | `research` | `POST /research/group-comparisons` | Analyze | J | 2 |
| `analyze_analyst_performance` | `analysts` | `POST /analysts/performance-analyses` | Analyze | J | 2 |
| `calculate_forward_returns` | `research` | `POST /research/forward-returns` | Analyze | S, capped | 2 |
| `compare_benchmarks` | `research` | `POST /research/benchmark-comparisons` | Analyze | S | 2 |
| `run_sector_analysis` | `research` | `POST /research/sector-analyses` | Analyze | J | 2 |
| `run_walk_forward_test` | `research` | `POST /research/walk-forward-tests` | Research | J | 3 |
| `get_experiment_results` | `research` | `GET /research/experiments/{id}` | Read | S | 2 |
| `compare_experiments` | `research` | `POST /research/experiment-comparisons` | Analyze | S | 2 |
| `search_research_records` * | `research` | `GET /research/records` | Read | S | 2 |
| `record_research_note` * | `research` | `POST /research/notes` | Research | S | 2 |
| `generate_research_report` | `research` | `POST /research/reports` | Analyze | J | 2 |

An event study is an Analyze-level operation, as in the specification's own examples. The
Research level is needed to register a hypothesis, to run a confirmatory experiment against the
locked holdout, and to run backtests and walk-forward tests ([4.3](04-research-engine.md)).

### Predictions and strategies

| MCP tool / SDK method | Namespace | REST | Level | Mode | Phase |
|---|---|---|---|---|---|
| `evaluate_security` | `predictions` | `POST /predictions/evaluations` | Analyze | S | 3 |
| `get_prediction_history` | `predictions` | `GET /predictions` | Read | S | 3 |
| `create_strategy_draft` | `strategies` | `POST /strategies` | Prepare | S | 3 |
| `validate_strategy` | `strategies` | `POST /strategies/{id}/versions/{v}/validation` | Research | S | 3 |
| `run_strategy_backtest` | `strategies` | `POST /strategies/{id}/versions/{v}/backtests` | Research | J | 3 |
| `compare_strategies` | `strategies` | `POST /strategies/comparisons` | Analyze | S | 3 |
| `get_strategy_performance` | `strategies` | `GET /strategies/{id}/performance` | Read | S | 3 |

### Portfolio

| MCP tool / SDK method | Namespace | REST | Level | Mode | Phase |
|---|---|---|---|---|---|
| `get_portfolio_summary` | `portfolio` | `GET /portfolios/{id}` | Read | S | 5 |
| `get_portfolio_positions` | `portfolio` | `GET /portfolios/{id}/positions` | Read | S | 5 |
| `analyze_portfolio_risk` | `risk` | `POST /portfolios/{id}/risk-analyses` | Analyze | S | 5 |
| `create_allocation_proposal` | `portfolio` | `POST /portfolios/{id}/allocation-proposals` | Prepare | S | 5 |
| `get_exposure_report` | `risk` | `GET /portfolios/{id}/exposure` | Read | S | 5 |

### Operations

| MCP tool / SDK method | Namespace | REST | Level | Mode | Phase |
|---|---|---|---|---|---|
| `start_data_acquisition` | `data` | `POST /data/acquisitions` | Operate | J | 1 |
| `get_job_status` | `jobs` | `GET /jobs/{id}` | Read | S | 0.5 |
| `get_job_result` * | `jobs` | `GET /jobs/{id}/result` | That of the job's operation | S | 0.5 |
| `list_jobs` * | `jobs` | `GET /jobs` | Read | S | 0.5 |
| `cancel_job` * | `jobs` | `POST /jobs/{id}/cancel` | The submitter, or Operate | S | 0.5 |
| `retry_failed_job` | `jobs` | `POST /jobs/{id}/retry` | Operate | J | 0.5 |
| `get_system_health` | `system` | `GET /system/health` | Read | S | 0.5 |
| `get_my_access` * | `system` | `GET /system/access` | Any authenticated principal | S | 0.5 |
| `get_automation_status` | `automation` | `GET /automation/status` | Read | S | 4 |

`start_data_acquisition` starts only acquisition plans that the user has already approved
(provider, dataset, range, budget). It cannot define a new one — the specification's wording for
Operate is "start *approved* acquisition and automation workflows".

### Trading

| MCP tool / SDK method | Namespace | REST | Level | Mode | Phase |
|---|---|---|---|---|---|
| `get_account_status` | `trading` | `GET /accounts/{id}` | Read | S | 5 |
| `get_open_orders` | `trading` | `GET /orders?state=open` | Read | S | 5 |
| `get_trade_history` | `trading` | `GET /trades` | Read | S | 5 |
| `create_trade_proposal` | `trading` | `POST /trade-proposals` | Prepare | S | 5 |
| `validate_trade_proposal` | `trading` | `POST /trade-proposals/{id}/validation` | Prepare | S | 5 |
| `request_trade_approval` | `trading` | `POST /trade-proposals/{id}/approval-request` | Prepare | S | 5 |
| `get_trade_proposal` * | `trading` | `GET /trade-proposals/{id}` | Read | S | 5 |
| `submit_approved_order` | `trading` | `POST /orders` | Trade | S | 5 paper, 6 live |
| `cancel_order` | `trading` | `POST /orders/{id}/cancel` | Trade | S | 5 paper, 6 live |
| `reconcile_account` | `trading` | `POST /accounts/{id}/reconciliations` | Operate | J | 5 |

`*` marks operations this proposal adds to the specification's list: the job result, list and
cancel tools that asynchronous work requires; a way for an agent to learn what it is allowed to
do; the research-memory tools of [5.9](05-ai-architecture.md); and a way to read a proposal's
approval state.

### Operations that are deliberately not tools

These exist in the REST API for the signed-in user only. They are absent from the MCP catalogue
and refuse API keys that belong to agents (MER-AI-004):

| Operation | REST | Why it is human-only |
|---|---|---|
| Decide an approval request | `POST /approvals/{id}/decision` | Approval must be an authenticated human act, out of band from any model |
| Kill switch | `PUT /trading/kill-switch` | Engaging is immediate; releasing requires the user |
| Enable live trading, set risk limits | `PUT /trading/live`, `PUT /risk/limits` | Explicit configuration only (MER-TRADE-001) |
| Principals, grants, API keys | `/system/principals`, `/system/grants`, `/system/api-keys` | No principal may raise its own privileges |
| Enable a consequential workflow, activate a model version | `POST /automation/workflows/{id}/enable`, `POST /models/{id}/activation` | [7.3](07-automation-and-events.md), [4.4](04-research-engine.md) |
| Model endpoints and credentials, data-sharing policy | `/ai/endpoints`, `/ai/policy` | Controls where data may be sent |
| Provider credentials, licence records, acquisition plans | `/data/providers`, `/data/licences`, `/data/plans` | Spending and licence commitments |

`submit_approved_order` accepts nothing but the identifier of a proposal that is in the approved
state, unexpired, and unchanged since approval. It cannot carry a symbol, a quantity or a price,
so there is no argument through which a model could alter what was approved
([8.5](08-trading-and-risk.md)).

## 6.3 MCP server

### Protocol position

The protocol changed substantially in 2026. Its current revision, dated 2026-07-28, is stateless:
there is no initialization handshake and no session, each request names its own protocol version,
the HTTP transport is plain POST, and the older HTTP-plus-event-stream transport is deprecated.
Server-initiated features (sampling, roots, protocol-level logging) are deprecated as well.
Consequences for the design:

| Decision | Reason |
|---|---|
| **Tools are the primary surface**; resources and prompts are secondary | Tools are supported by every client. Nothing in Meridian depends on a deprecated feature |
| **Serve both protocol eras from one endpoint** | Many installed clients still speak the 2025 revisions and cannot be upgraded by the user. Both maintained Python implementations answer the old handshake and the new stateless requests from the same endpoint |
| **Meridian never borrows the client's model** | The mechanism for that is deprecated, with the stated migration path being direct use of model APIs — which is what the AI Gateway is |
| **Long-running work uses explicit job tools**, not the protocol's task mechanism | See [6.4](#64-long-running-operations) |

### Transport and access

| Client situation | Transport | Authentication |
|---|---|---|
| A client on this workstation that can reach a local address | Streamable HTTP at `http://127.0.0.1:8750/mcp`, served by the Meridian server process | The agent's API key as a bearer token |
| A client that can only launch a local command | `meridian mcp-stdio`: a small bridge process that forwards each request to the server above | The agent's API key, read by the bridge from the operating-system keyring or its environment |
| A client on another machine | **Not enabled by default.** When wanted: the same endpoint reached through a private network overlay or an authenticated tunnel with TLS, never a port opened to the internet | API key at first; the protocol's OAuth-based authorization if a client requires it |

Two points deserve emphasis:

* **The stdio bridge is a client of the server, not a second server.** Both Python
  implementations skip their authorization layer entirely over stdio, on the assumption that a
  locally launched process is trusted. If the bridge embedded the services directly, every local
  AI client would hold whatever the database credentials allow. As a forwarding client it carries
  one agent's key, and every permission check and audit entry happens in the one place it happens
  for everything else.
* **A token is required on localhost too.** Other local programs and pages open in a browser can
  reach a localhost port. The endpoint also validates the `Host` and `Origin` headers.

### Implementation choice

| Option | Assessment |
|---|---|
| **Official protocol SDK for Python, version 2.x — recommended** | Reference implementation, small dependency set, mounts into the web server as a sub-application, serves both protocol eras. Authorization per tool is not built in, which does not matter here: Meridian's permission check lives in the service layer and must hold for every surface anyway |
| Standalone higher-level framework, version 4.x | Builds on the SDK and adds declarative per-tool authorization, hiding of unauthorized tools, OAuth provider integrations, the task extension and generation from an OpenAPI document. Worth adopting if remote OAuth access becomes a requirement |
| Generating tools automatically from the REST API | Rejected. The default of such generators is that every route becomes a tool, which is the opposite of what a financial application wants; one such generator has had no release for over sixteen months |

The MCP layer is isolated behind the registry of 6.1, so changing the implementation later means
rewriting one adapter module, not the tools.

### Tool design rules

1. **Hand-written, task-shaped tools.** A tool corresponds to something a researcher would ask
   for, with a description written for a model: what it does, when to use it, what it costs, what
   it returns.
2. **Declared output schemas.** Every tool returns structured content that validates against its
   schema. Every result carries the identifiers of the records behind it, the as-of times used
   and, for research results, the caveats block of [4.1](04-research-engine.md).
3. **Bounded results.** Synchronous tools cap rows and return a cursor. A request that would
   exceed the cap is refused with a pointer to the job-based alternative, never silently
   truncated.
4. **Honest annotations.** Read-only tools are annotated as such; `submit_approved_order` and
   `cancel_order` are annotated as consequential. Annotations help a client decide when to ask its
   user for confirmation, but they are hints: the server relies on none of them.
5. **The listing reflects the caller.** `tools/list` returns only the tools the authenticated
   principal's levels allow, so an agent is not shown operations it cannot use. The check at call
   time is the one that counts.
6. **Static, versioned descriptions.** Tool descriptions never contain data, so retrieved content
   cannot reach a client through them, and clients that pin descriptions see changes only on a
   release.
7. **Provider text is marked.** Fields whose content originates outside Meridian are flagged in
   the schema as untrusted text ([5.7](05-ai-architecture.md)).
8. **Typed errors.** Permission denied, validation failed, not found, conflict, rate limited and
   data unavailable are distinct, with a message a model can act on.

### Resources

Resources give a client read-only, addressable context. Each is the same data as the
corresponding read operation, under the same permission:

| Resource | Address pattern |
|---|---|
| Security profile | `meridian://securities/{security_id}` |
| Analyst history | `meridian://analysts/{analyst_id}/events` |
| Strategy definition | `meridian://strategies/{strategy_id}/versions/{version}` |
| Experiment record | `meridian://research/experiments/{experiment_id}` |
| Data coverage report | `meridian://data/coverage` |
| Prediction history | `meridian://predictions/{security_id}` |
| Portfolio summary | `meridian://portfolios/{portfolio_id}` |
| System health | `meridian://system/health` |
| Trading account state | `meridian://accounts/{account_id}` |

### Prompts

The eight workflows of the specification are provided as prompts: investigate an analyst upgrade,
analyze an earnings revision, evaluate historical signal performance, review strategy
robustness, investigate portfolio concentration, generate the weekly intelligence report, audit a
backtest, review strategy degradation. Each is a parameterized instruction that names the tools to
use and the evidence standard to meet — sample sizes and caveats are to be reported, and no figure
is to be stated without its record. A prompt grants nothing; the tools it mentions are still
checked.

Resources and prompts were confirmed to exist in the current revision; their detailed pages for
that revision were not read during the research and are verified when they are implemented in
Phase 0.5.

## 6.4 Long-running operations

The protocol has a standard mechanism for long-running calls, but it is an optional extension, the
official extension matrix shows almost no client applications supporting it, and the official
Python SDK does not implement it yet. Since the current revision also removed resumable streams, a
dropped connection loses a synchronous call. Meridian therefore uses ordinary tools that every
client can call (MER-ARCH-006):

```mermaid
sequenceDiagram
  participant C as AI client
  participant M as MCP tool layer
  participant S as Service operation
  participant W as Worker
  C->>M: run_event_study(specification)
  M->>S: validate, check permission, audit
  S-->>M: job handle
  M-->>C: job_id, status queued, operation, created_at, metadata
  W->>S: claims and runs the job
  C->>M: get_job_status(job_id)
  M-->>C: running, progress
  C->>M: get_job_status(job_id)
  M-->>C: succeeded, experiment_id
  C->>M: get_experiment_results(experiment_id)
  M-->>C: validated result with sample sizes and caveats
```

* The handle contains the five fields the specification lists: job identifier, initial status,
  operation type, creation time and metadata (estimated size, and how to fetch the result).
* `get_job_status` may be asked to wait a few seconds for a change before answering, which spares
  a client a tight polling loop without holding a request open indefinitely.
* `cancel_job` is honoured where the operation declares it safe ([7.1](07-automation-and-events.md)).
* A repeated submission with the same idempotency key returns the existing job.

The job table is the same one the web application and the REST API use, so a job started by an
agent is visible in the job tray, and the reverse. When clients adopt the protocol's task
extension, it can be offered on top of the same job table as an optimization.

## 6.5 REST API

The REST API is the complete surface: everything the web application does, it does through this
API.

| Aspect | Design |
|---|---|
| Namespace | `/api/v1/`. Paths in this document are relative to it |
| Representation | JSON; `snake_case` fields; timestamps in ISO 8601 with offset; decimal quantities as strings where precision matters (prices, money) |
| Authentication | Browser: session cookie with same-site protection and an anti-forgery token on state-changing requests. Programs: API key as a bearer token. No anonymous endpoint except a liveness probe |
| Authorization | The operation's level and scope are checked on the server for the authenticated principal; a refusal is `403` with the missing level named, and is audited |
| Validation | Pydantic request models; a failure is `422` listing each field |
| Errors | One shape for all errors, following the HTTP problem-details standard: a stable `type`, `title`, `status`, `detail`, plus `correlation_id` |
| Point-in-time reads | Every historical read accepts `as_of` (market time) and `system_as_of`, and echoes the values used. Omitting them means "now" and is stated in the response |
| Pagination | Cursor-based: `limit` and `cursor` in, `next_cursor` out. Offsets are not offered, because they are unstable on append-only data and slow on large tables |
| Filtering and sorting | Named query parameters per resource (for example `security_id`, `event_type`, `firm_id`, `from`, `to`); `sort=field` or `sort=-field` from a per-resource allow-list |
| Asynchronous operations | A `J` operation answers `202 Accepted` with the job representation and a `Location` header for `/jobs/{id}` |
| Idempotency | State-changing requests accept an `Idempotency-Key` header; a repeat returns the original outcome |
| Rate limiting | Per principal, in the server process, answering `429` with `Retry-After`. Its purpose on a local system is to contain a runaway script or agent, not to resist abuse |
| Audit | Every call writes an audit entry: principal, interface, operation, parameters digest, outcome, correlation identifier |
| Documentation | An OpenAPI 3.1 document generated from the code at `/api/v1/openapi.json`, with a browsable reference. It is generated, never written by hand |
| Live updates | `GET /events/stream` pushes display updates to the browser ([7.2](07-automation-and-events.md)) |

**Endpoint groups** follow the specification's domains: markets, securities, analyst
intelligence, estimates, research, predictions, strategies, portfolios, risk, trading, accounts,
orders, jobs, automation, AI and system administration. The catalogue in 6.2 lists the endpoints
that correspond to tools; each group also has the plain list, read and filter endpoints the
screens of [9.3](09-web-application.md) need, and the human-only endpoints listed above.

**The API specification as a Phase 0 deliverable** is the catalogue and the conventions of this
section. A complete OpenAPI document is produced by the code from Phase 0.5 on, and the
committed copy is compared against the generated one on every change, so an unintended contract
change fails a test.

**Backward compatibility.** Within `v1`, changes are additive: new endpoints, new optional
parameters, new response fields. Removing or changing a field requires `v2`; `v1` then continues
for a stated period and marks affected responses with deprecation headers.

## 6.6 Python SDK

The SDK is part of the same distribution; installing it without the server extra brings only the
contracts and an HTTP client.

```python
from meridian import MeridianClient

meridian = MeridianClient()            # address and key from configuration or the keyring

events = meridian.market.search_analyst_events(event_type="upgrade", days=30)

study = meridian.research.run_event_study(signal="analyst_upgrade", horizons=[21, 63, 126])
study.wait(timeout=600)                # optional: block until the job finishes
results = meridian.research.get_experiment_results(study.id)

frame = results.to_polars()            # tabular results as a data frame
print(results.caveats)                 # the limitations travel with the numbers
```

This is the specification's example, working as written.

| Aspect | Design |
|---|---|
| Namespaces | `market`, `securities`, `analysts`, `estimates`, `research`, `predictions`, `strategies`, `portfolio`, `risk`, `trading`, `automation`, `system`, plus `data`, `jobs` and `ai` |
| Transports | **HTTP** (default): calls the REST API with an API key. **In-process**: for scripts and notebooks on the workstation, the same service operations are called directly, without a running server. The in-process transport is supplied by the server installation and loaded on request, so the SDK package itself imports nothing from the server side ([1.8](01-architecture-overview.md)) |
| Permissions in local mode | The in-process transport still runs every call through the permission check and the audit log under a named principal. It needs database credentials and is therefore for the owner, not for agents |
| Types | Arguments and results are the Pydantic contract models. Tabular results convert to Polars or pandas |
| Jobs | A `J` method returns a handle with `id`, `status()`, `wait()`, `result()` and `cancel()`. `get_experiment_results` accepts an experiment identifier or the identifier of the job that produced it |
| Errors | Typed exceptions that mirror the API's error types: `PermissionDenied`, `ValidationFailed`, `NotFound`, `Conflict`, `RateLimited`, `JobFailed` |
| Sync and async | `MeridianClient` and `AsyncMeridianClient` with the same methods |
| No logic | Methods are produced from the operation registry. A formula, a default or a transformation in the SDK is a defect: the architecture rule that `sdk` may import only `contracts` makes it hard to write one by accident |

## 6.7 Command line

`meridian` is the operator's tool: `serve`, `worker`, `mcp-stdio`, `db migrate`, `backup`,
`restore-test`, and thin wrappers for the operations most useful in a terminal (`jobs list`,
`data coverage`, `system health`). It uses the SDK, so it adds no fourth implementation.

## 6.8 Phasing

| Phase | Interfaces delivered |
|---|---|
| 0.5 | The registry, the REST skeleton with system, jobs and access endpoints, the MCP endpoint and bridge with the first read-only tools, the SDK client, API keys and audit — the exit demonstration of [10.2](10-roadmap-and-testing.md) |
| 1 | Market and data intelligence, and the data operations |
| 2 | Research operations, resources and prompts for research |
| 3 | Prediction and strategy operations |
| 4 | Automation operations |
| 5–6 | Portfolio, risk and trading operations, paper first |
