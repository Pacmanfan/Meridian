# 5. AI Architecture

**Status:** PROPOSED — awaiting user review (REQ-CHAT-20261208-001, WORK-000001)
**Covers specification section 45 item:** 14 (AI Gateway architecture); specification Part V (sections 14–17) and sections 34, 38
**Requirements:** MER-AI-001..005, MER-ARCH-005, MER-RES-011, MER-DATA-009 ([platform.md](../requirements/platform.md))

Facts about products, protocol revisions and incidents in this document were read from primary
sources on 2026-12-08; the research notes are kept with the evidence for this work.

## 5.1 Position of AI in the system

The specification's central principle is that AI is at the heart of Meridian while the financial
engine stays deterministic and independently authoritative. The architecture expresses that as
three rules:

1. **An AI agent is a principal, not a privileged component.** It authenticates as itself, holds
   explicit permission levels, and reaches the platform only through application-service
   operations — the same ones the web application and the REST API call. There is no internal
   interface that bypasses permission checks or audit.
2. **Models interpret; services compute.** Every number originates in a service result with a
   record identifier. A model may select, compare and explain those results. It never produces a
   figure that enters a record, a prediction or an order.
3. **Nothing deterministic depends on a model.** Acquisition, research, prediction, risk checks
   and order handling import nothing from the `ai` package, and an architecture rule enforces it
   ([1.8](01-architecture-overview.md)). With every model unreachable, the platform loses
   narrative and conversation and nothing else (MER-ARCH-005).

```mermaid
flowchart TB
  subgraph EXTERNAL["External AI clients"]
    XC["Desktop assistants, coding agents, custom clients"]
  end
  subgraph INTERNAL["Inside Meridian"]
    UI["Assistant panel and AI Workspace"]
    RUN["Agent runner: bounded tool loop"]
    CTX["Context builder: labels every item by source and data class"]
    POL["Data-sharing policy"]
    GW["AI Gateway"]
    MEM["Research memory: structured records"]
  end
  CAT["Tool catalogue = application-service operations"]
  SVC["Application services: permission check, audit, computation"]
  LM["Local model server"]
  HM["Hosted model APIs"]

  XC -->|"MCP"| CAT
  UI --> RUN
  RUN --> CTX --> POL --> GW
  GW --> LM
  GW --> HM
  RUN -->|"tool calls as the agent's principal"| CAT
  CAT --> SVC
  SVC --> MEM
```

Two paths exist and they meet at the tool catalogue. An **external** client brings its own model
and uses Meridian's tools over MCP; Meridian never sees its prompts. An **internal** agent uses a
model through the AI Gateway. Both are subject to the same server-side checks.

## 5.2 AI Gateway

The gateway is a small internal library with one interface and several adapters.

| Responsibility | Design |
|---|---|
| Interface | One call: messages, optional tool definitions, optional output schema, streaming or not. Returns text, tool calls or a schema-validated object, plus token usage |
| Model registry | A record per endpoint: adapter type, address, credential reference, context window, whether it supports tool calling, forced tool choice and schema-constrained output, whether it is local or hosted, and its data-sharing class |
| Routing | A table from task class (for example `classify`, `summarize`, `research`, `report`, `agent`) to an ordered list of endpoints. The user edits it in the AI Workspace; nothing in code names a model |
| Fall-back | If an endpoint is down, slow or over budget, the next one on the route is tried — but only if the data-sharing policy allows that endpoint for this request |
| Capability checks | A task that needs schema-constrained output is not routed to an endpoint that cannot do it; the gateway does not paper over missing capabilities |
| Usage and cost | Every call is logged with principal, task, model, tokens, latency and, for hosted models, cost from a price table the user maintains. Budgets per agent and per day stop runaway loops |
| Availability | Health probes and a circuit breaker per endpoint, shown in the System screen |
| Logging | Requests and responses are stored locally with a retention setting, because they are part of the audit of what an agent was told |
| Statelessness | Only stateless calls are used. Vendor-side stored conversations, file stores and hosted tools are not used, because they are how an application leaves a no-retention arrangement |

## 5.3 Adapters: build a thin layer, do not adopt a gateway product

