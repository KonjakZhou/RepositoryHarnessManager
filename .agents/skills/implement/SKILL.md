---
name: implement
description: Implement a feature within reviewed module boundaries and verify its behavior.
---

# Implement

1. Read the relevant product goal, module record, boundary notes, and development commands.
2. Inspect current behavior and user changes. Define the expected behavior and tests that would distinguish success from failure.
3. Make the smallest coherent change in the owning module. If a boundary must change, use `architecture-design` first.
4. Run relevant checks, inspect the diff, and update docs only where behavior or approved architecture changed.
5. Report changed files, checks and results, unresolved risks, and follow-up work.
