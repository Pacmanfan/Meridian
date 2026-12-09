# Request: The user ran: meridian keys set sec; meridian terms accept sec; meridian sec pul

**Request ID:** REQ-CHAT-20261209-005
**Source:** chat
**Type:** BUG
**Priority:** NORMAL
**Created:** 2026-12-09T13:35:16-05:00
**Status:** completed
**Attachments:** - none

## Original User Statement

> The user ran: meridian keys set sec; meridian terms accept sec; meridian sec pull AAPL MSFT -> status succeeded, requests 8, companies 2, filings_received 6851, filings_added 6851, facts_received 58662, facts_added 58662, issues []

## Classification

- Type: BUG (final; validated by `scripts/request_classification.py`, REQ-DEVOPS-045)
- Priority: NORMAL
- Source: chat
- classification:
  - proposed_type: BUG (override)
  - final_type: BUG
  - heuristic_type: INVESTIGATION (confidence low)
  - validation: PASS
  - classifier_reason: override BUG accepted (text alone suggests INVESTIGATION: no classifiable statement; recorded for investigation)

## Inferred Intent (agent interpretation — not user statement)

Intent: investigate bug, identify root cause, implement correct behavior per requirement, add regression test.
Conversational context: Follow-up of REQ-CHAT-20261209-004. The user ran the first live SEC pull (AAPL, MSFT: 8 requests, 6,851 filings, 58,662 facts, all with published acceptance times). Checking the stored filings showed 55 of 6,851 accepted after 22:00 US Eastern of their filing date (paper filings, SEC notices, three Form 4s; none XBRL), so the requirement/ADR/README claim that the estimated availability is never too early is incorrect. Record the live verification, correct the claim, mark A-4 decided.

## Observed / Unknown

- Observed: see original statement above.
- Unknown: exact scope — agent to derive
- Follow-ups will be appended under ## Follow-up Context

## Follow-up Context

Follow-up of REQ-CHAT-20261209-004. The user ran the first live SEC pull (AAPL, MSFT: 8 requests, 6,851 filings, 58,662 facts, all with published acceptance times). Checking the stored filings showed 55 of 6,851 accepted after 22:00 US Eastern of their filing date (paper filings, SEC notices, three Form 4s; none XBRL), so the requirement/ADR/README claim that the estimated availability is never too early is incorrect. Record the live verification, correct the claim, mark A-4 decided.

## Processing Notes

- This is the canonical persistent request artifact. Conversation history is contextual evidence; this file is authoritative.
- After intake, workflow is `requests/inbox -> processing -> intent -> requirement -> work -> implementation -> test -> verification -> documentation -> complete` per `docs/process/state-model.md` and `docs/process/autonomous-operating-model.md`.
- Next: agent claims via `scripts/claim.py`, then `scripts/preflight.py`, then requirement/work linkage.

## Traceability

- Intent: pending (created from this request)
- Requirement: pending
- Work: WORK-000007
- Evidence: pending