| Option | Assessment |
|---|---|
| **Thin in-house adapters — recommended** | One adapter for the widely implemented chat-completions wire format reaches every local model server and most hosted services. One or two more for other hosted formats are added only when the user wants a model that needs them. A few hundred lines, no extra dependency |
| General gateway library | The most complete option, but its dependency set is heavy, and it suffered **two supply-chain compromises in 2026** — malicious package releases in March and again in October, the second also reaching its official container images and targeting stored provider keys. For a component that holds every model credential, that record weighs heavily against it |
| Typed agent framework | A lighter, well-typed abstraction with many providers and fall-back. It has no spend ledger and brings its own agent model. A reasonable later substitute for the adapters if maintaining them becomes a burden |

The differences between hosted formats are real — message structure, how tool results are
returned, where an output schema goes, streaming events — but they sit entirely inside adapters.
Tool definitions are JSON Schema everywhere, so the tool catalogue is shared unchanged.

## 5.4 Models on this workstation

| Fact | Consequence |
|---|---|
| The GPU has 8 GiB of memory | Small open-weight models (roughly 8–9 billion parameters at 4-bit quantization, 5–7 GB) fit entirely on the GPU. That class suits classification, extraction and short summaries |
| System memory is 30 GiB | Mid-size models (14 to about 30 billion parameters, 9–20 GB) run partly or wholly on the CPU. Published figures suggest around ten tokens per second for a 14-billion-parameter model on sixteen cores, which is usable for scheduled work and slow for conversation. These figures come from secondary sources and must be measured here |
| A local model server appears to be running already | It can be registered as the first endpoint. The research notes two limits of that server family to configure around: the default context window is small on machines with under 24 GiB of GPU memory — far below what a tool-using agent needs — and forced tool choice is not supported |

The practical outcome is the routing the specification describes: a small local model for routine
classification, and a more capable model — hosted, or local and slow — for complex research.
Whether hosted models are used at all, and with which data, is the user's decision
([D-08](11-risks-and-decisions.md)).

## 5.5 Data-sharing policy

Sending data to a hosted model is an outbound disclosure. It is governed by policy at the
gateway, not by the good behaviour of a prompt.

Every item the context builder adds to a request carries a **data class** and, where relevant,
the datasets it came from:

| Data class | Local model | Hosted model, default |
|---|---|---|
| Public reference data (security names, exchange calendars) | Allowed | Allowed |
| Results Meridian computed (statistics, experiment summaries) | Allowed | Allowed only if every underlying dataset's licence permits it |
| Licensed provider data (prices, ratings, estimates, provider text) | Allowed | **Denied** until the dataset's `hosted_ai_sharing` licence right has been reviewed and recorded as permitted (MER-DATA-009) |
| Account and portfolio data | Allowed | Denied unless the user enables it per endpoint |
| Credentials and secrets | Never | Never |

The licence research found that provider terms rarely address this case in so many words
([3.5](03-data-providers.md)); where the terms are silent, the system treats the right as not
granted. That default will make hosted models noticeably less useful for data-heavy questions
until licences are clarified, and it is the correct failure direction.

On the provider side, the three large hosted services state that paid API inputs are not used for
training by default, and that some data is retained for abuse monitoring unless a no-retention
arrangement is in place, which is typically gated by approval or contract. The price table and the
retention terms of each configured endpoint are recorded with it.

## 5.6 Agents

An agent is a principal plus a **profile**:

| Profile field | Purpose |
|---|---|
| Instructions | Its role and working rules |
| Tool allow-list | The subset of the catalogue it may call |
| Permission grants | Its levels and scopes — its ceiling, whatever it is asked to do |
| Model route | Which task classes it uses |
| Budgets | Maximum steps, tokens, cost and wall time per run |
| Triggers | Manual, a schedule, or a domain event through a workflow |

The **runner** is a bounded loop: call the model, execute the tool calls it requests through the
service layer under the agent's principal, return the results, and stop at an answer or a budget.
Each step is recorded. There is no multi-agent framework and no agent-to-agent messaging
initially; the specification's roles are profiles over the same runner, introduced as their
phase needs them:

| Role | Typical levels | Phase |
|---|---|---|
| Operations Agent | Read, Operate (approved workflows only) | 1 |
| Data Intelligence Agent | Read, Analyze | 1 |
| Research Agent | Read, Analyze, Research | 2 |
| Analyst Intelligence Agent | Read, Analyze | 2–4 |
| Strategy Agent | Read, Analyze, Research, Prepare | 3 |
| Portfolio Agent | Read, Analyze, Prepare | 5 |

No agent profile holds Trade. Order submission is reachable by a human approval, or in Phase 6 by
an automated policy that the user has explicitly enabled for a named strategy
([8.5](08-trading-and-risk.md)).

