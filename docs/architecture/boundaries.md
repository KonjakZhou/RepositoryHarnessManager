# Boundaries and dependencies

- Keep terminal input and output in the CLI. Workflow and library callers can plan and apply changes without a terminal.
- Keep setup, diagnostics, and sync orchestration in workflows. Workflows use adapters, templates, and core primitives.
- Keep stack and import inspection read-only. Adapters inspect repository data without executing target project code.
- Keep template rendering separate from writes to the target repository. Templates produce proposed files, and workflows use core transactions to apply them.
- Keep the core independent of the CLI, workflows, adapters, and templates.

Update [the module registry](../../.harness/project.json) and regenerate the index when a reviewed boundary or direct dependency changes. The Python dependency scanner does not cover every import form, so review import changes alongside the generated checks.
