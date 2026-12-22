# RepositoryHarnessManager

Canonical workspace: /Users/bwmac0/Documents/code/github/RepositoryHarnessManager

- Keep project code, documents, local memory, examples, and build artifacts under this directory.
- Read MEMORY.md for project context and decisions.
- Use the named Conda environment RHM at /Users/bwmac0/.conda/envs/RHM; activate it with conda activate RHM from any directory. Never modify Conda base or create a Python venv.
- Product and CLI: RepositoryHarnessManager; short CLI alias: RHM. Python package: repository_harness_manager.
- Treat sources/ as read-only reference material. Preserve existing user work and the independent examples/field-notes Git history.
- Run the relevant tests after code changes. Never describe unrun CI or cross-platform checks as passed.

- Before local Python work, inspect `conda env list` and reuse a suitable named environment. Keep Python version, runtime/build/test requirements, environment.yml, requirements files, and README instructions consistent.

## Maintain this repository's guidance

Start with [the repository guide](docs/index.md) and use the relevant workflows in `.agents/skills/`. Review the code diff before handing off or opening a PR. Include related documentation and registry changes in the same PR.

- Update the README or relevant docs when user-facing behavior, public APIs, CLI commands, configuration, or defaults change. Update [development instructions](docs/operations/development.md) when setup, build, or verification commands change. Update this file when the rules agents follow change.
- Update [the module registry](.harness/project.json) when modules are added, removed, moved, or renamed, or when their responsibilities or dependencies change. Update the [architecture docs](docs/architecture/overview.md) when documented boundaries or decisions change. Keep proposed changes separate from reviewed boundaries.
- Internal fixes and refactors need no documentation or registry edits when existing guidance remains accurate.
- After changing the registry, review `RHM sync . --dry-run` and run `RHM sync . --yes` to regenerate [the module index](docs/architecture/modules.md). Resolve conflicts deliberately and keep the index generated.
- Before handing off or opening a PR that changes code, configuration, or repository guidance, run relevant tests and `RHM doctor . --json` after any sync. Use the current checkout's CLI for verification. Report warnings and errors, and describe guidance updates or why none were needed.
