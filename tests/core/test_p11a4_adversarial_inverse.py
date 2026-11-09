"""P11-A4 adversarial tests for apply_inverse validation contract."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from scad.rebar_ops import apply_inverse, update_rebar
from scad.validate import validate_document

REPO = Path(__file__).resolve().parents[2]


def load(name: str) -> dict:
    return json.loads((REPO / "examples" / name).read_text(encoding="utf-8"))


def _valid_doc() -> dict:
    return load("BP_D1200.elem.json")


# --- malformed inverse structure ---


@pytest.mark.parametrize(
    "inverse,match",
    [
        (None, r"objek|valid"),
        ([], r"objek|valid"),
        ("x", r"objek|valid"),
        (42, r"objek|valid"),
        ({}, r"op tidak didukung|didukung"),  # missing op
        ({"document": {}}, r"op tidak didukung|didukung"),
        ({"op": 1, "document": {}}, r"op tidak didukung"),
        ({"op": [1], "document": {}}, r"op tidak didukung"),
        ({"op": {"a": 1}, "document": {}}, r"op tidak didukung"),
        ({"op": "unknown_op", "document": {}}, r"op tidak didukung"),
        ({"op": "undo_update"}, r"snapshot document"),
        ({"op": "undo_update", "document": None}, r"snapshot document"),
        ({"op": "undo_update", "document": "nope"}, r"snapshot document"),
        ({"op": "undo_update", "document": []}, r"snapshot document"),
    ],
)
def test_a4_inverse_malformed_rejected(inverse, match):
    doc = _valid_doc()
    before = copy.deepcopy(doc)
    with pytest.raises(ValueError, match=match):
        apply_inverse(doc, inverse)
    assert doc == before


def test_a4_inverse_schema_error_rejected():
    doc = _valid_doc()
    before = copy.deepcopy(doc)
    bad = {"kind": "element", "definition": {"type": "bored_pile"}}  # incomplete schema
    assert any(i.code == "SCHEMA" and i.level == "error" for i in validate_document(bad))
    with pytest.raises(ValueError, match="SCHEMA|tidak valid"):
        apply_inverse(doc, {"op": "undo_update", "document": bad})
    assert doc == before


def test_a4_inverse_ref_missing_rejected():
    doc = _valid_doc()
    before = copy.deepcopy(doc)
    broken = copy.deepcopy(doc)
    broken["shapes"].pop("R20", None)
    assert any(i.code == "REF_MISSING" and i.level == "error" for i in validate_document(broken))
    with pytest.raises(ValueError, match="REF_MISSING|tidak valid"):
        apply_inverse(doc, {"op": "undo_update", "document": broken})
    assert doc == before


def test_a4_inverse_shape_not_allowed_rejected():
    doc = _valid_doc()
    before = copy.deepcopy(doc)
    broken = copy.deepcopy(doc)
    broken["definition"]["rebars"][0]["shape"] = {"code": "NOPE_SHAPE"}
    # may need shape entry to pass REF_MISSING path to SHAPE_NOT_ALLOWED
    broken.setdefault("shapes", {})["NOPE_SHAPE"] = {
        "code": "NOPE_SHAPE",
        "version": 1,
        "name": "x",
        "params": [],
        "builder": {"type": "straight", "length": 1000},
        "cut_length": 1000,
    }
    codes = {i.code for i in validate_document(broken) if i.level == "error"}
    assert "SHAPE_NOT_ALLOWED" in codes or "SCHEMA" in codes or "REF_MISSING" in codes
    with pytest.raises(ValueError, match="tidak valid|SHAPE_NOT_ALLOWED|SCHEMA|REF_MISSING"):
        apply_inverse(doc, {"op": "undo_update", "document": broken})
    assert doc == before


def test_a4_inverse_arr_bad_rejected():
    doc = _valid_doc()
    before = copy.deepcopy(doc)
    broken = copy.deepcopy(doc)
    # polar by spacing is ARR_BAD for bored pile
    broken["definition"]["rebars"][0]["arrangement"] = {
        "mode": "group",
        "pattern": "polar",
        "by": "spacing",
        "spacing": 110,
    }
    assert any(i.code == "ARR_BAD" and i.level == "error" for i in validate_document(broken))
    with pytest.raises(ValueError, match="ARR_BAD|tidak valid"):
        apply_inverse(doc, {"op": "undo_update", "document": broken})
    assert doc == before


def test_a4_inverse_combined_errors_rejected():
    doc = _valid_doc()
    before = copy.deepcopy(doc)
    broken = copy.deepcopy(doc)
    broken["shapes"].pop("R20", None)
    broken["definition"]["rebars"][0]["arrangement"] = {
        "mode": "group",
        "pattern": "polar",
        "by": "spacing",
        "spacing": 50,
    }
    errs = [i for i in validate_document(broken) if i.level == "error"]
    assert len(errs) >= 2
    with pytest.raises(ValueError, match="tidak valid"):
        apply_inverse(doc, {"op": "undo_update", "document": broken})
    assert doc == before


def test_a4_valid_snapshot_restore_undo_redo():
    doc = _valid_doc()
    original = copy.deepcopy(doc)
    changed, undo = update_rebar(doc, "B1", {"diameter": 40})
    assert doc == original
    restored, redo = apply_inverse(changed, undo)
    assert restored == original
    redone, _ = apply_inverse(restored, redo)
    assert redone == changed
    # round-trip does not mutate operands
    assert doc == original


def test_a4_failed_restore_does_not_mutate_container_or_inverse():
    doc = _valid_doc()
    inv = {"op": "undo_update", "document": {"kind": "element", "definition": {}}}
    doc_before = copy.deepcopy(doc)
    inv_before = copy.deepcopy(inv)
    with pytest.raises(ValueError):
        apply_inverse(doc, inv)
    assert doc == doc_before
    assert inv == inv_before
