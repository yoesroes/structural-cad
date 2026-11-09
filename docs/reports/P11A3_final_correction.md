# P11-A3 — Final Targeted Correction

Tanggal: 2026-11-04
Workspace: `/tmp/structural-cad-p11a3`
Branch workspace: `work-p11a3-final`
Baseline overlay commit: `f88bf9d` (P10 c9d6bb2 + P11-A2 overlay)
Baseline P10: `c9d6bb2e5298ee4089abb54dc266de03dabb3b9f`

Tidak ada commit/push/merge/rebase setelah baseline workspace.
Repository host `/home/yoesroes/...` tidak tersedia di sandbox dan tidak diakses.

## 1. Baseline dan provenance

Sumber:
- Arsip P10: `structural-cad-P10-c9d6bb2.zip`
- Overlay patch: `structural-cad-p11a2-targeted.zip` (memuat perbaikan A1–A5 sebelumnya)

Inventaris file patch yang dipertahankan:
- `src/scad/rebar_ops.py` — scanner A3 field-limited + semantik fungsi; apply_inverse diperkuat
- `src/scad/plugins/{base,bored_pile,pile_cap}.py` — deny-by-default, policies, no false geometry
- `tests/core/test_p11a_remediation.py`, `tests/core/test_p11a2_targeted.py`
- `tests/engine/test_engine_audit_regressions.py`

## 2. File berubah di P11-A3

| File | Perubahan |
|------|-----------|
| `tests/engine/test_engine_audit_regressions.py` | Perkuat A5: assertion numerik cut length vs formula helix/ring |
| `docs/reports/P11A3_final_correction.md` | Laporan ini |

Tidak ada perubahan source di luar scope. `rebar_ops.py` dari A2 sudah memenuhi temuan audit A3 (dibuktikan di bawah).

## 3. Temuan audit sebelumnya vs status

| Temuan | Status |
|--------|--------|
| Scanner rekursif seluruh field termasuk notes | **Sudah diperbaiki di A2** — `_iter_expression_fields` hanya field schema expression |
| `zone_length` dianggap rebar | **Sudah diperbaiki** — diabaikan eksplisit |
| Notes mirip expression = dependency | **Sudah diperbaiki** — notes tidak dipindai |
| apply_inverse kurang validasi | **Sudah diperbaiki di A2** — op, struktur, SCHEMA |
| A5 hanya cek “tidak exception” | **Diperbaiki di A3** — assertion numerik formula |

## 4. Perbaikan yang dilakukan (P11-A3)

### A3 — Bukti scanner (implementasi A2 dipertahankan)

Field yang dipindai (schema P10):
- `position.offset`, `position.gap`
- `extent.extend_start`, `extent.extend_end`
- `arrangement.spacing`, `arrangement.range.from/to`
- `shape_params.*` / `by_zone.*`

Tidak dipindai: `notes`, mark, label, teks bebas, root di luar `definition.rebars`.

Semantik:
- `d_of(rebar_id)` / `shape_param(rebar_id, …)` → dependency rebar
- `zone_length(zone_id)` → **bukan** dependency rebar
- Argumen ketiga `shape_param` = zone_id → **bukan** rebar

AST parsing dipertahankan; tidak ada regex/substring.

### A5 — Assertion numerik

- R87 scalar Z0: `cut ≈ (C/B)*sqrt((π(A−d))²+B²)` toleransi 1%
- R87 by_zone B2: cut > 1000, geometry≈cut, total=count×cut
- RING: `cut ≈ π(A−d)+40d` toleransi 1%

## 5. Test baru / diperkuat dan alasan

| Test | Alasan |
|------|--------|
| A3 suite di `test_p11a2_targeted.py` (11 skenario) | Wajib audit: d_of, shape_param, zone_length, notes, multi-ref, malformed, immutability |
| A1 inverse malformed / unknown op / schema invalid | Validasi struktur inverse |
| A4 pile cap edit-only + shape not eligible | Policy D7 + no false geometry |
| A5 R87 scalar/by_zone + RING numerik | Bukti engine nyata, bukan hanya add_rebar sukses |

Test lama P10 dan P11-A/A2 **tidak dihapus atau dilemahkan**.

## 6. Hasil test aktual

```text
python3 -m compileall -q src tests
→ exit 0

PYTHONPATH=src python3 -m pytest --tb=no
→ 365 passed, 1 skipped, 5 subtests passed in 63.44s
→ exit 0

PYTHONPATH=src python3 tools/check_examples.py
→ SEMUA LOLOS

node --check src/scad_ui/static/app.js
→ exit 0

node --experimental-strip-types --no-warnings --test web/src/commands/*.test.ts
→ 28 passed, 0 failed

git diff --check
→ bersih
```

Skip: 1 — CadQuery tidak tersedia di environment.

## 7. Tidak dapat diuji

- Jalur CadQuery penuh (dependency absen).
- Repository host fisik (path tidak ada di sandbox).

## 8. Risiko tersisa

- Snapshot inverse serial; parallel edits tidak dilestarikan.
- `apply_inverse` menolak SCHEMA; REF_MISSING historis pada snapshot diizinkan agar undo simetris.
- Pile cap tanpa generic placement definition (by design).
- Engine P10 tidak diubah.

## 9. Status akhir A1–A5

| Area | Status | Keterangan |
|------|--------|------------|
| A1 inverse/snapshot | **Lulus** | Validasi op/struktur/SCHEMA; missing≠None; order; immutability |
| A2 shape defs pile cap | **Lulus** | `shape_definitions()=={}`; eligibility tetap |
| A3 dependency scanner | **Lulus** | Field-limited; semantik fungsi; notes diabaikan; test wajib 11/11 |
| A4 policy pile cap | **Lulus** | Edit-only; add/delete ditolak; shape not eligible ditolak |
| A5 engine R87/RING | **Lulus** | Placement + recap + formula numerik |
| Regresi P10 | **Lulus** | 365 passed, 1 skipped (CadQuery) |
| CadQuery full path | **Belum teruji** | Dependency tidak tersedia |

## 10. Status Git

```text
f88bf9d baseline P10 c9d6bb2 + P11-A2 overlay

git status --short
 M tests/engine/test_engine_audit_regressions.py
?? docs/reports/P11A3_final_correction.md
```

Tidak ada commit setelah baseline. Repository utama tidak berubah.
