"""Core calculation engine.

Maps every input of a ProductSystem to GHG Protocol scopes and sums
the contributions:

    Scope 1 - direct process emissions + on-site fuel combustion
    Scope 2 - purchased electricity and steam
    Scope 3 - upstream (cradle-to-gate) materials, fuel supply chain,
              and transport

Every Contribution keeps a human-readable calculation trail so the
result is auditable - essential for real PCF work (and for interviews).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .models import FlowInput, ProductSystem

SCOPE_1 = "Scope 1"
SCOPE_2 = "Scope 2"
SCOPE_3 = "Scope 3"

#: Scope assignment for single-factor input kinds (fuel is handled separately).
_KIND_TO_SCOPE = {
    "material": SCOPE_3,
    "electricity": SCOPE_2,
    "transport": SCOPE_3,
}


@dataclass
class Factor:
    """An emission factor from the database."""

    key: str
    name: str
    unit: str
    value: float | None  # single-factor entries (materials, electricity, ...)
    combustion: float | None  # fuel entries -> Scope 1
    upstream: float | None  # fuel entries -> Scope 3
    source: str
    data_quality: int


@dataclass
class Contribution:
    """One emission line item in a result."""

    name: str
    scope: str
    kg_co2e: float
    detail: str  # calculation trail, e.g. "33.0 GJ (LHV) x 56.3 kg CO2e/GJ (LHV)"


@dataclass
class FootprintResult:
    system: ProductSystem
    contributions: list[Contribution]

    @property
    def total(self) -> float:
        """Total kg CO2e per reference flow."""
        return sum(c.kg_co2e for c in self.contributions)

    @property
    def per_reference_unit(self) -> float:
        """kg CO2e per reference unit of product (e.g. per tonne)."""
        return self.total / self.system.reference_flow

    def scope_totals(self) -> dict[str, float]:
        totals = {SCOPE_1: 0.0, SCOPE_2: 0.0, SCOPE_3: 0.0}
        for c in self.contributions:
            totals[c.scope] += c.kg_co2e
        return totals

    def top_contributors(self) -> list[Contribution]:
        """Contributions sorted largest first (hotspot analysis)."""
        return sorted(self.contributions, key=lambda c: c.kg_co2e, reverse=True)


class FootprintEngine:
    def __init__(self, factors: dict[str, Factor]):
        self.factors = factors

    @classmethod
    def from_json(cls, path: str | Path) -> "FootprintEngine":
        data = json.loads(Path(path).read_text())
        factors = {
            key: Factor(
                key=key,
                name=f["name"],
                unit=f["unit"],
                value=f.get("value"),
                combustion=f.get("combustion"),
                upstream=f.get("upstream"),
                source=f.get("source", ""),
                data_quality=f.get("data_quality", 5),
            )
            for key, f in data["factors"].items()
        }
        return cls(factors)

    def calculate(self, system: ProductSystem) -> FootprintResult:
        contributions: list[Contribution] = []
        for inp in system.inputs:
            contributions.extend(self._process_input(inp))
        return FootprintResult(system=system, contributions=contributions)

    def _process_input(self, inp: FlowInput) -> list[Contribution]:
        if inp.kind == "direct":
            return [
                Contribution(
                    name=inp.name,
                    scope=SCOPE_1,
                    kg_co2e=inp.amount,
                    detail=f"{inp.amount} kg CO2e released directly by the process",
                )
            ]

        factor = self.factors.get(inp.factor_key)
        if factor is None:
            raise KeyError(f"Unknown factor {inp.factor_key!r} for input {inp.name!r}")

        if inp.kind == "fuel":
            return self._process_fuel(inp, factor)
        return [self._process_single_factor(inp, factor)]

    def _process_fuel(self, inp: FlowInput, factor: Factor) -> list[Contribution]:
        """Fuel burned on-site: combustion -> Scope 1, supply chain -> Scope 3."""
        out = []
        for label, scope, per_unit in (
            ("combustion", SCOPE_1, factor.combustion),
            ("upstream", SCOPE_3, factor.upstream),
        ):
            if per_unit is not None:
                out.append(
                    Contribution(
                        name=f"{inp.name} ({label})",
                        scope=scope,
                        kg_co2e=inp.amount * per_unit,
                        detail=f"{inp.amount} {inp.unit} x {per_unit} kg CO2e/{factor.unit}",
                    )
                )
        return out

    def _process_single_factor(self, inp: FlowInput, factor: Factor) -> Contribution:
        if factor.value is None:
            raise ValueError(
                f"Factor {factor.key!r} has no single 'value'; it is a fuel factor"
            )
        return Contribution(
            name=inp.name,
            scope=_KIND_TO_SCOPE[inp.kind],
            kg_co2e=inp.amount * factor.value,
            detail=f"{inp.amount} {inp.unit} x {factor.value} kg CO2e/{factor.unit}",
        )
