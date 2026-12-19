# Development and verification

Use the named `RHM` Conda environment for local development. Check `conda env list` first. See the [installation instructions](../../README.md#安装与运行) for environment setup and package versions.

From the repository root, use the source checkout for checks:

```sh
conda activate RHM
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m repository_harness_manager doctor . --json
PYTHONPATH=src python -m repository_harness_manager sync . --dry-run --json
```

CI installs the package and runs the harness checks on Python 3.11, 3.12, and 3.13. Health errors fail the check. Read reported warnings during review. The index check requires the dry run to report `unchanged`. If it reports planned changes, review and apply the sync locally, then include the generated index and updated manifest in the same PR.
