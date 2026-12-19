# Architecture overview

RepositoryHarnessManager is a Python CLI with a layered implementation. The `RHM` and `RepositoryHarnessManager` console scripts and the Python module entry point all call `cli.main`.

The CLI parses arguments, handles user interaction, and dispatches to workflows. Workflows coordinate setup, health checks, synchronization, and task recovery. Stack inspection and static dependency scanning live in adapters. The template package renders bundled repository files. The core supplies the filesystem, Git, configuration, reporting, and transaction primitives used by the higher layers.

The [module registry](../../.harness/project.json) records the current module paths and direct dependencies. Its [generated index](modules.md) is refreshed with `RHM sync`. See [boundaries.md](boundaries.md) for the rules governing changes to those relationships.