## 5.7 Untrusted content and prompt injection

Filings, articles, analyst notes and provider text fields can contain instructions aimed at a
model. Published guidance, including the protocol's own documentation and independent security
research, agrees that no filter reliably detects this; the defence has to be structural
(MER-AI-003).

| Layer | Measure |
|---|---|
| Labelled channels | Context is assembled from four kinds of item that are never merged: system rules, the user's instruction, results from Meridian's services, and retrieved external content. External content is passed as quoted data with its source |
| Capability separation | A session that has read external content is *tainted*: its tool set drops every operation at the Prepare, Operate and Trade levels. A model that has just read an attacker's text has nothing dangerous to call |
| Server-side authority | Permission is checked on the server for every call. Text cannot grant a level, and no tool exists that changes an agent's own grants (MER-AI-004) |
| Out-of-band approval | Approval of a consequential action is an authenticated act by the user in the web application. It is not a tool, so a model cannot perform it or be talked into it |
| Typed results | Tools return structured fields. Free-text fields that originate with a provider are marked as such in the schema |
| No egress by tool | No tool fetches an arbitrary address or sends data to a destination chosen by the model |
| Testing | Injection fixtures run in the test tiers ([10.3](10-roadmap-and-testing.md)) |

The combination to avoid is one session holding private data, untrusted content and a way to act
or communicate outward. The taint rule and the absence of egress tools remove two of the three.

## 5.8 Numerical grounding

A report or answer is built in two parts: deterministic tables produced by services, and a
narrative produced by a model that receives those tables as structured input. Before a report is
stored or shown as a report:

1. every figure in the narrative must carry a reference to a record field;
2. a verifier compares each figure with the referenced field, within rounding;
3. a figure that does not match is removed and the mismatch is logged.

In conversation the same rule is applied at display time: an unsupported figure is shown as
unverified text, not as a value. This makes fabrication visible instead of relying on the model
to avoid it.

## 5.9 Persistent research memory

Continuity lives in structured records, not in chat transcripts (MER-RES-011):

| Record | Holds |
|---|---|
| Question, hypothesis | What was asked and proposed; a hypothesis ends as supported, rejected or inconclusive, with the reason |
| Experiment | Specification, snapshot, code version, results, caveats ([4.1](04-research-engine.md)) |
| Decision | What the user decided and on what evidence |
| Data limitation | A known weakness of a dataset, attached automatically to results that touch it |
| Note | Free text by the user or an agent, linked to the records it discusses |
| Link | A typed relation between any two records: tests, follows up, supersedes, cites |

For the specification's example — "we investigated analyst upgrades in semiconductor stocks last
month; has the evidence changed?" — an agent finds the earlier experiment by structured search
(kind, sector, signal, date), re-runs the same specification on a current snapshot as a new
experiment linked to the first, and a service computes the comparison. The model writes the
summary of that comparison.

Conversations are stored for audit and convenience, and are never the authority. Semantic search
over notes and summaries can be added with the PostgreSQL vector extension when structured search
is no longer enough; its 1.0 release appeared on the day of this research, so it would be adopted
after it has had maintenance releases.

## 5.10 Entities of the `ai` schema

Specified here; the DDL is written in Phase 0.5.

| Entity | Content |
|---|---|
| `model_endpoint` | Registry entry of 5.2, with a reference to its encrypted credential |
| `task_route` | Task class, ordered endpoints, constraints |
| `agent_profile` | Profile of 5.6, versioned; links to the agent's principal |
| `conversation`, `message` | Stored dialogue with the channel label of each item |
| `agent_run`, `agent_step` | One run and each model call or tool call in it, with outcome |
| `model_call` | Usage ledger: principal, task, endpoint, tokens, latency, cost, data classes sent |
| `price_table` | Cost per token by endpoint and date |

Tool calls made over MCP by external clients are recorded in the general audit log, since
Meridian sees the call but not the conversation around it.

## 5.11 Phasing

| Phase | Delivered |
|---|---|
| 0.5 | Gateway interface, a local and a hosted adapter, registry, routing, usage log, data-sharing check; the MCP server with read-only tools |
| 1 | Operations and data-quality tools; the first two agent profiles |
| 2 | Research tools, the assistant panel, grounding verifier, research memory records, the Research Agent |
| 3 | Strategy assistance with proposals that need approval |
| 4 | Scheduled and event-triggered agents, AI-drafted workflows |
| 5–6 | Portfolio analysis and trade *proposal* preparation; no agent submits orders |
