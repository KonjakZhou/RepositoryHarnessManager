# Repository working contract

This repository uses a local engineering contract. Start with [docs/index.md](docs/index.md); read only the documents relevant to the current task.

- Project identity and the module registry: [.harness/project.json](.harness/project.json).
- Product intent: [docs/product/brief.md](docs/product/brief.md).
- Architecture and decisions: [docs/architecture/overview.md](docs/architecture/overview.md).
- Development and verification commands: [docs/operations/development.md](docs/operations/development.md).
- Unfinished tasks and handoffs: [.harness/tasks/](.harness/tasks/).

Before changing code, inspect existing behavior and the affected module's boundaries. Record architectural proposals as proposals until a human confirms them. Preserve user files and review generated changes before applying them. Run the relevant verification commands and report what ran, what failed, and what remains unverified.

Use the focused workflows in `.agents/skills/` when a task needs them; do not load every skill for routine work.

## Keep repository guidance current

Review the code diff before handing off or opening a pull request. Include the relevant documentation and registry updates with the code change.

- **User-facing changes:** If behavior, public APIs, CLI commands, configuration, or defaults change, update the relevant README, usage guide, or product docs. Update [development instructions](docs/operations/development.md) when setup, build, or verification commands change. Update this `AGENTS.md` when the rules agents follow change.
- **Module and architecture changes:** When a module is added, removed, renamed, moved, or changes responsibility or dependencies, update [.harness/project.json](.harness/project.json). Update the [architecture docs](docs/architecture/overview.md) when the documented boundaries or decisions change. Keep proposals marked as such until a human approves them.
- **Internal changes:** If a fix or refactor leaves documented behavior, development instructions, and module boundaries and dependencies accurate, no documentation or registry edit is needed.

From the repository root:

1. After changing the module registry, run `RHM sync . --dry-run` and review the plan. Apply the reviewed plan with `RHM sync . --yes`. Generate [the module index](docs/architecture/modules.md) through `sync` instead of editing it by hand. If the index or management records conflict, inspect the differences before choosing how to resolve them.
2. Run `RHM doctor . --json` before handing off or opening a PR that changes code, configuration, or repository guidance. Run it after `sync` when both are needed. Read the findings even when the command succeeds: it can report warnings about module paths, undeclared dependencies, and managed files.
3. Run the relevant project checks. In the handoff or PR, list the guidance and registry updates, or explain why none were needed. Report the check results and any remaining findings.
