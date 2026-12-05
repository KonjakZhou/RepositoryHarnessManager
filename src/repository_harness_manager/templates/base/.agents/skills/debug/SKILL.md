---
name: debug
description: Reproduce, isolate, fix, and verify a repository defect.
---

# Debug

1. Capture the observed failure, expected behavior, environment, and a minimal reproduction.
2. Inspect logs and the code path; identify the failing boundary and test a concrete hypothesis.
3. Add a focused regression check when it proves the fault and fix.
4. Apply the smallest cause-level fix; avoid unrelated cleanup.
5. Re-run the reproduction and relevant checks. Report evidence, remaining uncertainty, and any temporary workaround.
