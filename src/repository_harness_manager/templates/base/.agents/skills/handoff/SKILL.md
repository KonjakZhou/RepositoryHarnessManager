---
name: handoff
description: Record enough verified task state for another session to resume work safely.
---

# Handoff

1. Read `.harness/state.json`, the active task record, and repository status.
2. Update the task record with goal, completed work, changed files, decisions, test commands and results, blockers, and exact next steps.
3. Set `active_task` and `last_handoff` in state only when the task record exists; use a dated UTC timestamp for the handoff.
4. On resume, re-check repository status and verification before trusting the record. Reconcile discrepancies explicitly.

Do not mark incomplete work as complete or represent proposals as accepted decisions.
