"""Acceptance tests P11-A remediation A1-A5."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from scad.plugins import get_plugin
from scad.plugins.base import ElementPlugin
from scad.rebar_ops import add_rebar, apply_inverse, delete_rebar, update_rebar
from scad.validate import validate_document

REPO = Path(__file__).resolve().parents[2]


def load(name: str) -> dict:
    return json.loads((REPO / "examples" / name).read_text(encoding="utf-8"))


def test_a1_update_undo_redo_and_missing_field_exactness():
    doc = load("BP_D1200.elem.json")
    before = copy.deepcopy(doc)
    changed, undo = update_rebar(doc, "B1", {"notes": "sementara", "diameter": 30})
    assert doc == before
    undone, redo = apply_inverse(changed, undo)
    assert undone == before
    redone, _ = apply_inverse(undone, redo)
    assert redone == changed
    assert "notes" not in undone["definition"]["rebars"][0]


def test_a1_update_can_restore_shape_definition_created_by_update():
    """Shape definition is added when shape code changes; undo restores prior valid doc.

    Before-state must remain validate_document-clean (apply_inverse rejects errors).
    """
    doc = load("BP_D1200.elem.json")
    # Convert every R20 bar to RING so R20 can be removed without REF_MISSING.
    for item in doc["definition"]["rebars"]:
        if (item.get("shape") or {}).get("code") == "R20":
            item["shape"] = {"code": "RING"}
            item["orientation"] = "horizontal"
            item["shape_params"] = {"A": "=diameter-2*cover", "lap": "=40*d"}
            item["arrangement"] = {"mode": "single"}
    doc["shapes"].pop("R20", None)
    # Ensure still valid
    from scad.validate import validate_document
    assert not [i for i in validate_document(doc) if i.level == "error"]
    target = next(r["id"] for r in doc["definition"]["rebars"] if r["shape"]["code"] == "RING")
    before = copy.deepcopy(doc)
    changed, undo = update_rebar(doc, target, {"shape": {"code": "R20"}, "orientation": "vertical"})
    assert doc == before
    assert "R20" in changed["shapes"]
    undone, redo = apply_inverse(changed, undo)
    assert undone == before
    assert "R20" not in undone["shapes"]
    assert apply_inverse(undone, redo)[0] == changed


def test_a1_add_delete_redo_preserves_shape_and_order():
    doc = load("BP_D1200.elem.json")
    doc["definition"]["rebars"] = []
    # Empty rebars → R20 unused; removing it keeps document valid.
    doc["shapes"].pop("R20", None)
    from scad.validate import validate_document
    assert not [i for i in validate_document(doc) if i.level == "error"]
    before = copy.deepcopy(doc)
    changed, undo = add_rebar(doc, "R20")
    assert doc == before
    undone, redo = apply_inverse(changed, undo)
    assert undone == before
    assert "R20" not in undone["shapes"]
    redone, _ = apply_inverse(undone, redo)
    assert redone == changed


def test_a1_delete_undo_redo_restores_index_exactly():
    doc = load("BP_D1200.elem.json")
    doc["definition"]["rebars"] = [
        {"id": "A", **copy.deepcopy(doc["definition"]["rebars"][0]), "id": "A"},
        {"id": "C", **copy.deepcopy(doc["definition"]["rebars"][1]), "id": "C"},
    ]
    # Keep valid ids/refs out of this structural snapshot test.
    doc["definition"]["rebars"][0]["position"] = {"ref": "concrete", "face": "outer", "offset_type": "clear", "offset": "=cover"}
    doc["definition"]["rebars"][1]["position"] = {"ref": "concrete", "face": "outer", "offset_type": "clear", "offset": "=cover"}
    before = copy.deepcopy(doc)
    changed, undo = delete_rebar(doc, "A")
    undone, redo = apply_inverse(changed, undo)
    assert undone == before
    assert apply_inverse(undone, redo)[0] == changed


def test_a2_pile_cap_has_no_false_generic_geometry_definitions():
    cap = get_plugin("pile_cap")
    assert cap.allowed_shapes(set()) == ["R20", "U", "U-INV", "X-HOOK-135-90", "X-HOOK-135-135"]
    assert cap.bursting_shapes() == ["R87", "RING"]
    assert cap.shape_definitions() == {}
    assert cap.shape_catalog({"post_tensioning"})[-2:] == ["R87", "RING"]


def test_a2_bored_shape_definitions_reference_real_supported_builders():
    bored = get_plugin("bored_pile")
    assert set(bored.shape_definitions()) == {"R20", "R87", "RING"}
    assert {v["builder"]["type"] for v in bored.shape_definitions().values()} == {"straight", "helix", "ring"}


def test_a3_direct_and_expression_dependencies_are_structural():
    doc = load("BP_D1200.elem.json")
    before = copy.deepcopy(doc)
    with pytest.raises(ValueError, match="REBAR_IN_USE.*B2"):
        delete_rebar(doc, "B2")
    assert doc == before

    independent = copy.deepcopy(doc)
    independent["definition"]["rebars"][0]["notes"] = "B2 is mentioned here, not a dependency"
    independent["definition"]["rebars"][0]["position"] = {"ref": "concrete", "face": "outer", "offset_type": "clear", "offset": "=cover"}
    for item in independent["definition"]["rebars"]:
        if item["id"] == "B4":
            item["position"]["offset"] = "=cover+32"
        if item["id"] == "B5":
            item["arrangement"]["spacing"] = 200
            item["arrangement"]["range"]["from"] = 0
    deleted, _ = delete_rebar(independent, "B2")
    assert all(item["id"] != "B2" for item in deleted["definition"]["rebars"])


def test_a3_multiple_direct_references_are_reported():
    doc = load("BP_D1200.elem.json")
    for item in doc["definition"]["rebars"]:
        if item["id"] in {"B1", "B4"}:
            item["position"] = {"ref": "bar", "bar": "B2", "relation": "above", "gap": 0}
        if item["id"] == "B5":
            item["arrangement"]["spacing"] = 200
            item["arrangement"]["range"]["from"] = 0
    with pytest.raises(ValueError, match="B1.*B4|B4.*B1"):
        delete_rebar(doc, "B2")


def test_a4_base_plugin_is_deny_by_default():
    class BarePlugin(ElementPlugin):
        type_id = "bare"
        type_version = 1
        def params_schema(self): return {"type": "object"}
        def faces(self): return []
        def overridable_params(self): return []
        def local_frame_doc(self): return ""

    assert BarePlugin().rebar_policy() == {"add": False, "delete": False, "edit": False}
    assert get_plugin("bored_pile").rebar_policy() == {"add": True, "delete": True, "edit": True}
    assert get_plugin("pile_cap").rebar_policy() == {"add": False, "delete": False, "edit": True}


def test_a4_denied_operations_do_not_mutate_pile_cap():
    doc = load("PC_8400.elem.json")
    before = copy.deepcopy(doc)
    with pytest.raises(ValueError): add_rebar(doc, "U")
    with pytest.raises(ValueError): delete_rebar(doc, "P1")
    assert doc == before


def test_a5_p10_shape_eligibility_and_optional_fields_remain_compatible():
    assert get_plugin("bored_pile").shape_catalog(set()) == ["R20", "R87", "RING"]
    cap = get_plugin("pile_cap")
    assert cap.shape_catalog(set()) == ["R20", "U", "U-INV", "X-HOOK-135-90", "X-HOOK-135-135"]
    assert cap.shape_catalog({"post_tensioning"})[-2:] == ["R87", "RING"]
    assert not [i for i in validate_document(load("BP_D1200.elem.json")) if i.level == "error"]
    assert not [i for i in validate_document(load("PC_8400.elem.json")) if i.level == "error"]


# ---------------------------------------------------------------------------
# Corrective acceptance tests (P11-A remediation follow-up)
# ---------------------------------------------------------------------------


def test_a1xa4_pile_cap_property_edit_without_shape_change():
    """Edit diameter/position/arrangement pile cap succeeds; plugin has no
    generic shape definitions, so property-only edit must not call ensure_shape.
    """
    doc = load("PC_8400.elem.json")
    rid = doc["definition"]["rebars"][0]["id"]
    code = doc["definition"]["rebars"][0]["shape"]["code"]
    assert code in (doc.get("shapes") or {})
    assert get_plugin("pile_cap").shape_definitions() == {}
    before = copy.deepcopy(doc)

    changed, undo = update_rebar(doc, rid, {"diameter": 25})
    assert doc == before
    assert changed["definition"]["rebars"][0]["diameter"] == 25
    # Existing shape entry preserved; no false builder injected.
    assert code in (changed.get("shapes") or {})
    assert get_plugin("pile_cap").shape_definitions() == {}

    changed2, _ = update_rebar(changed, rid, {
        "position": {"ref": "concrete", "face": "bottom", "offset_type": "clear", "offset": 75}
    })
    assert changed2["definition"]["rebars"][0]["position"]["face"] == "bottom"

    # Arrangement: edit spacing when already a linear group (schema-valid).
    item = changed2["definition"]["rebars"][0]
    if isinstance(item.get("arrangement"), dict) and item["arrangement"].get("mode") == "group":
        changed3, _ = update_rebar(changed2, rid, {"arrangement": {"spacing": 150}})
        assert changed3["definition"]["rebars"][0]["arrangement"]["spacing"] == 150


def test_a1xa4_pile_cap_shape_code_change_eligible_without_builder():
    doc = load("PC_8400.elem.json")
    rid = doc["definition"]["rebars"][0]["id"]
    before = copy.deepcopy(doc)
    with pytest.raises(ValueError, match="SHAPE_UNSUPPORTED"):
        update_rebar(doc, rid, {"shape": {"code": "R20"}})
    assert doc == before


def test_a1xa4_pile_cap_shape_code_change_not_eligible():
    doc = load("PC_8400.elem.json")
    rid = doc["definition"]["rebars"][0]["id"]
    before = copy.deepcopy(doc)
    with pytest.raises(ValueError, match="SHAPE_NOT_ALLOWED"):
        update_rebar(doc, rid, {"shape": {"code": "NOPE"}})
    assert doc == before


def test_a1xa4_pile_cap_shape_code_unchanged_keeps_existing():
    """Changing only non-shape fields must not require shape definition."""
    doc = load("PC_8400.elem.json")
    rid = "P3"
    before = copy.deepcopy(doc)
    changed, _ = update_rebar(doc, rid, {"diameter": 20, "notes": "edit ok"})
    assert doc == before
    assert changed["definition"]["rebars"][0]["diameter"] == 20
    assert changed["definition"]["rebars"][0]["shape"]["code"] == before["definition"]["rebars"][0]["shape"]["code"]


def test_a3_expression_d_of_and_shape_param_are_dependencies():
    doc = load("BP_D1200.elem.json")
    # B1 position uses d_of('B2'); B5 arrangement uses shape_param('B2',...).
    before = copy.deepcopy(doc)
    with pytest.raises(ValueError, match="REBAR_IN_USE"):
        delete_rebar(doc, "B2")
    assert doc == before

    # Isolate: only expression refs, no direct bar ref.
    isolated = copy.deepcopy(doc)
    for item in isolated["definition"]["rebars"]:
        if item["id"] in {"B1", "B4"}:
            item["position"] = {
                "ref": "concrete",
                "face": "outer",
                "offset_type": "clear",
                "offset": "=cover+d_of('B2')",
            }
        if item["id"] == "B5":
            item["arrangement"]["spacing"] = "=shape_param('B2','B','Z1')"
            item["arrangement"]["range"]["from"] = 0
    with pytest.raises(ValueError, match="REBAR_IN_USE.*B2"):
        delete_rebar(isolated, "B2")


def test_a3_notes_and_plain_string_are_not_dependencies():
    doc = load("BP_D1200.elem.json")
    for item in doc["definition"]["rebars"]:
        if item["id"] == "B1":
            item["notes"] = "refers to B2 only in prose"
            item["position"] = {
                "ref": "concrete",
                "face": "outer",
                "offset_type": "clear",
                "offset": "=cover",
            }
        if item["id"] == "B4":
            item["position"] = {
                "ref": "concrete",
                "face": "outer",
                "offset_type": "clear",
                "offset": "=cover+32",
            }
        if item["id"] == "B5":
            item["arrangement"]["spacing"] = 200
            item["arrangement"]["range"]["from"] = 0
    deleted, _ = delete_rebar(doc, "B2")
    assert all(item["id"] != "B2" for item in deleted["definition"]["rebars"])


def test_a3_malformed_expression_is_not_treated_as_dependency():
    doc = load("BP_D1200.elem.json")
    for item in doc["definition"]["rebars"]:
        if item["id"] == "B1":
            item["position"] = {
                "ref": "concrete",
                "face": "outer",
                "offset_type": "clear",
                "offset": "=cover+d_of('B2'",  # malformed
            }
        if item["id"] in {"B4", "B5"}:
            if item["id"] == "B4":
                item["position"] = {
                    "ref": "concrete",
                    "face": "outer",
                    "offset_type": "clear",
                    "offset": "=cover",
                }
            if item["id"] == "B5":
                item["arrangement"]["spacing"] = 200
                item["arrangement"]["range"]["from"] = 0
    # Malformed expression must not create a dependency; delete may still fail
    # validation later, but REBAR_IN_USE must not fire solely from the broken expr.
    try:
        delete_rebar(doc, "B2")
    except ValueError as exc:
        assert "REBAR_IN_USE" not in str(exc)


def test_a3_multiple_expression_and_direct_refs_reported():
    doc = load("BP_D1200.elem.json")
    for item in doc["definition"]["rebars"]:
        if item["id"] == "B1":
            item["position"] = {"ref": "bar", "bar": "B2", "relation": "above", "gap": 0}
        if item["id"] == "B4":
            item["position"] = {
                "ref": "concrete",
                "face": "outer",
                "offset_type": "clear",
                "offset": "=d_of('B2')",
            }
        if item["id"] == "B5":
            item["arrangement"]["spacing"] = 200
            item["arrangement"]["range"]["from"] = 0
    with pytest.raises(ValueError, match="REBAR_IN_USE"):
        delete_rebar(doc, "B2")


def test_plugin_issue_type_hints_resolve():
    from typing import get_type_hints
    from scad.plugins.bored_pile import BoredPilePlugin
    from scad.plugins.pile_cap import PileCapPlugin
    from scad.issues import Issue

    for cls in (BoredPilePlugin, PileCapPlugin):
        hints = get_type_hints(cls.validate_rebar)
        assert hints["return"] == list[Issue]


def test_bursting_gated_by_post_tensioning_feature():
    cap = get_plugin("pile_cap")
    assert "R87" not in cap.shape_catalog(set())
    assert "RING" not in cap.shape_catalog(set())
    assert "R87" in cap.shape_catalog({"post_tensioning"})
    assert "RING" in cap.shape_catalog({"post_tensioning"})

    # Validator rejects bursting purpose without feature.
    doc = load("PC_8400.elem.json")
    bp = load("BP_D1200.elem.json")
    doc["definition"]["rebars"][0]["purpose"] = "bursting"
    doc["definition"]["rebars"][0]["shape"] = {"code": "R87"}
    doc.setdefault("shapes", {})["R87"] = copy.deepcopy(bp["shapes"]["R87"])
    issues = validate_document(doc)
    assert any(
        i.code == "SHAPE_NOT_ALLOWED"
        and i.level == "error"
        and "post_tensioning" in (i.message or "")
        for i in issues
    ), [ (i.code, i.message[:80]) for i in issues if i.level == "error" ]

    doc["definition"]["features"] = ["post_tensioning"]
    issues_on = validate_document(doc)
    gated = [
        i for i in issues_on
        if i.code == "SHAPE_NOT_ALLOWED" and "post_tensioning" in (i.message or "")
    ]
    assert not gated


def test_container_rejects_bare_definition():
    from scad.rebar_ops import _parts

    bare = {"type": "bored_pile", "rebars": []}
    with pytest.raises(ValueError, match="element penuh|kind"):
        _parts(bare)
    doc = load("BP_D1200.elem.json")
    root, definition, is_el = _parts(doc)
    assert is_el is True
    assert definition is doc["definition"]


def test_a1_snapshot_serial_contract_documented():
    """Undo restores exact pre-op snapshot; independent later edits are not preserved."""
    doc = load("BP_D1200.elem.json")
    changed, undo = update_rebar(doc, "B1", {"diameter": 40})
    # Independent mutation after the recorded operation (simulates divergent branch).
    divergent = copy.deepcopy(changed)
    divergent["definition"]["rebars"][0]["notes"] = "independent"
    restored, _ = apply_inverse(divergent, undo)
    assert restored == doc
    assert "notes" not in restored["definition"]["rebars"][0]
    # Divergent notes are lost — serial snapshot contract.
