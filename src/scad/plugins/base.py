"""Antarmuka plugin elemen struktur (metadata saja pada v1)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from jsonschema import Draft202012Validator

from scad.issues import Issue

_REGISTRY: dict[str, "ElementPlugin"] = {}


class ElementPlugin(ABC):
    type_id: str
    type_version: int

    @abstractmethod
    def params_schema(self) -> dict[str, Any]:
        """JSON Schema objek parameter (setara $defs di scad.schema.json)."""

    def default_params(self) -> dict[str, Any]:
        """Nilai awal teknis untuk membuat dokumen elemen valid."""
        raise NotImplementedError("Plugin harus menyediakan default_params()")

    def allowed_shapes(self, features: set[str]) -> list[str]:
        """Kode bentuk tulangan utama yang tersedia untuk fitur elemen."""
        raise NotImplementedError("Plugin harus menyediakan allowed_shapes()")

    def bursting_shapes(self) -> list[str]:
        """Kode bentuk bursting steel yang dapat ditawarkan plugin."""
        raise NotImplementedError("Plugin harus menyediakan bursting_shapes()")

    def rebar_policy(self) -> dict[str, bool]:
        """Kebijakan operasi tulangan; plugin wajib mengaktifkan eksplisit."""
        return {"add": False, "delete": False, "edit": False}

    def shape_catalog(self, features: set[str]) -> list[str]:
        """Katalog bentuk utama dan bursting sesuai fitur elemen."""
        catalog = list(self.allowed_shapes(features))
        if "post_tensioning" in features:
            for code in self.bursting_shapes():
                if code not in catalog:
                    catalog.append(code)
        return catalog

    def shape_definitions(self) -> dict[str, dict[str, Any]]:
        """Definisi bentuk milik plugin, termasuk parameter builder."""
        return {}

    def shape_param_schema(self, shape_code: str) -> dict[str, Any]:
        """JSON Schema shape_params yang diturunkan dari definisi bentuk plugin."""
        shape = self.shape_definitions().get(shape_code)
        if shape is None:
            raise ValueError(f"Bentuk '{shape_code}' tidak tersedia pada plugin")
        properties: dict[str, Any] = {}
        for param in shape.get("params") or []:
            name = param.get("name")
            if not name:
                continue
            properties[str(name)] = {
                "description": param.get("label", f"Parameter {name}"),
                "oneOf": [
                    {"type": "number"},
                    {"type": "string", "pattern": "^="},
                    {"type": "object"},
                ],
            }
        return {"type": "object", "properties": properties, "additionalProperties": False}

    def position_options(self) -> dict[str, Any]:
        """Pilihan posisi generik berdasarkan faces plugin."""
        return {
            "faces": list(self.faces()),
            "offset_types": ["clear", "center"],
            "refs": ["concrete", "bar"],
        }

    def arrangement_options(self) -> list[dict[str, Any]]:
        """Pola susunan generik yang tersedia untuk plugin."""
        return [
            {"mode": "single"},
            {"mode": "group", "pattern": "polar", "by": "count"},
            {"mode": "group", "pattern": "linear", "axis": "z", "by": "spacing"},
        ]

    def purposes(self) -> list[str]:
        """Peran tulangan yang sah untuk plugin."""
        purposes = ["main"]
        if self.bursting_shapes():
            purposes.append("bursting")
        return purposes

    def new_rebar_defaults(
        self, shape_code: str, definition: dict[str, Any]
    ) -> dict[str, Any]:
        """Buat item tulangan awal; plugin konkret wajib menentukan geometri."""
        raise NotImplementedError("Plugin harus menyediakan new_rebar_defaults()")

    def validate_rebar(
        self, item: dict[str, Any], definition: dict[str, Any]
    ) -> list[Issue]:
        """Hook aturan khusus elemen; default tidak menambah issue."""
        return []

    @abstractmethod
    def faces(self) -> list[str]:
        """Nama muka acuan untuk penempatan tulangan."""

    @abstractmethod
    def overridable_params(self) -> list[str]:
        """Parameter yang boleh ditimpa per instance pile."""

    @abstractmethod
    def local_frame_doc(self) -> str:
        """Penjelasan kerangka koordinat lokal (Bahasa Indonesia)."""


def register_plugin(cls: type[ElementPlugin]) -> type[ElementPlugin]:
    """Daftarkan kelas plugin; gagal bila type_id sudah ada."""
    inst = cls()
    tid = inst.type_id
    if not tid:
        raise ValueError("type_id plugin tidak boleh kosong")
    if tid in _REGISTRY:
        raise ValueError(f"Plugin sudah terdaftar: '{tid}'")
    _REGISTRY[tid] = inst
    return cls


def get_plugin(type_id: str) -> ElementPlugin:
    if type_id not in _REGISTRY:
        raise KeyError(
            f"Tipe elemen tidak dikenal: '{type_id}'. "
            f"Tersedia: {list_plugins()}"
        )
    return _REGISTRY[type_id]


def list_plugins() -> list[str]:
    return sorted(_REGISTRY.keys())


def validate_params(type_id: str, params: dict[str, Any]) -> list[Issue]:
    """Validasi params terhadap params_schema() plugin; path relatif /params."""
    plugin = get_plugin(type_id)
    schema = plugin.params_schema()
    validator = Draft202012Validator(schema)
    issues: list[Issue] = []
    for err in sorted(validator.iter_errors(params), key=lambda e: list(e.path)):
        parts = ["/params"] + [str(p) for p in err.absolute_path]
        path = "/".join(parts) if len(parts) > 1 else "/params"
        issues.append(
            Issue(
                level="error",
                code="SCHEMA",
                path=path,
                message=f"Skema parameter: {err.message}",
            )
        )
    return issues


def _clear_registry_for_tests() -> None:
    """Hanya untuk tes yang perlu mendaftarkan ulang."""
    _REGISTRY.clear()
