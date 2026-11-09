"""Tes merah P0/P1b untuk temuan engine yang belum diperbaiki."""
from __future__ import annotations

import json
import copy
from pathlib import Path

import pytest

from scad.rebar_ops import add_rebar
from scad.validate import validate_document
from scad_engine.from_v1 import build_bar_groups, recap_group, recap_pile


REPO = Path(__file__).resolve().parents[2]


def load_p1() -> dict:
    return json.loads((REPO / "examples" / "P1.project.json").read_text(encoding="utf-8"))


def rebar(doc: dict, rid: str) -> dict:
    return next(
        item
        for item in doc["groups"][0]["definition"]["data"]["rebars"]
        if item["id"] == rid
    )


def test_polar_spacing_rejected_with_arr_bad_and_build_raises():
    """D2: polar by spacing harus ditolak (ARR_BAD), bukan menghilangkan batang.

    validate_document wajib memunculkan ARR_BAD; build_bar_groups wajib ValueError.
    """
    doc = load_p1()
    rebar(doc, "B1")["arrangement"] = {
        "mode": "group",
        "pattern": "polar",
        "by": "spacing",
        "spacing": 110,
    }
    issues = validate_document(doc)
    assert any(
        getattr(issue, "code", None) == "ARR_BAD" and issue.level == "error"
        for issue in issues
    )
    with pytest.raises(ValueError):
        build_bar_groups(doc, "P1-1")


def test_polar_start_angle_deg_changes_first_origin():
    baseline = build_bar_groups(load_p1(), "P1-1")
    shifted_doc = load_p1()
    rebar(shifted_doc, "B1")["arrangement"]["start_angle_deg"] = 45
    shifted = build_bar_groups(shifted_doc, "P1-1")
    baseline_origin = next(g for g in baseline if g.mark == "B1").instances[0].origin
    shifted_origin = next(g for g in shifted if g.mark == "B1").instances[0].origin
    assert shifted_origin != baseline_origin


def test_added_rebar_reaches_placement_bar_groups_and_recap():
    doc = load_p1()
    group = doc["groups"][0]
    element = {
        "kind": "element",
        "schema_version": 1,
        "definition": copy.deepcopy(group["definition"]["data"]),
        "shapes": copy.deepcopy(doc["shapes"]),
    }
    changed, _ = add_rebar(element, "R20")
    group["definition"]["data"] = changed["definition"]
    rid = group["definition"]["data"]["rebars"][-1]["id"]
    built = [bar for bar in build_bar_groups(doc, "P1-1") if bar.mark == rid]
    rows = [row for row in recap_pile(doc, "P1-1")["rows"] if row["id"] == rid]
    assert len(built) == 1 and built[0].count == 1
    assert len(rows) == 1 and rows[0]["count"] == 1


def test_group_totals_each_row_obey_count_times_cut_length():
    """T4: setiap baris totals memenuhi count * cut_length_mm == total_length_mm."""
    result = recap_group(load_p1(), "BP-P1")
    for row in result["totals"]:
        assert abs(
            float(row["count"]) * float(row["cut_length_mm"])
            - float(row["total_length_mm"])
        ) <= 1e-3


def test_group_totals_b4_split_by_cut_length_and_weight_parity():
    """T4: B4 muncul beberapa baris (panjang beda); berat total ≈ 76878.6 kg."""
    result = recap_group(load_p1(), "BP-P1")
    b4_rows = [r for r in result["totals"] if r.get("mark") == "B4" or r["id"] == "B4"]
    cuts = sorted({round(float(r["cut_length_mm"]), 3) for r in b4_rows}, reverse=True)
    assert 20280.0 in cuts
    assert 16280.0 in cuts
    assert len(b4_rows) >= 2
    total_weight = sum(float(r["weight_kg"]) for r in result["totals"])
    assert abs(total_weight - 76878.6) <= 0.1
    # jumlah count per mark == jumlah count per pile
    from collections import Counter
    mark_from_totals: Counter[str] = Counter()
    for r in result["totals"]:
        mark_from_totals[str(r.get("mark") or r["id"])] += int(r["count"])
    mark_from_piles: Counter[str] = Counter()
    weight_from_piles = 0.0
    for pile in result["piles"]:
        for row in pile["rows"]:
            mark_from_piles[str(row.get("mark") or row["id"])] += int(row["count"])
            weight_from_piles += float(row["weight_kg"])
    assert mark_from_totals == mark_from_piles
    assert abs(total_weight - weight_from_piles) <= 0.15


def test_added_r87_reaches_placement_bar_groups_and_recap():
    """A5 integration: add R87 on bored pile element path, then placement/recap."""
    doc = load_p1()
    group = doc["groups"][0]
    element = {
        "kind": "element",
        "schema_version": 1,
        "definition": copy.deepcopy(group["definition"]["data"]),
        "shapes": copy.deepcopy(doc["shapes"]),
    }
    # Drop existing rebars that may reference each other so add is clean.
    element["definition"]["rebars"] = []
    changed, _ = add_rebar(element, "R87")
    group["definition"]["data"] = changed["definition"]
    # Ensure shape definition is available to the project document.
    doc["shapes"].update(changed.get("shapes") or {})
    rid = group["definition"]["data"]["rebars"][-1]["id"]
    issues = validate_document(doc)
    assert not [i for i in issues if i.level == "error"], issues
    built = [bar for bar in build_bar_groups(doc, "P1-1") if bar.mark == rid]
    rows = [row for row in recap_pile(doc, "P1-1")["rows"] if row["id"] == rid]
    assert len(built) == 1
    assert len(rows) == 1


