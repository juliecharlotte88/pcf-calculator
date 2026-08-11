"""Data models for the PCF calculator.

A ProductSystem describes everything needed to produce a reference flow
of a product (e.g. 1 tonne of ammonia): the raw materials and energy
that go in, and any emissions released directly by the process.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

#: How each input kind maps to GHG Protocol scopes.
#: fuel is special: combustion -> Scope 1, upstream supply -> Scope 3.
INPUT_KINDS = ("material", "electricity", "fuel", "transport", "direct")


@dataclass
class FlowInput:
    """One line in the bill of materials / energy of a product system.

    amount is per reference flow of the product system it belongs to.
    factor_key links to the emission factor database; it is not needed
    for kind="direct", where amount is already kg CO2e emitted on-site.
    """

    name: str
    kind: str  # one of INPUT_KINDS
    amount: float
    unit: str
    factor_key: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in INPUT_KINDS:
            raise ValueError(
                f"{self.name!r}: kind must be one of {INPUT_KINDS}, got {self.kind!r}"
            )
        if self.kind != "direct" and not self.factor_key:
            raise ValueError(f"{self.name!r}: factor_key is required for kind={self.kind!r}")


@dataclass
class ProductSystem:
    """A cradle-to-gate inventory for one product, per reference flow."""

    product: str
    reference_flow: float  # e.g. 1.0
    reference_unit: str  # e.g. "t"
    description: str = ""
    inputs: list[FlowInput] = field(default_factory=list)

    @classmethod
    def from_json(cls, path: str | Path) -> "ProductSystem":
        data = json.loads(Path(path).read_text())
        return cls(
            product=data["product"],
            reference_flow=data["reference_flow"],
            reference_unit=data["reference_unit"],
            description=data.get("description", ""),
            inputs=[FlowInput(**item) for item in data["inputs"]],
        )
