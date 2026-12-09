# Request: The user ran: meridian keys set sec; meridian terms accept sec; meridian sec pul

**Request ID:** REQ-CHAT-20261209-006
**Source:** chat
**Type:** BUG
**Priority:** NORMAL
**Created:** 2026-12-09T13:37:07-05:00
**Status:** completed
**Attachments:** - none

## Original User Statement

> The user ran: meridian keys set sec; meridian terms accept sec; meridian sec pull AAPL MSFT (follow-up: duplicate ADR-000207 row left in the decision manifest by the commit of REQ-CHAT-20261209-005)

## Classification

- Type: BUG (final; validated by `scripts/request_classification.py`, REQ-DEVOPS-045)
- Priority: NORMAL
- Source: chat
- classification:
  - proposed_type: BUG (override)
  - final_type: BUG
  - heuristic_type: BUG (confidence medium)
  - validation: PASS
  - classifier_reason: request statement is framed as bug: duplicate
  - evidence: 'duplicate' [head]

## Inferred Intent (agent interpretation — not user statement)

Intent: investigate bug, identify root cause, implement correct behavior per requirement, add regression test.
Conversational context: Follow-up of REQ-CHAT-20261209-005: commit_request.py merged its amended ADR-000207 row in docs/decisions/decisions.txt as an added line, so HEAD b442aad holds two ADR-000207 rows (the superseded one saying 'never too early'). Remove the superseded row; the working tree already has the single amended row.

## Observed / Unknown

- Observed: see original statement above.
- Unknown: exact scope — agent to derive
- Follow-ups will be appended under ## Follow-up Context

## Follow-up Context

Follow-up of REQ-CHAT-20261209-005: commit_request.py merged its amended ADR-000207 row in docs/decisions/decisions.txt as an added line, so HEAD b442aad holds two ADR-000207 rows (the superseded one saying 'never too early'). Remove the superseded row; the working tree already has the single amended row.

## Processing Notes

- This is the canonical persistent request artifact. Conversation history is contextual evidence; this file is authoritative.
- After intake, workflow is `requests/inbox -> processing -> intent -> requirement -> work -> implementation -> test -> verification -> documentation -> complete` per `docs/process/state-model.md` and `docs/process/autonomous-operating-model.md`.
- Next: agent claims via `scripts/claim.py`, then `scripts/preflight.py`, then requirement/work linkage.

## Traceability

- Intent: pending (created from this request)
- Requirement: pending
- Work: WORK-000008
- Evidence: pending
