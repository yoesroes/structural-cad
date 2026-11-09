# P11-A5 — Controlled Integration Report

Date: 2026-11-04
Integration branch: `work-p11a5-integration`
Baseline: P10 c9d6bb2 (`work-p9-p10`)
Source package: `structural-cad-p11a4-verified.zip` (audit patch + adversarial tests)

Host repository `/home/yoesroes/...` was not available in the execution environment.
Integration was performed on an isolated Git workspace reconstructed from the P10 archive.

## Integrated files (atomic)

- `src/scad/rebar_ops.py` (new)
- `src/scad/plugins/base.py`
- `src/scad/plugins/bored_pile.py`
- `src/scad/plugins/pile_cap.py`
- `tests/core/test_p11a_remediation.py` (new)
- `tests/core/test_p11a2_targeted.py` (new)
- `tests/core/test_p11a4_adversarial_inverse.py` (new)
- `tests/engine/test_engine_audit_regressions.py`
- `docs/reports/P11A*.md`

## Verification gate (actual)

```
compileall                         → exit 0
pytest                             → 387 passed, 1 skipped, 5 subtests
tools/check_examples.py            → SEMUA LOLOS
node --check app.js                → exit 0
TS commands tests                  → 28 passed
git diff --check                   → clean
```

Skip: CadQuery unavailable.

## Notes

- No push / no merge to main.
- Local commit on `work-p11a5-integration` only.
- apply_inverse rejects all error-level issues; op must be str.
