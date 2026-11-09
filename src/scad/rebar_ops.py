"""Operasi immutable generic untuk CRUD reinforcement bar.

P11-A hanya mengelola dokumen. Eligibility dan policy tetap berasal dari plugin;
geometri fisik tetap menjadi tanggung jawab validator/engine P10.

Kontrak container: hanya dokumen element penuh (kind == "element" + definition).
Bare definition tidak diterima — validate_document() memerlukan dokumen lengkap.

Kontrak undo/redo (snapshot):
- apply_inverse memulihkan snapshot dokumen lengkap yang dicatat sebelum operasi.
- Kontrak ini serial: undo mengembalikan ke keadaan tepat sebelum operasi tersebut.
- Perubahan independen yang dilakukan setelah operasi awal tidak dilestarikan
  oleh inverse snapshot; caller yang membutuhkan historis bercabang harus
  mengelola stack sendiri. Tidak diklaim aman terhadap concurrent/independent edits.
"""
from __future__ import annotations

import ast
import copy
from typing import Any

from scad.expr import _STRING_ARG_FUNCS
from scad.plugins import get_plugin
from scad.validate import validate_document

# Hanya fungsi expression yang argumen string pertamanya adalah ID rebar.
_REBAR_REF_FUNCS = frozenset({"d_of", "shape_param"})


def _parts(container: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], bool]:
    """Ambil (root, definition, is_element). Hanya dokumen element penuh diterima."""
    if not isinstance(container, dict):
        raise ValueError("Container rebar harus berupa objek")
    if container.get("kind") == "element" and isinstance(container.get("definition"), dict):
        return container, container["definition"], True
    if container.get("kind") == "project":
        raise ValueError("Operasi rebar project harus diarahkan ke definition.data grup")
    # Bare definition (punya rebars tanpa kind) ditolak secara eksplisit:
    # validate_document membutuhkan dokumen penuh dan tidak menerima bare definition.
    if isinstance(container.get("rebars"), list) and container.get("kind") is None:
        raise ValueError(
            "Container rebar harus berupa dokumen element penuh "
            "(kind='element'); bare definition tidak didukung"
        )
    raise ValueError("Container rebar harus berupa dokumen element (kind='element')")


def _features(definition: dict[str, Any]) -> set[str]:
    raw = definition.get("features")
    return {str(value) for value in raw} if isinstance(raw, list) else set()


def _plugin_for(definition: dict[str, Any]):
    type_id = definition.get("type")
    if not isinstance(type_id, str):
        raise ValueError("Definisi elemen harus memiliki type")
    return get_plugin(type_id)


def _shape_map(root: dict[str, Any]) -> dict[str, dict[str, Any]]:
    shapes = root.get("shapes")
    if isinstance(shapes, dict):
        return shapes
    if isinstance(shapes, list):
        mapped = {
            str(item.get("code")): item
            for item in shapes
            if isinstance(item, dict) and item.get("code")
        }
        root["shapes"] = mapped
        return mapped
    root["shapes"] = {}
    return root["shapes"]


def _ensure_shape(root: dict[str, Any], plugin, code: str) -> None:
    shapes = _shape_map(root)
    if code in shapes:
        return
    shape = plugin.shape_definitions().get(code)
    if not isinstance(shape, dict):
        raise ValueError(
            f"SHAPE_UNSUPPORTED: bentuk '{code}' diizinkan secara eligibility, "
            "tetapi definisi/builder P11-A belum didukung"
        )
    shapes[code] = copy.deepcopy(shape)


def _raise_issues(issues: list[Any]) -> None:
    for issue in issues:
        if getattr(issue, "level", "error") == "error":
            raise ValueError(f"{issue.code}: {issue.message} ({issue.path})")


def _validate_candidate(root: dict[str, Any], definition: dict[str, Any], plugin, item: dict[str, Any]) -> None:
    _raise_issues(plugin.validate_rebar(item, definition))
    _raise_issues(validate_document(root))


def _next_id(rebars: list[Any]) -> str:
    used = {str(item.get("id")) for item in rebars if isinstance(item, dict)}
    index = 1
    while f"R{index}" in used:
        index += 1
    return f"R{index}"


