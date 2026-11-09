# P11-A2 — Targeted Correction untuk P11-A

Tanggal: 2026-11-04
Workspace remediasi: `/tmp/structural-cad-p11a2`
Branch workspace: `work-p11a2-targeted`
Baseline overlay commit: `bd939a7` (P10 c9d6bb2 + P11-A corrective overlay)
Repository utama: tidak disentuh (path host tidak tersedia di sandbox; tidak ada akses/modifikasi).

Tidak ada commit, merge, cherry-pick, rebase, atau push setelah baseline workspace.

## Perubahan implementasi

### `src/scad/rebar_ops.py`

1. **A3 — Semantik fungsi expression**
   - `_REBAR_REF_FUNCS = {d_of, shape_param}` — hanya fungsi yang argumen pertama = ID rebar.
   - `zone_length(...)` secara eksplisit diabaikan (argumen pertama = ID zona).
   - Argumen ketiga `shape_param` (zone_id) tidak pernah dianggap ID rebar.

2. **A3 — Field terbatas sesuai schema**
   - `_iter_expression_fields` hanya menelusuri:
     - `position.offset`, `position.gap`
     - `extent.extend_start`, `extent.extend_end`
     - `arrangement.spacing`, `arrangement.range.from/to`
     - `shape_params.*` dan `shape_params.*.by_zone.*`
   - `notes`, mark, label, teks bebas tidak ditelusuri.
   - Traversal hanya `definition.rebars` (didokumentasikan; tidak mengklaim seluruh root).

3. **A1 — `apply_inverse` diperkuat**
   - Validasi struktur inverse: harus dict, `op` ∈ {undo_add, undo_update, undo_delete, redo}, `document` dict.
   - Snapshot harus lolos `_parts` (dokumen element penuh).
   - `validate_document`: error `SCHEMA` menolak restore; REF_MISSING semantik tidak menolak restore snapshot pra-operasi.
   - Input tidak dimutasi.

### Plugin / engine

Tidak diubah di P11-A2 (Issue import dan policy tetap dari P11-A corrective).

## Test baru

File: `tests/core/test_p11a2_targeted.py`

| Test | Cakupan |
|------|---------|
| test_a3_d_of_blocks_delete | d_of memblokir hapus |
| test_a3_shape_param_blocks_delete | shape_param memblokir hapus |
| test_a3_shape_param_zone_arg_is_not_rebar_ref | zone arg bukan rebar |
| test_a3_zone_length_is_not_rebar_ref | zone_length diabaikan |
| test_a3_zone_id_same_as_rebar_id_no_false_positive | tidak false positive |
| test_a3_notes_with_rebar_id_not_dependency | notes diabaikan |
| test_a3_notes_with_expression_like_text_not_dependency | teks mirip expr di notes |
| test_a3_multiple_real_refs_all_reported | multi-ref dilaporkan |
| test_a3_direct_position_bar_ref | position.ref=bar |
| test_a3_malformed_expression_not_silently_fixed | malformed tidak diperbaiki |
| test_a3_delete_rejected_does_not_mutate_input | immutability |
| test_a1_inverse_malformed_structure | inverse malformed / op unknown |
| test_a1_inverse_invalid_snapshot_rejected | snapshot schema invalid |
| test_a1_inverse_restores_missing_vs_none_and_order | missing≠None, order |
| test_a1_inverse_does_not_mutate_inputs | immutability |
| test_a4_pile_cap_edit_allowed_add_delete_denied | edit-only D7 |
| test_a4_pile_cap_edit_same_shape_succeeds | property edit |

File: `tests/engine/test_engine_audit_regressions.py` (tambahan)

| Test | Cakupan |
|------|---------|
| test_a5_r87_scalar_pitch_placement_and_recap | R87 pitch scalar + engine |
| test_a5_r87_by_zone_pitch_placement_and_recap | R87 by_zone dari contoh P1 |
| test_a5_ring_with_lap_placement_and_recap | RING + lap + engine |

## Test lama yang dipertahankan

- Seluruh `tests/core/test_p11a_remediation.py` (A1–A5 P11-A + corrective).
- Seluruh suite P10 regression (engine, UI harness, dll.).

## Hasil verifikasi aktual

```text
python3 -m compileall -q src tests
→ exit 0

PYTHONPATH=src python3 -m pytest --tb=no
→ 365 passed, 1 skipped, 5 subtests passed in 65.02s
→ exit 0

PYTHONPATH=src python3 tools/check_examples.py
→ SEMUA LOLOS

node --check src/scad_ui/static/app.js
→ exit 0

node --experimental-strip-types --no-warnings --test web/src/commands/*.test.ts
→ 28 passed, 0 failed

git diff --check
→ bersih (exit 0)
```

Skip: 1 (CadQuery tidak tersedia di environment).

## Bagian yang tidak dapat diuji

- Jalur CadQuery penuh (dependency tidak terpasang).
- Repository host `/home/yoesroes/Sipil/Drafting_project/Structural_cad` tidak tersedia di sandbox; dibuktikan tidak diakses.

## Risiko tersisa

- Snapshot inverse tetap serial; parallel/independent edits tidak dilestarikan.
- `apply_inverse` menolak hanya error SCHEMA pada snapshot; REF_MISSING historis diizinkan agar undo tetap simetris.
- Pile cap tetap tanpa generic placement definition (by design D7 / A2).
- Geometry engine / builder P10 tidak diubah; bug engine bila ada diluar lingkup.

## Status Git workspace

```text
git log --oneline -1
bd939a7 baseline P10 c9d6bb2 + P11-A corrective overlay

git status --short
 M src/scad/rebar_ops.py
 M tests/engine/test_engine_audit_regressions.py
?? tests/core/test_p11a2_targeted.py
?? docs/reports/P11A2_targeted_correction.md
```

Tidak ada commit setelah baseline workspace.
