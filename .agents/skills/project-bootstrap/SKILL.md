---
name: project-bootstrap
description: Establish the product brief and propose a reviewed initial architecture for a new repository.
---

# Project bootstrap

1. Read `docs/product/brief.md` and `.harness/project.json`; inspect the repository before making assumptions.
2. Ask for missing user goals, constraints, and success criteria. Record confirmed answers in the brief; label unanswered points.
3. Propose modules with responsibility, path, dependencies, and reasons. Mark each as proposed in the registry and explain uncertainty in `docs/architecture/overview.md`.
4. Request human review of domain boundaries. Only after review, record approved status and a decision note.
5. Add verified development commands to `docs/operations/development.md`. Report remaining gaps.

Do not generate domain structure from directory names alone or overwrite existing project files.
