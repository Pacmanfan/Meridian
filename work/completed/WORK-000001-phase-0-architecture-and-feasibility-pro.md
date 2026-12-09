# WORK-000001: Phase 0 architecture and feasibility proposal

**Status:** completed
**Type:** feature
**Request:** requests/processing/2026-12-08-the-first-task-is-to-produce-a-req-chat-20261208-001.md
**Requirements:** MER-GOV-001, MER-GOV-003, MER-GOV-004
**Evidence:** VER-000001
**Test-Run:** 20261208T231245-3902907

## Scope

Phase 0 of the master specification (`docs/requirements/project-specification.md`, section 45):
a detailed architecture and feasibility proposal with the 27 required items, backed by provider,
licensing, broker and AI-integration research. Documentation and an executable schema only.

Out of scope by the specification's own rule for Phase 0: application code, data acquisition,
opening accounts, spending money, live trading. No ADR is recorded: the proposal's decisions are
listed in the decision register (`docs/architecture/11-risks-and-decisions.md`) and become ADRs
when the user accepts them.

## Implementation

Requirements baseline:

- `docs/requirements/project-specification.md` — the master specification, verbatim, as the
  source the requirements were derived from.
- `docs/requirements/platform.md` — the normative requirements MER-GOV, MER-ARCH, MER-DATA,
  MER-RES, MER-AI, MER-SEC and MER-TRADE, each traced to its specification section.
- `docs/requirements/requirements.txt` — manifest row `meridian-platform`.

Proposal (`docs/architecture/`, status PROPOSED):

- `00-index.md` — index, one-page summary, map of the 27 required items and of the Phase 0
  deliverables, statement of what was and was not verified.
- `01-architecture-overview.md` — executive summary, stack, component and data-flow diagrams,
  processes, repository layout (items 1–4, 23).
- `02-data-architecture.md` — stores, time model, event model, security master, corporate
  actions, storage estimates, protection, licence purge (items 5–8, 13).
- `03-data-providers.md` — market and analyst data comparisons, licensing and retention
  assessment, recommended combination and cost, limits, pilot, unverified items (items 9–12).
- `04-research-engine.md` — event studies, safeguards against false discovery, prediction,
  backtesting, strategy lifecycle.
- `05-ai-architecture.md` — AI Gateway, local models, data-sharing policy, agents, prompt
  injection, grounding, research memory (item 14).
- `06-interfaces.md` — operation and tool catalogue, the MCP server, long-running operations,
  REST API, Python SDK (items 15–17).
- `07-automation-and-events.md` — jobs, outbox events, workflows (item 18).
- `08-trading-and-risk.md` — broker comparison and adapter contract, order management, approval,
  risk controls, permissions, secrets, ledger, paper trading (items 19–21).
- `09-web-application.md` — shell, navigation, contextual navigation and AI (item 22).
- `10-roadmap-and-testing.md` — phases with entry conditions and exit demonstrations, testing
  strategy (items 24–25).
- `11-risks-and-decisions.md` — risks R-01..R-23, decision register D-01..D-24 with the ones
  that need the user's approval, open questions (items 26–27).
- `schema/initial-schema.sql` — executable PostgreSQL DDL for Phases 0.5 to 2 (item 6).
- `schema/schema-smoke-test.sql` — ten checks of the schema's central rules.

Research (six threads, 2026-12-08): market data providers, institutional analyst data, retail
analyst data APIs, licensing terms, broker APIs, AI integration stack. Notes and the synthesized
report are copied into the evidence record.

## Tests

- Schema validation: `initial-schema.sql` followed by `schema-smoke-test.sql` applied with
  `psql -v ON_ERROR_STOP=1` to an empty PostgreSQL 18.7 in a throwaway container without
  network. Result: schema exit 0, 41 tables and 151 partitions created, all 10 smoke checks
  passed, container removed. Output and file hashes are in the evidence record.
- Repository checks: the `scripts/run_tests.py --tier t2` run linked as **Test-Run:** (the four
  t0 jobs: structure, drift, documentation integrity, invariants). The project has no build
  system and no application test suites configured at this stage, so no other suite applies.
- Development-control system self-tests (`python3 -m unittest discover -s scripts/tests`,
  378 tests). The first run on this request's tree had 14 failures in the worker tests; the
  cause was this request's first draft of `docs/architecture/README.md` (see Regression impact),
  confirmed by the same 35 tests passing on a clean checkout of the baseline commit. After the
  fix: 372 passed, 5 skipped, 1 error — `test_agent_coordination` event-stream test, a read
  timeout under full-suite load, which passed 3 of 3 when run alone and exercises nothing this
  request touches: classified FLAKY. Output in `evidence/VER-000001/framework-selftest-output.txt`.
- Cross-reference check of the proposal: every section reference between the documents resolves
  to an existing heading and every cited decision id is defined in the register.

Limits of this verification, stated plainly: provider coverage, prices and licence terms were
read from published pages and terms and were never exercised with real data; storage and cost
figures are arithmetic; performance was never measured. The items that could not be confirmed
from a primary source are listed in `docs/architecture/03-data-providers.md` section 3.9.

## Regression impact and documentation

- No code or process file is changed. `docs/requirements/requirements.txt` and `work/work.txt`
  gain one row each through the tools.
- `docs/architecture/README.md` is deliberately left as installed: the development-control
  system copies it into every project it initializes, and a first draft that replaced it with
  the Meridian index made 14 of the system's own worker tests fail (their throwaway projects
  inherited links to files they do not have). The index is `docs/architecture/00-index.md`.
- The protected files (`AGENTS.md`, `devsys.json`, the process documents) are untouched. Their
  project-specific sections still hold template placeholders; filling them is decision D-21
  and needs a process-change request.
- Documentation updated: the architecture directory and the requirements listed above.
- Follow-up that depends on the user: review of the proposal and the decisions marked as
  needing approval in the register (first D-01, D-03, D-08).

## Traceability

REQ-CHAT-20261208-001 -> MER-GOV-001, MER-GOV-003, MER-GOV-004 -> WORK-000001 -> VER-000001

## Transitions

- 2026-12-09T03:43:38.394263+00:00 created in active by agent-dev-20261208223941-320244
- 2026-12-09T04:33:41.912956+00:00 active -> completed by agent-dev-20261208223941-320244
