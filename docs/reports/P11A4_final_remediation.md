# P11-A4 — Final Corrective Remediation & Full Regression Gate

Tanggal: 2026-11-04
Workspace: `/tmp/structural-cad-p11a4`
Branch: `work-p11a4-final`
Baseline overlay: `70af821` (P10 c9d6bb2 + P11-A3 overlay)
Baseline P10: `c9d6bb2e5298ee4089abb54dc266de03dabb3b9f`

Tidak ada commit/push/merge/rebase. Repository host tidak diakses.

## Temuan audit yang diperbaiki

### A1 — `apply_inverse` terlalu longgar

**Masalah:** Hanya menolak `level==error` dan `code=="SCHEMA"`. Error semantik
(`REF_MISSING`, `SHAPE_NOT_ALLOWED`, `ARR_BAD`, dll.) diterima saat restore snapshot.

**Perbaikan:** Semua issue dengan `level == "error"` menolak restore.

```python
errors = [i for i in issues if getattr(i, "level", "error") == "error"]
if errors:
    raise ValueError(...)
```

**Test:**
- `test_a1_inverse_rejects_semantic_errors_not_only_schema` — snapshot dengan
  `REF_MISSING` ditolak.
- Test undo yang sebelumnya memakai before-state tidak valid disesuaikan agar
  before-state tetap lolos `validate_document` (konversi semua R20→RING sebelum
  menghapus shape R20).

## File berubah

| File | Perubahan |
|------|-----------|
| `src/scad/rebar_ops.py` | `apply_inverse` tolak semua error-level |
| `tests/core/test_p11a2_targeted.py` | Test penolakan REF_MISSING |
| `tests/core/test_p11a_remediation.py` | Before-state undo tetap valid |
| `docs/reports/P11A4_final_remediation.md` | Laporan ini |

Tidak ada perubahan engine, schema, UI, CI, contoh P10.

## Perbaikan A1–A5 yang dipertahankan

- A3 scanner field-limited + semantik `d_of`/`shape_param`/`zone_length`
- A4 pile cap edit-only, no false geometry
- A5 R87/RING numerik vs formula engine

## Hasil regression gate (aktual)

```text
compileall                         → exit 0
pytest                             → 366 passed, 1 skipped, 5 subtests passed
tools/check_examples.py            → SEMUA LOLOS
node --check app.js                → exit 0
TS commands tests                  → 28 passed
git diff --check                   → bersih
```

Skip: CadQuery tidak tersedia.

## Status A1–A5

| Area | Status |
|------|--------|
| A1 apply_inverse full error rejection | **Lulus** |
| A2 no false geometry | **Lulus** |
| A3 dependency scanner | **Lulus** |
| A4 pile cap policy | **Lulus** |
| A5 engine R87/RING | **Lulus** |
| P10 regression | **Lulus** (366 passed, 1 skipped) |
| CadQuery full | **Belum teruji** |

## Risiko tersisa

- Snapshot inverse serial.
- CadQuery full path tidak diuji di environment ini.
- Engine P10 tidak diubah.

## Git status

```text
70af821 baseline P10 c9d6bb2 + P11-A3 overlay

 M src/scad/rebar_ops.py
 M tests/core/test_p11a2_targeted.py
 M tests/core/test_p11a_remediation.py
?? docs/reports/P11A4_final_remediation.md
```
