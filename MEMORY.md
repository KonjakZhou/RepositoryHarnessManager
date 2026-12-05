# Project memory

Updated 2026-11-29 (Asia/Shanghai).

The user chose /Users/bwmac0/Documents/code/github/RepositoryHarnessManager as the authoritative project home. All future project work and local context belong here. Product/CLI: RepositoryHarnessManager, alias RHM; Python package repository_harness_manager.

Phases 1–5 are implemented: argparse CLI, config/filesystem/Git/reporting/transactions, Codex template, init/adopt, doctor/sync/status/resume, Generic/Python/Node/mixed detection and conservative static dependency checks. Phase 6 still requires broader real-world, platform/version validation and release preparation.

Before migration, 23 project tests passed on Python 3.13.5 and wheel installation was verified. Do not assume this proves Python 3.11/3.12 or remote CI results.

Use Conda only; do not alter base. The local Conda environment was originally cloned offline because downloads were unavailable.

examples/field-notes is an independent Git repository with initial commit dc2dcc9, a working note CLI, three tests, and a proposed (not user-approved) architecture.

The previous workspace was an app-managed ChatGPT project mirror. Conversation history remains in the app; this document carries durable project decisions, not a full transcript.

Migration verification: 23 project tests and 3 example tests passed in the new Conda environment. Both RepositoryHarnessManager and RHM entry points passed; the installed wheel loads resources from the new directory. Example Git status is clean; doctor reports zero findings. Old development files and environment were removed after verification.

2026-11-25 environment correction: use the registered named Conda environment RHM at /Users/bwmac0/.conda/envs/RHM. Do not create per-directory Python environments. Project files and memory stay in the canonical repository, but Conda manages the environment in its standard user envs directory. The earlier prefix environment was omitted from conda env list because registration had been disabled.

Global user preference (2026-11-25): manage Python with Conda; inspect existing local environments before choosing or creating one; explicitly document each project’s dependencies and requirements. Global local-agent instructions are in ~/.codex/AGENTS.md.

2026-11-29 repository setup: initialize the canonical project root as a local Git repository on main. The root .gitignore excludes Python caches, build outputs, local settings, and examples/field-notes/, which remains an independent repository rather than a submodule. Bundled .agents/ and .harness/ template files must remain eligible for version control. No initial commit or remote setup is included in this step.
