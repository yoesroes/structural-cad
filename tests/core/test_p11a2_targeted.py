"""P11-A2 targeted correction tests: A3 scanner, A1 inverse, A4 pile cap, A5 integration."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from scad.plugins import get_plugin
from scad.rebar_ops import (
    add_rebar,
    apply_inverse,
    delete_rebar,
    update_rebar,
    _expression_rebar_refs,
    _referencing_rebars,
)
from scad.validate import validate_document

REPO = Path(__file__).resolve().parents[2]


def load(name: str) -> dict:
    return json.loads((REPO / "examples" / name).read_text(encoding="utf-8"))


def _bp_clean_for_delete_b2() -> dict:
    """BP example with only structural/expression deps on B2 removed selectively."""
    doc = load("BP_D1200.elem.json")
    return doc


# ---------------------------------------------------------------------------
# A3 — dependency scanner semantics
# ---------------------------------------------------------------------------


def test_a3_d_of_blocks_delete():
    doc = load("BP_D1200.elem.json")
    # Ensure at least one d_of('B2') remains (B1 offset).
    assert "d_of('B2')" in doc["definition"]["rebars"][0]["position"]["offset"]
    before = copy.deepcopy(doc)
    with pytest.raises(ValueError, match="REBAR_IN_USE"):
        delete_rebar(doc, "B2")
    assert doc == before


def test_a3_shape_param_blocks_delete():
    doc = load("BP_D1200.elem.json")
    # B5 arrangement uses shape_param('B2',...).
    b5 = next(r for r in doc["definition"]["rebars"] if r["id"] == "B5")
    assert "shape_param('B2'" in str(b5["arrangement"])
    # Remove other deps so only shape_param remains.
    for item in doc["definition"]["rebars"]:
        if item["id"] in {"B1", "B4"}:
            item["position"] = {
                "ref": "concrete",
                "face": "outer",
                "offset_type": "clear",
                "offset": "=cover",
            }
    before = copy.deepcopy(doc)
    with pytest.raises(ValueError, match="REBAR_IN_USE.*shape_param|REBAR_IN_USE"):
        delete_rebar(doc, "B2")
    assert doc == before


def test_a3_shape_param_zone_arg_is_not_rebar_ref():
    """shape_param(rebar_id, param, zone_id) — zone_id must not be treated as rebar."""
    refs = _expression_rebar_refs("=shape_param('B2', 'B', 'ZONE-1')")
    assert refs == [("B2", "shape_param")]
    assert all(r[0] != "ZONE-1" for r in refs)


def test_a3_zone_length_is_not_rebar_ref():
    refs = _expression_rebar_refs("=zone_length('B2')")
    assert refs == []
    refs2 = _expression_rebar_refs("=cover + zone_length('Z0')")
    assert refs2 == []


def test_a3_zone_id_same_as_rebar_id_no_false_positive():
    """zone_length('B2') must not block deleting rebar B2."""
    doc = load("BP_D1200.elem.json")
    # Strip all real deps on B2; put zone_length('B2') in an expression field.
    for item in doc["definition"]["rebars"]:
        if item["id"] in {"B1", "B4"}:
            item["position"] = {
                "ref": "concrete",
                "face": "outer",
                "offset_type": "clear",
                "offset": "=zone_length('B2')",  # zone semantics, not rebar
            }
        if item["id"] == "B5":
            item["arrangement"]["spacing"] = 200
            item["arrangement"]["range"]["from"] = 0
            item["arrangement"]["range"]["to"] = 1000
    before = copy.deepcopy(doc)
    deleted, _ = delete_rebar(doc, "B2")
    assert doc == before
    assert all(r["id"] != "B2" for r in deleted["definition"]["rebars"])


def test_a3_notes_with_rebar_id_not_dependency():
    doc = load("BP_D1200.elem.json")
    for item in doc["definition"]["rebars"]:
        if item["id"] == "B1":
            item["notes"] = "depends on B2 structurally — prose only"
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
                "offset": "=cover",
            }
        if item["id"] == "B5":
            item["arrangement"]["spacing"] = 200
            item["arrangement"]["range"]["from"] = 0
            item["arrangement"]["range"]["to"] = 1000
    deleted, _ = delete_rebar(doc, "B2")
    assert all(r["id"] != "B2" for r in deleted["definition"]["rebars"])


def test_a3_notes_with_expression_like_text_not_dependency():
    doc = load("BP_D1200.elem.json")
    for item in doc["definition"]["rebars"]:
        if item["id"] == "B1":
            item["notes"] = "=d_of('B2') + shape_param('B2','A')"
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
                "offset": "=cover",
            }
        if item["id"] == "B5":
            item["arrangement"]["spacing"] = 200
            item["arrangement"]["range"]["from"] = 0
            item["arrangement"]["range"]["to"] = 1000
    deleted, _ = delete_rebar(doc, "B2")
    assert all(r["id"] != "B2" for r in deleted["definition"]["rebars"])


def test_a3_multiple_real_refs_all_reported():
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
            item["arrangement"]["range"]["to"] = 1000
    before = copy.deepcopy(doc)
    with pytest.raises(ValueError, match="REBAR_IN_USE") as excinfo:
        delete_rebar(doc, "B2")
    msg = str(excinfo.value)
    assert "B1" in msg and "B4" in msg
    assert doc == before


def test_a3_direct_position_bar_ref():
    doc = load("BP_D1200.elem.json")
    for item in doc["definition"]["rebars"]:
        if item["id"] in {"B1", "B4"}:
            item["position"] = {"ref": "bar", "bar": "B2", "relation": "above", "gap": 0}
        if item["id"] == "B5":
            item["arrangement"]["spacing"] = 200
            item["arrangement"]["range"]["from"] = 0
            item["arrangement"]["range"]["to"] = 1000
    users = _referencing_rebars(doc, "B2")
    assert any("position/bar" in u for u in users)
    assert len(users) >= 2


def test_a3_malformed_expression_not_silently_fixed():
    """Scanner must not rewrite expressions; malformed yields no dependency."""
    assert _expression_rebar_refs("=d_of('B2'") == []  # missing paren
    assert _expression_rebar_refs("=d_of(B2)") == []  # not a string literal
    assert _expression_rebar_refs("not_an_expression") == []


def test_a3_delete_rejected_does_not_mutate_input():
    doc = load("BP_D1200.elem.json")
    before = copy.deepcopy(doc)
    with pytest.raises(ValueError, match="REBAR_IN_USE"):
        delete_rebar(doc, "B2")
    assert doc == before


# ---------------------------------------------------------------------------
# A1 — apply_inverse validation
# ---------------------------------------------------------------------------


def test_a1_inverse_malformed_structure():
    doc = load("BP_D1200.elem.json")
    with pytest.raises(ValueError, match="objek|valid"):
        apply_inverse(doc, None)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="op tidak didukung|didukung"):
        apply_inverse(doc, {"document": doc})
    with pytest.raises(ValueError, match="op tidak didukung"):
        apply_inverse(doc, {"op": "unknown_op", "document": doc})
    with pytest.raises(ValueError, match="snapshot document"):
        apply_inverse(doc, {"op": "undo_update", "document": "nope"})


def test_a1_inverse_invalid_snapshot_rejected():
    doc = load("BP_D1200.elem.json")
    bad = {"kind": "element", "definition": {"type": "bored_pile"}}  # incomplete
    with pytest.raises(ValueError, match="tidak valid|Inverse"):
        apply_inverse(doc, {"op": "undo_update", "document": bad})


def test_a1_inverse_rejects_semantic_errors_not_only_schema():
    """apply_inverse must reject REF_MISSING and other semantic errors, not only SCHEMA."""
    doc = load("BP_D1200.elem.json")
    # Snapshot looks like element but shape catalog is incomplete → REF_MISSING.
    broken = copy.deepcopy(doc)
    broken["shapes"].pop("R20", None)
    assert any(
        i.level == "error" and i.code == "REF_MISSING"
        for i in validate_document(broken)
    )
    with pytest.raises(ValueError, match="REF_MISSING|tidak valid"):
        apply_inverse(doc, {"op": "undo_update", "document": broken})


def test_a1_inverse_restores_missing_vs_none_and_order():
    doc = load("BP_D1200.elem.json")
    before = copy.deepcopy(doc)
    changed, undo = update_rebar(doc, "B1", {"notes": "temp", "diameter": 36})
    assert "notes" not in before["definition"]["rebars"][0]
    restored, redo = apply_inverse(changed, undo)
    assert restored == before
    assert "notes" not in restored["definition"]["rebars"][0]
    # order preserved
    assert [r["id"] for r in restored["definition"]["rebars"]] == [
        r["id"] for r in before["definition"]["rebars"]
    ]
    redone, _ = apply_inverse(restored, redo)
    assert redone == changed
    assert doc == before  # input never mutated


def test_a1_inverse_does_not_mutate_inputs():
    doc = load("BP_D1200.elem.json")
    changed, undo = update_rebar(doc, "B1", {"diameter": 28})
    doc_before = copy.deepcopy(doc)
    undo_before = copy.deepcopy(undo)
    changed_before = copy.deepcopy(changed)
    apply_inverse(changed, undo)
    assert doc == doc_before
    assert undo == undo_before
    assert changed == changed_before


# ---------------------------------------------------------------------------
# A4 — pile cap edit-only regression
# ---------------------------------------------------------------------------


def test_a4_pile_cap_edit_allowed_add_delete_denied():
    doc = load("PC_8400.elem.json")
    rid = doc["definition"]["rebars"][0]["id"]
    before = copy.deepcopy(doc)
    changed, _ = update_rebar(doc, rid, {"diameter": 22})
    assert doc == before
    assert changed["definition"]["rebars"][0]["diameter"] == 22
    with pytest.raises(ValueError, match="NOT_ALLOWED|tidak diizinkan"):
        add_rebar(doc, "U")
    with pytest.raises(ValueError, match="NOT_ALLOWED|tidak diizinkan"):
        delete_rebar(doc, rid)
    assert doc == before
    # No false generic shapes injected
    assert get_plugin("pile_cap").shape_definitions() == {}
    code = before["definition"]["rebars"][0]["shape"]["code"]
    assert code in (changed.get("shapes") or {})


def test_a4_pile_cap_edit_same_shape_succeeds():
    doc = load("PC_8400.elem.json")
    rid = doc["definition"]["rebars"][0]["id"]
    code = doc["definition"]["rebars"][0]["shape"]["code"]
    before = copy.deepcopy(doc)
    changed, _ = update_rebar(doc, rid, {"diameter": 18, "notes": "ok"})
    assert doc == before
    assert changed["definition"]["rebars"][0]["shape"]["code"] == code
    assert get_plugin("pile_cap").shape_definitions() == {}
