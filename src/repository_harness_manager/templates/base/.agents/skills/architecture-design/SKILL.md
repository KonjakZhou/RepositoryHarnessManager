---
name: architecture-design
description: Review module responsibilities, interfaces, and dependency boundaries before architecture changes.
---

# Architecture design

1. Read the product brief, registry, overview, boundaries, and relevant decision records.
2. Trace the actual code paths and dependencies for affected modules. Separate observed facts from inference.
3. Draft the smallest viable boundary change with alternatives, tradeoffs, and verification rules.
4. Ask for review of consequential choices. Record an accepted decision before changing an approved boundary.
5. Update `.harness/project.json` first, then its derived module index and human-readable rationale. Verify paths and dependencies against code.

Never copy the module registry into a second hand-maintained list.
