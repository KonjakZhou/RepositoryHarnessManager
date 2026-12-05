# Repository working contract

This repository uses a local engineering contract. Start with [docs/index.md](docs/index.md); read only the documents relevant to the current task.

- Project identity and the module registry: [.harness/project.json](.harness/project.json).
- Product intent: [docs/product/brief.md](docs/product/brief.md).
- Architecture and decisions: [docs/architecture/overview.md](docs/architecture/overview.md).
- Development and verification commands: [docs/operations/development.md](docs/operations/development.md).
- Unfinished tasks and handoffs: [.harness/tasks/](.harness/tasks/).

Before changing code, inspect existing behavior and the affected module's boundaries. Record architectural proposals as proposals until a human confirms them. Preserve user files and review generated changes before applying them. Run the relevant verification commands and report what ran, what failed, and what remains unverified.

Use the focused workflows in `.agents/skills/` when a task needs them; do not load every skill for routine work. Update the module registry and architecture documents when approved boundaries change. Keep `docs/architecture/modules.md` as a derived index of the registry, not a second source of truth.
