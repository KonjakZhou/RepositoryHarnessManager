---
name: maintain
description: Reconcile repository facts, registry, documents, and verification without silent overwrites.
---

# Maintain

1. Read the registry, architecture docs, task state, and current repository status.
2. Compare actual paths and dependencies with recorded facts. Classify each difference as confirmed, inferred, or unknown.
3. Propose targeted corrections and show their impact. Obtain review before changing approved architecture or user-owned text.
4. Apply reviewed changes safely; keep `docs/architecture/modules.md` derived from the registry.
5. Run verification and write a report under `.harness/reports/` when a durable record is useful.