def test_added_ring_reaches_placement_bar_groups_and_recap():
    """A5 integration: add RING on bored pile element path, then placement/recap."""
    doc = load_p1()
    group = doc["groups"][0]
    element = {
        "kind": "element",
        "schema_version": 1,
        "definition": copy.deepcopy(group["definition"]["data"]),
        "shapes": copy.deepcopy(doc["shapes"]),
    }
    element["definition"]["rebars"] = []
    changed, _ = add_rebar(element, "RING")
    group["definition"]["data"] = changed["definition"]
    doc["shapes"].update(changed.get("shapes") or {})
    rid = group["definition"]["data"]["rebars"][-1]["id"]
    issues = validate_document(doc)
    assert not [i for i in issues if i.level == "error"], issues
    built = [bar for bar in build_bar_groups(doc, "P1-1") if bar.mark == rid]
    rows = [row for row in recap_pile(doc, "P1-1")["rows"] if row["id"] == rid]
    assert len(built) == 1
    assert len(rows) == 1


def test_a5_r87_scalar_pitch_placement_and_recap():
    """R87 scalar pitch: real engine placement, count, cut length vs helix formula."""
    import math

    doc = load_p1()
    group = doc["groups"][0]
    element = {
        "kind": "element",
        "schema_version": 1,
        "definition": copy.deepcopy(group["definition"]["data"]),
        "shapes": copy.deepcopy(doc["shapes"]),
    }
    element["definition"]["rebars"] = []
    changed, _ = add_rebar(
        element,
        "R87",
        {
            "shape_params": {"A": "=diameter-2*cover", "B": 200},
            "arrangement": {"mode": "single"},
            "extent": {"zones": ["Z0"]},
        },
    )
    group["definition"]["data"] = changed["definition"]
    doc["shapes"].update(changed.get("shapes") or {})
    rid = group["definition"]["data"]["rebars"][-1]["id"]
    issues = [i for i in validate_document(doc) if i.level == "error"]
    assert not issues, issues

    groups = build_bar_groups(doc, "P1-1")
    built = [g for g in groups if g.mark == rid]
    assert len(built) == 1
    assert built[0].count == 1  # arrangement single

    params = group["definition"]["data"]["params"]
    A = float(params["diameter"]) - 2 * float(params["cover"])
    B = 200.0
    C = 1280.0  # Z0 length in P1 example
    d_bar = float(group["definition"]["data"]["rebars"][-1]["diameter"])
    expected = (C / B) * math.sqrt((math.pi * (A - d_bar)) ** 2 + B ** 2)

    rows = [r for r in recap_pile(doc, "P1-1")["rows"] if r["id"] == rid]
    assert len(rows) == 1
    assert rows[0]["count"] == 1
    cut = float(rows[0]["cut_length_mm"])
    assert cut > 0
    assert abs(cut - expected) / expected < 0.01, (cut, expected)
    assert float(rows[0]["total_length_mm"]) == pytest.approx(cut * rows[0]["count"], rel=1e-6)


def test_a5_r87_by_zone_pitch_placement_and_recap():
    """R87 by_zone pitch from P1 example B2 — placement count and positive cut length."""
    doc = load_p1()
    groups = build_bar_groups(doc, "P1-1")
    b2 = [g for g in groups if g.mark == "B2"]
    assert b2, "B2 R87 by_zone must exist in P1 example"
    assert b2[0].count == 1  # single arrangement in example
    rows = [r for r in recap_pile(doc, "P1-1")["rows"] if r["id"] == "B2"]
    assert len(rows) == 1
    assert rows[0]["count"] == b2[0].count
    cut = float(rows[0]["cut_length_mm"])
    assert cut > 1000  # multi-zone helix is long
    assert float(rows[0]["total_length_mm"]) == pytest.approx(cut * rows[0]["count"], rel=1e-6)
    # geometry length should be close to cut length for helix
    assert abs(float(rows[0]["geometry_length_mm"]) - cut) / cut < 0.01


def test_a5_ring_with_lap_placement_and_recap():
    """RING with explicit lap: placement, cut length vs pi*(A-d)+lap, recap consistency."""
    import math

    doc = load_p1()
    group = doc["groups"][0]
    element = {
        "kind": "element",
        "schema_version": 1,
        "definition": copy.deepcopy(group["definition"]["data"]),
        "shapes": copy.deepcopy(doc["shapes"]),
    }
    element["definition"]["rebars"] = []
    changed, _ = add_rebar(
        element,
        "RING",
        {
            "shape_params": {"A": "=diameter-2*cover", "lap": "=40*d"},
            "arrangement": {"mode": "single"},
        },
    )
    group["definition"]["data"] = changed["definition"]
    doc["shapes"].update(changed.get("shapes") or {})
    rid = group["definition"]["data"]["rebars"][-1]["id"]
    issues = [i for i in validate_document(doc) if i.level == "error"]
    assert not issues, issues

    groups = build_bar_groups(doc, "P1-1")
    built = [g for g in groups if g.mark == rid]
    assert len(built) == 1
    assert built[0].count == 1

    params = group["definition"]["data"]["params"]
    A = float(params["diameter"]) - 2 * float(params["cover"])
    d_bar = float(group["definition"]["data"]["rebars"][-1]["diameter"])
    lap = 40.0 * d_bar
    expected = math.pi * (A - d_bar) + lap

    rows = [r for r in recap_pile(doc, "P1-1")["rows"] if r["id"] == rid]
    assert len(rows) == 1
    assert rows[0]["count"] == 1
    cut = float(rows[0]["cut_length_mm"])
    assert abs(cut - expected) / expected < 0.01, (cut, expected)
    assert float(rows[0]["total_length_mm"]) == pytest.approx(cut * rows[0]["count"], rel=1e-6)
