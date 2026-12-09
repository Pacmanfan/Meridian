# 7. Automation and Event Architecture

**Status:** PROPOSED — awaiting user review (REQ-CHAT-20261208-001, WORK-000001)
**Covers specification section 45 item:** 18 (automation and event architecture); specification sections 21–24
**Requirements:** MER-ARCH-006, MER-ARCH-007, MER-AI-005, MER-SEC-005 ([platform.md](../requirements/platform.md))

Three small mechanisms, all in PostgreSQL, carry every background activity of the platform:
**jobs** (do this work), **events** (this happened) and **workflows** (when this happens, or at
this time, do these steps). None needs a separate broker, and each is a table the user can
inspect.

## 7.1 Jobs

A job is the unit of asynchronous work and the object every interface returns for a long-running
operation (MER-ARCH-006).

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running : claimed by a worker
  running --> succeeded
  running --> failed : error, attempts exhausted
  running --> queued : error, retry scheduled
  running --> cancel_requested : cancel
  queued --> cancelled : cancel
  cancel_requested --> cancelled : worker stops at a safe point
  running --> queued : worker lost, heartbeat expired
  succeeded --> [*]
  failed --> [*]
  cancelled --> [*]
```

| Aspect | Design |
|---|---|
| Submission | A service operation validates its parameters, checks permission, inserts the job and returns `job_id`, status, operation type, creation time and metadata. Nothing runs in the request |
| Idempotency | A caller may pass an idempotency key; a repeated submission returns the existing job instead of creating another |
| Claiming | Workers take the next job with `FOR UPDATE SKIP LOCKED`, ordered by priority and due time, and are woken by `LISTEN/NOTIFY` rather than polling tightly |
| Execution | In a child process, so a crash or a memory spike in numerical code cannot take the worker down, and CPU-bound work uses all cores |
| Progress | The job row carries a small progress document that the interfaces show |
| Retries | Per-operation policy: attempts, back-off, and which errors are retryable. A provider rate-limit is; a validation error is not |
| Crash recovery | A running job refreshes a heartbeat. When it expires the job is re-queued if the operation is declared restartable, otherwise failed with the reason |
| Cancellation | Cooperative: the job checks for `cancel_requested` at safe points. An operation that cannot stop safely is declared non-cancellable and the request is refused with an explanation |
| Results | Small results in the job row; large ones as an artifact referenced by the job and, for research, by the experiment record |

**Why not an existing task-queue library.** A maintained PostgreSQL-backed queue library exists
and would supply claiming, retries and periodic tasks. The job, however, is a user-visible,
audited object with permissions, progress and cancellation that three external interfaces expose;
keeping that state in a library's private tables would mean maintaining two views of every job.
The claiming loop itself is a few hundred lines and is covered by the crash tests of
[10.3](10-roadmap-and-testing.md). This is a technical default, listed as
[D-14](11-risks-and-decisions.md) so it can be reversed cheaply before Phase 0.5 ends.

## 7.2 Domain events

An event states that something happened: `analyst.upgrade.detected`, `market.data.updated`,
`acquisition.job.failed`, `prediction.generated`, later `order.filled`.

| Property | Design |
|---|---|
| Schema | Each event type is a versioned Pydantic model in `contracts`. Changes are additive; a breaking change is a new version, and consumers declare the versions they accept |
| Identity | `event_id` (UUID) plus a monotonically increasing sequence number; `correlation_id` ties together everything caused by one request, `causation_id` points at the direct cause |
| Publication | **Transactional outbox:** the event row is inserted in the same transaction as the change it announces (MER-ARCH-007). There is no "publish after commit" step that can be lost |
| Delivery | A dispatcher in the worker reads the outbox in commit-safe order and invokes subscribed consumers. Each consumer keeps its own position |
| Guarantee | At-least-once. A consumer may see an event twice after a crash, so every consumer is idempotent: it applies the event and advances its position in one transaction |
| Failure | After a bounded number of attempts the event goes to that consumer's dead-letter table and is shown in the Automation screen with a retry control. Other consumers are unaffected |
| Ordering | Per consumer, in sequence order. Nothing relies on ordering across consumers |
| Live interface updates | A lightweight stream to the browser for display only. It is a convenience: if it drops, the screen reloads state from the API |

**Commit-safe order** matters because sequence numbers are assigned before commit: a transaction
holding number 41 may commit after one holding 42. A consumer that had already moved past 42
would never see 41. Each outbox row therefore records its transaction, and a consumer reads only
rows older than every transaction still in progress. The smoke test exercises this read.

**Consequential events** — anything that can lead to an order or to spending money — are
processed only through this durable path, never through the display stream, and their consumers
write an audit entry.

## 7.3 Workflows

A workflow is a persistent, versioned definition: a **trigger** and an ordered set of **steps**.

| Element | Options |
|---|---|
| Trigger | A schedule (cron expression with time zone and an exchange-calendar condition such as "after the close on trading days"); a domain event with a filter; or manual |
| Step | Exactly one service operation with parameters, which may reference outputs of earlier steps. A step is run as a job |
| Control | Sequential by default; a step may fan out over a list and join; a condition may skip a step. No loops and no arbitrary code |
| Failure policy | Per step: retry, skip, or stop the run; a run-level notification on failure |
| Versioning | Editing creates a new version. A run records the version it executed, and a running workflow finishes on the version it started with |
| Run record | Start, trigger, each step's job, outputs, outcome. Retry resumes from the failed step |

Steps are restricted to service operations on purpose. A workflow can then be validated before
it runs — every step's parameters against its contract and every step's permission against the
workflow's owner — and it can do nothing that a user or agent with the same permissions could not
do by hand.

**The scheduler** is a role held by one worker at a time through a database advisory lock. It
turns due schedules into workflow runs. A missed schedule (the laptop was asleep) is handled by a
per-workflow policy: run once on wake, or skip.

**Permissions and approval.** A workflow runs as its owner principal with a permission ceiling
set when it is enabled; it cannot hold more than its owner. A workflow is *consequential* if any
step requires the Operate or Trade level or sends data to an external service. Enabling a
consequential workflow — or a new version of one — requires validation and the user's approval,
whoever drafted it (MER-AI-005).

### The specification's example as a workflow

"Weekly Analyst Upgrade Intelligence" (specification section 24) becomes:

| # | Step (service operation) | Level |
|---|---|---|
| 1 | `data.start_data_acquisition` — the approved analyst-event plan, for the past week | Operate |
| 2 | `market.search_analyst_events` — upgrades with an upward EPS revision inside ten sessions | Read |
| 3 | `research.run_event_study` — historical analogues of each candidate group | Analyze |
| 4 | `predictions.evaluate_security` — the active model versions for each candidate | Analyze |
| 5 | `research.compare_signal_groups` — ranking by explicit criteria stored in the workflow | Analyze |
| 6 | `research.generate_research_report` — deterministic tables, then an AI-written interpretation that cites them | Analyze |
| 7 | `automation.notify` (available to workflows; not exposed as a tool) — dashboard and the configured channel | Operate |

Step 6 is the only one that calls a model, and it receives the numbers as structured input; it
cannot change them. If no model is available the report is produced without the narrative
(MER-ARCH-005).

### Event-driven research (specification section 23)

The ten-step example maps onto the same parts: the ingestion transaction records and validates
the events (steps 1–2) and emits `analyst.upgrade.detected`; a workflow triggered by that event,
with a filter for "two or more upgrades and a rising EPS consensus", runs the correlation,
analogue, prediction, context and strategy-criteria steps as jobs (3–8), produces the report (9)
and notifies (10). Every numeric statement in the report is a field of an experiment or
prediction record.

## 7.4 Notifications

A notification is a service operation with channel adapters. The first channel is the in-app
inbox, which needs no external service. E-mail or a messaging webhook are adapters added on
request; each is an outbound data flow and is therefore subject to the data-sharing policy of
[5.5](05-ai-architecture.md).

## 7.5 Phasing

| Phase | Delivered |
|---|---|
| 0.5 | Job table, worker, heartbeat and recovery, outbox and dispatcher, in-app notifications |
| 1 | Acquisition jobs with retry policies; data-quality and provider events |
| 2 | Research jobs; experiment events |
| 4 | Workflow definitions, scheduler, event triggers, the workflow builder screen, AI-drafted workflows with approval |
| 5–6 | Trading events on the durable path with audit |