def _merge_patch(item: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(item)
    for key, value in patch.items():
        if key in {"id", "mark"}:
            raise ValueError(f"Field '{key}' tidak boleh diubah; rename ditunda")
        if key in {"shape_params", "position", "arrangement", "extent", "shape"} and isinstance(value, dict):
            current = result.get(key)
            if isinstance(current, dict) and key != "shape":
                current.update(copy.deepcopy(value))
            else:
                result[key] = copy.deepcopy(value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def _inverse(op: str, before: dict[str, Any]) -> dict[str, Any]:
    """Snapshot lengkap: membedakan field hilang dari field bernilai None."""
    return {"op": op, "document": copy.deepcopy(before)}


def _operation_allowed(plugin, action: str, definition: dict[str, Any]) -> None:
    if not plugin.rebar_policy().get(action, False):
        raise ValueError(
            f"REBAR_{action.upper()}_NOT_ALLOWED: operasi {action} pada "
            f"'{definition.get('type')}' tidak diizinkan"
        )


def _shape_code_of(item: dict[str, Any]) -> str | None:
    shape = item.get("shape")
    if isinstance(shape, dict):
        code = shape.get("code")
        if isinstance(code, str):
            return code
    return None


def add_rebar(
    container: dict[str, Any], shape_code: str, overrides: dict[str, Any] | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    root, definition, _ = _parts(container)
    plugin = _plugin_for(definition)
    _operation_allowed(plugin, "add", definition)
    if not isinstance(shape_code, str) or shape_code not in plugin.shape_catalog(_features(definition)):
        raise ValueError(f"SHAPE_NOT_ALLOWED: bentuk '{shape_code}' tidak tersedia pada katalog")
    before = copy.deepcopy(root)
    candidate = copy.deepcopy(root)
    _, next_definition, _ = _parts(candidate)
    _ensure_shape(candidate, plugin, shape_code)
    item = plugin.new_rebar_defaults(shape_code, next_definition)
    if not isinstance(item, dict):
        raise ValueError("Plugin harus mengembalikan item rebar berupa objek")
    item.setdefault("id", _next_id(next_definition.get("rebars") or []))
    if overrides:
        item = _merge_patch(item, overrides)
    next_definition.setdefault("rebars", []).append(item)
    _validate_candidate(candidate, next_definition, plugin, item)
    return candidate, _inverse("undo_add", before)


def update_rebar(
    container: dict[str, Any], rebar_id: str, patch: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Perbarui field tulangan.

    Perubahan properti (diameter, position, arrangement, ...) tanpa mengganti
    shape.code tidak memanggil _ensure_shape — dokumen yang sudah ada menjadi
    otoritatif untuk shape yang sedang dipakai. Hanya saat shape.code berubah
    ke kode baru, eligibility (katalog) dan ketersediaan definisi placement
    diperiksa; bila eligible tetapi plugin tidak punya definisi, SHAPE_UNSUPPORTED.
    """
    if not isinstance(patch, dict) or not patch:
        raise ValueError("Patch rebar harus berupa objek tidak kosong")
    root, definition, _ = _parts(container)
    plugin = _plugin_for(definition)
    _operation_allowed(plugin, "edit", definition)
    rebars = definition.get("rebars") or []
    index = next(
        (i for i, item in enumerate(rebars) if isinstance(item, dict) and item.get("id") == rebar_id),
        None,
    )
    if index is None:
        raise ValueError(f"Tulangan '{rebar_id}' tidak ditemukan")
    before = copy.deepcopy(root)
    candidate = copy.deepcopy(root)
    _, next_definition, _ = _parts(candidate)
    old_item = next_definition["rebars"][index]
    old_code = _shape_code_of(old_item)
    new_item = _merge_patch(old_item, patch)
    new_code = _shape_code_of(new_item)
    if isinstance(new_code, str) and new_code != old_code:
        # Shape code berubah: cek eligibility lalu pastikan definisi tersedia.
        if new_code not in plugin.shape_catalog(_features(next_definition)):
            raise ValueError(f"SHAPE_NOT_ALLOWED: bentuk '{new_code}' tidak tersedia pada katalog")
        _ensure_shape(candidate, plugin, new_code)
    # Jika code sama (atau tidak ada code), tidak meminta definisi baru —
    # mencegah SHAPE_UNSUPPORTED pada edit properti pile cap yang shape-nya
    # hanya ada di engine P10, bukan di plugin.shape_definitions().
    next_definition["rebars"][index] = new_item
    _validate_candidate(candidate, next_definition, plugin, new_item)
    return candidate, _inverse("undo_update", before)


def _expression_rebar_refs(value: Any) -> list[tuple[str, str]]:
    """Ambil referensi rebar dari expression berdasarkan semantik fungsi.

    Semantik runtime P10:
    - d_of(rebar_id)           → argumen pertama = ID rebar
    - shape_param(rebar_id, …) → argumen pertama = ID rebar; argumen ketiga (opsional) = ID zona
    - zone_length(zone_id)     → argumen pertama = ID zona, BUKAN ID rebar

    Hanya d_of dan shape_param menghasilkan dependency rebar. zone_length diabaikan
    sepenuhnya agar ID zona yang kebetulan sama dengan ID rebar tidak false-positive.
    Expression malformed (SyntaxError) tidak diperbaiki; scanner mengabaikannya
    (validator expression P10 menangani penolakan secara terpisah).
    """
    found: list[tuple[str, str]] = []
    if not isinstance(value, str) or not value.strip().startswith("="):
        return found
    try:
        tree = ast.parse(value.strip()[1:].strip(), mode="eval")
    except SyntaxError:
        return found
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        fname = node.func.id
        # zone_length: argumen pertama adalah zone id — jangan anggap rebar.
        if fname == "zone_length":
            continue
        if fname not in _REBAR_REF_FUNCS:
            continue
        # Pastikan fungsi dikenal evaluator P10 (d_of / shape_param ada di set).
        if fname not in _STRING_ARG_FUNCS:
            continue
        if not node.args:
            continue
        first = node.args[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            found.append((str(first.value), fname))
        # Argumen ketiga shape_param adalah zone_id — tidak pernah ID rebar.
    return found


def _iter_expression_fields(item: dict[str, Any], base: str):
    """Yield (path, value) hanya dari field schema yang boleh memuat expression.

    Field expression menurut schema P10 / placement:
    - position.offset, position.gap
    - extent.extend_start, extent.extend_end
    - arrangement.spacing, arrangement.range.from, arrangement.range.to
    - shape_params.<name> dan shape_params.<name>.by_zone.<zone>

    notes, mark, label, id, purpose, orientation, diameter, count, dll. diabaikan.
    """
    position = item.get("position")
    if isinstance(position, dict):
        for key in ("offset", "gap"):
            if key in position:
                yield f"{base}/position/{key}", position[key]

    extent = item.get("extent")
    if isinstance(extent, dict):
        for key in ("extend_start", "extend_end"):
            if key in extent:
                yield f"{base}/extent/{key}", extent[key]

    arrangement = item.get("arrangement")
    if isinstance(arrangement, dict):
        if "spacing" in arrangement:
            yield f"{base}/arrangement/spacing", arrangement["spacing"]
        rng = arrangement.get("range")
        if isinstance(rng, dict):
            for key in ("from", "to"):
                if key in rng:
                    yield f"{base}/arrangement/range/{key}", rng[key]

    shape_params = item.get("shape_params")
    if isinstance(shape_params, dict):
        for name, val in shape_params.items():
            if isinstance(val, dict) and isinstance(val.get("by_zone"), dict):
                for zid, zval in val["by_zone"].items():
                    yield f"{base}/shape_params/{name}/by_zone/{zid}", zval
            else:
                yield f"{base}/shape_params/{name}", val


def _referencing_rebars(root: dict[str, Any], target: str) -> list[str]:
    """Cari dependency valid terhadap target di definition.rebars saja.

    Cakupan (akurat, tidak mengklaim seluruh root):
    1. Referensi struktural: position.ref == "bar" dan position.bar == target
    2. Expression di field schema yang boleh memuat expression (lihat
       _iter_expression_fields): hanya d_of(rebar_id) dan shape_param(rebar_id, …)

    Tidak diperiksa: notes, mark, label, teks bebas, field root di luar rebars,
    zone_length(…), argumen zone pada shape_param. Tidak memakai repr()/regex.
    """
    users: list[str] = []
    _, definition, _ = _parts(root)
    for index, item in enumerate(definition.get("rebars") or []):
        if not isinstance(item, dict):
            continue
        rid = str(item.get("id", ""))
        position = item.get("position")
        if (
            isinstance(position, dict)
            and position.get("ref") == "bar"
            and position.get("bar") == target
        ):
            users.append(f"/rebars/{index}/position/bar ({rid})")
        for path, value in _iter_expression_fields(item, f"/rebars/{index}"):
            for ref, func in _expression_rebar_refs(value):
                if ref == target:
                    users.append(f"{path} via {func}() ({rid})")
    return users


def delete_rebar(container: dict[str, Any], rebar_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    root, definition, _ = _parts(container)
    plugin = _plugin_for(definition)
    _operation_allowed(plugin, "delete", definition)
    rebars = definition.get("rebars") or []
    index = next(
        (i for i, item in enumerate(rebars) if isinstance(item, dict) and item.get("id") == rebar_id),
        None,
    )
    if index is None:
        raise ValueError(f"Tulangan '{rebar_id}' tidak ditemukan")
    users = _referencing_rebars(root, rebar_id)
    if users:
        raise ValueError(
            f"REBAR_IN_USE: penghapusan tulangan '{rebar_id}' ditolak karena dependency: "
            f"{'; '.join(users)}"
        )
    before = copy.deepcopy(root)
    candidate = copy.deepcopy(root)
    _, next_definition, _ = _parts(candidate)
    removed = next_definition["rebars"].pop(index)
    _validate_candidate(candidate, next_definition, plugin, removed)
    return candidate, _inverse("undo_delete", before)


def apply_inverse(container: dict[str, Any], inverse: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Restore snapshot dan mengembalikan snapshot kebalikan untuk redo.

    Snapshot lengkap: undo/redo simetris untuk item, urutan, shape definitions,
    field opsional yang hilang (berbeda dari None), dan metadata root.

    Kontrak serial: inverse merekam keadaan tepat sebelum satu operasi. Undo
    mengembalikan ke keadaan itu; perubahan independen setelah operasi awal
    tidak dilestarikan. Caller mengelola stack operasi serial.

    Validasi inverse:
    - inverse harus dict dengan kunci document (dict) dan op (string didukung)
    - snapshot hasil harus lolos _parts (dokumen element penuh)
    - snapshot hasil divalidasi melalui validate_document; SEMUA error-level
      (schema maupun semantik) menolak restorasi
    - container input tidak dimutasi
    """
    if not isinstance(inverse, dict):
        raise ValueError("Inverse rebar harus berupa objek")
    op = inverse.get("op")
    supported = {"undo_add", "undo_update", "undo_delete", "redo"}
    if not isinstance(op, str) or op not in supported:
        raise ValueError(
            f"Inverse op tidak didukung: {op!r}; didukung: {sorted(supported)}"
        )
    document = inverse.get("document")
    if not isinstance(document, dict):
        raise ValueError("Inverse rebar tidak memiliki snapshot document yang valid")
    restored = copy.deepcopy(document)
    # Kontrak container: hanya dokumen element penuh.
    _parts(restored)
    # Tolak SEMUA error-level issues (schema maupun semantik: REF_MISSING,
    # SHAPE_NOT_ALLOWED, ARR_BAD, dll.). Snapshot operasi normal selalu berasal
    # dari dokumen yang sudah diterima caller; restore harus tetap valid.
    issues = validate_document(restored)
    errors = [i for i in issues if getattr(i, "level", "error") == "error"]
    if errors:
        first = errors[0]
        raise ValueError(
            f"Inverse snapshot tidak valid: {first.code}: {first.message} ({first.path})"
        )
    return restored, _inverse("redo", container)
