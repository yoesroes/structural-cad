# P11-A4 — Forensic Audit, Verification & Integration Readiness

Tanggal audit: 2026-11-04
Paket sumber: structural-cad-p11a4-final.zip
Baseline: P10 c9d6bb2 · pembanding A3: structural-cad-p11a3-final.zip
Workspace verifikasi: /tmp/p11a4_verify (overlay terisolasi)

Repository host /home/yoesroes/... tidak tersedia di lingkungan audit.

## A. Inventarisasi A3 → A4

| File | A3→A4 |
|------|-------|
| src/scad/rebar_ops.py | **BERUBAH** — apply_inverse tolak semua error; + isinstance(op,str) |
| tests/core/test_p11a2_targeted.py | BERUBAH — test REF_MISSING |
| tests/core/test_p11a_remediation.py | BERUBAH — fixture before-state valid |
| tests/core/test_p11a4_adversarial_inverse.py | **BARU (audit)** — adversarial inverse |
| tests/engine/test_engine_audit_regressions.py | SAMA dengan A3 |
| plugins/* | SAMA dengan A3 |
| docs/reports/P11A4_* | BARU |

Tidak ada file A3 yang tertinggal dari paket inti.

## B. apply_inverse — bukti perbaikan

### Klaim A4 vs kode

A3:
```python
structural = [i for i in issues if level==error and code=="SCHEMA"]
```

A4 (+ patch audit):
```python
if not isinstance(op, str) or op not in supported:
    raise ValueError(...)
errors = [i for i in issues if level == "error"]
if errors:
    raise ValueError(...)
```

### Temuan audit adversarial

`op` bertipe list/dict memicu `TypeError: unhashable` pada `op not in supported`.
**Diperbaiki** dengan `isinstance(op, str)` sebelum membership check.

### Kode error yang diverifikasi ditolak

SCHEMA, REF_MISSING, SHAPE_NOT_ALLOWED/SCHEMA path, ARR_BAD, kombinasi multi-error.
Juga: inverse=None/list/str/int, op missing/int/list/dict/unknown, document missing/str/list.

## C. Scanner & plugin (regresi A3)

Diff A3↔A4 pada rebar_ops **hanya** di blok apply_inverse.
Plugins identik (diff -q clean).
Deny-by-default, bored CRUD, pile-cap edit-only, AST scanner, notes excluded — utuh.

## D. Hasil pengujian aktual

```text
compileall                         → exit 0
pytest full                        → 387 passed, 1 skipped, 5 subtests
check_examples.py                  → SEMUA LOLOS
node --check app.js                → exit 0
TS commands                        → 28 passed
```

Skip: CadQuery absen.

Adversarial inverse suite: 21 passed (termasuk parametrize malformed).

## E. Kesiapan integrasi

| Kriteria | Status |
|----------|--------|
| Defect SCHEMA-only A3 | **TERTUTUP** |
| Type-safe op check | **TERTUTUP** (temuan audit) |
| Scanner A3 utuh | **YA** |
| Plugin policy utuh | **YA** |
| Engine tests A5 | **YA** |
| Regresi P10 | **LULUS** |
| CadQuery full | Belum teruji |

**Rekomendasi: LAYAK INTEGRASI** ke work-p9-p10 sebagai overlay atomik:
rebar_ops.py + plugins/{base,bored_pile,pile_cap}.py + tests terkait.

Jangan integrasikan A3 standalone.

## F. Residual risk

- Import privat `_STRING_ARG_FUNCS` dari expr (rapuh refactor).
- Snapshot serial only.
- CadQuery path tidak diuji di environment ini.
