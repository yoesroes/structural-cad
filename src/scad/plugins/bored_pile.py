"""Plugin metadata bored pile."""
from __future__ import annotations

from typing import Any

from scad.issues import Issue
from scad.plugins.base import ElementPlugin, register_plugin


@register_plugin
class BoredPilePlugin(ElementPlugin):
    type_id = "bored_pile"
    type_version = 1

    def params_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "diameter": {"type": "number", "exclusiveMinimum": 0},
                "depth_below_cof": {"type": "number", "exclusiveMinimum": 0},
                "cover": {"type": "number", "minimum": 0},
                "cover_ref": {"enum": ["surface", "centerline"]},
            },
            "patternProperties": {"^x_": {}},
            "additionalProperties": False,
            "required": ["diameter", "depth_below_cof", "cover"],
        }

    def default_params(self) -> dict[str, Any]:
        """Nilai awal teknis untuk membuat dokumen elemen valid."""
        return {
            "diameter": 1200,
            "depth_below_cof": 30000,
            "cover": 75,
            "cover_ref": "surface",
        }

    def allowed_shapes(self, features: set[str]) -> list[str]:
        """Bored pile hanya memakai lurus, spiral, dan ring."""
        return ["R20", "R87", "RING"]

    def bursting_shapes(self) -> list[str]:
        """Bored pile tidak memiliki katalog bursting steel."""
        return []

    def rebar_policy(self) -> dict[str, bool]:
        """Bored pile mendukung CRUD penuh pada P11-A."""
        return {"add": True, "delete": True, "edit": True}

    def shape_definitions(self) -> dict[str, dict[str, Any]]:
        """Definisi parameter bentuk bored pile yang tersedia plugin."""
        return {
            "R20": {
                "code": "R20",
                "version": 1,
                "name": "Lurus",
                "standard": "BS8666:20",
                "params": [{"name": "A", "label": "Panjang", "from_extent": True}],
                "builder": {"type": "straight", "length": "=A"},
                "cut_length": "=A",
            },
            "R87": {
                "code": "R87",
                "version": 2,
                "name": "Spiral",
                "standard": "BS8666:87",
                "params": [
                    {"name": "A", "label": "Diameter luar"},
                    {"name": "B", "label": "Spasi (pitch)"},
                    {"name": "C", "label": "Tinggi", "from_extent": True},
                ],
                "builder": {"type": "helix", "outer_diameter": "=A", "pitch": "=B", "height": "=C"},
                "cut_length": "=C/B*sqrt((pi*(A-d))*(pi*(A-d))+B*B)",
            },
            "RING": {
                "code": "RING",
                "version": 1,
                "name": "O-ring",
                "standard": None,
                "params": [
                    {"name": "A", "label": "Diameter luar"},
                    {"name": "lap", "label": "Lewatan", "default": "=40*d"},
                ],
                "builder": {"type": "ring", "outer_diameter": "=A", "lap": "=lap"},
                "cut_length": "=pi*(A-d)+lap",
            },
        }

    def arrangement_options(self) -> list[dict[str, Any]]:
        """Bored pile mendukung single, polar count, dan linear z spacing."""
        return [
            {"mode": "single"},
            {"mode": "group", "pattern": "polar", "by": "count"},
            {"mode": "group", "pattern": "linear", "axis": "z", "by": "spacing"},
        ]

    def new_rebar_defaults(
        self, shape_code: str, definition: dict[str, Any]
    ) -> dict[str, Any]:
        """Buat tulangan bored pile baru dengan susunan single yang valid."""
        if shape_code not in self.shape_catalog(set()):
            raise ValueError(f"Bentuk '{shape_code}' tidak diizinkan untuk bored pile")
        rebars = definition.get("rebars") or []
        used = {str(item.get("id")) for item in rebars if isinstance(item, dict)}
        index = 1
        while f"R{index}" in used:
            index += 1
        zones = definition.get("zones") or []
        if not zones:
            raise ValueError("Definisi bored pile harus memiliki sedikitnya satu zona")
        first_zone = zones[0].get("id")
        item: dict[str, Any] = {
            "id": f"R{index}",
            "shape": {"code": shape_code},
            "diameter": 16,
            "orientation": "vertical" if shape_code != "RING" else "horizontal",
            "extent": {"zones": [first_zone]},
            "position": {"ref": "concrete", "face": "outer", "offset_type": "clear", "offset": "=cover"},
            "arrangement": {"mode": "single"},
        }
        if shape_code == "R87":
            item["shape_params"] = {"A": "=diameter-2*cover", "B": 200}
        elif shape_code == "RING":
            item["shape_params"] = {"A": "=diameter-2*cover", "lap": "=40*d"}
        return item

    def validate_rebar(self, item: dict[str, Any], definition: dict[str, Any]) -> list[Issue]:
        """Bored pile tidak menambah aturan khusus di luar validator umum."""
        return []

    def faces(self) -> list[str]:
        return ["outer", "top", "bottom", "axis"]

    def overridable_params(self) -> list[str]:
        return ["depth_below_cof"]

    def local_frame_doc(self) -> str:
        return (
            "Sumbu pile di (0,0); z = 0 di COF; z positif ke atas. "
            "Kedalaman pile diukur ke arah z negatif (below_cof)."
        )
