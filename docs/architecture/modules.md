# Module index

Derived from `.harness/project.json`. Edit the registry before updating this index.

| ID | Path | Responsibility | Status | Dependencies |
| --- | --- | --- | --- | --- |
| adapters | src/repository_harness_manager/adapters | Inspect stack signals and collect static module dependency evidence. | approved | — |
| cli | src/repository_harness_manager/cli.py | Parse arguments, manage confirmation, and dispatch CLI workflows. | approved | core, templates, workflows |
| core | src/repository_harness_manager/core | Validate configuration and provide Git, filesystem, reporting, and transaction primitives. | approved | — |
| templates | src/repository_harness_manager/templates | Render bundled guidance and managed file records. | approved | core |
| workflows | src/repository_harness_manager/workflows | Plan setup and synchronization, inspect health, and recover task context. | approved | adapters, core, templates |
