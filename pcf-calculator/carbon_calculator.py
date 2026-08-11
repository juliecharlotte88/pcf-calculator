"""
Product Carbon Footprint (PCF) Calculator - single-file version
===============================================================
Cradle-to-gate carbon footprint of a chemical product, broken down by
GHG Protocol scopes (1, 2, 3). Zero dependencies - just run:

    python3 carbon_calculator.py

The full multi-file project (with pytest tests, JSON database files and
examples) lives in the `pcf-calculator/` folder next to this one. This
file is a self-contained copy you can read, run and edit in one place.

Edit the AMMONIA system at the bottom (or add your own product) and
re-run to see the result.
"""

from dataclasses import dataclass

# ----------------------------------------------------------------------
# 1. EMISSION FACTORS  (kg CO2e per stated unit)
# ----------------------------------------------------------------------
# combustion -> Scope 1 (fuel burned on site)
# upstream   -> Scope 3 (well-to-tank: extraction, processing, delivery)
# value      -> single factor (materials, electricity, transport, steam)
# Sources: DEFRA 2025, IPCC 2006, EEA ~2024; a few are illustrative
# approximations. Replace with licensed data (ecoinvent) for real work.

EMISSION_FACTORS = {
    "natural_gas_eu":         {"unit": "GJ (LHV)", "combustion": 56.3, "upstream": 8.6,
                               "source": "DEFRA 2025 + WTT"},
    "diesel":                 {"unit": "GJ (LHV)", "combustion": 74.1, "upstream": 16.1,
                               "source": "IPCC 2006 + DEFRA WTT"},
    "hard_coal":              {"unit": "GJ (LHV)", "combustion": 94.6, "upstream": 10.0,
                               "source": "IPCC 2006; upstream approx."},
    "electricity_eu":         {"unit": "kWh", "value": 0.24, "source": "EEA ~2024"},
    "electricity_us":         {"unit": "kWh", "value": 0.37, "source": "EPA eGRID ~2023"},
    "electricity_cn":         {"unit": "kWh", "value": 0.55, "source": "approx. grid average"},
    "steam_from_natural_gas": {"unit": "GJ steam", "value": 72.0,
                               "source": "derived: NG boiler, 90% efficiency"},
    "transport_truck_hgv":    {"unit": "t.km", "value": 0.09, "source": "DEFRA 2025"},
    "transport_rail":         {"unit": "t.km", "value": 0.028, "source": "DEFRA 2025"},
    "transport_sea_tanker":   {"unit": "t.km", "value": 0.008, "source": "DEFRA 2025, approx."},
    "naphtha":                {"unit": "kg", "value": 0.62, "source": "illustrative"},
    "sodium_chloride":        {"unit": "kg", "value": 0.15, "source": "illustrative"},
    "sulfuric_acid":          {"unit": "kg", "value": 0.14, "source": "illustrative"},
}

# ----------------------------------------------------------------------
# 2. HOW INPUT KINDS MAP TO GHG PROTOCOL SCOPES
# ----------------------------------------------------------------------
#   material    -> Scope 3 (cradle-to-gate upstream)
#   electricity -> Scope 2 (purchased energy)
#   transport   -> Scope 3
#   fuel        -> combustion part to Scope 1, upstream part to Scope 3
#   direct      -> Scope 1 (amount is already kg CO2e released on site)
KIND_TO_SCOPE = {
    "material": "Scope 3",
    "electricity": "Scope 2",
    "transport": "Scope 3",
}


# ----------------------------------------------------------------------
# 3. DATA MODEL
# ----------------------------------------------------------------------
@dataclass
class FlowInput:
    """One input line in the bill of materials/energy of a product."""
    name: str
    kind: str                 # material | electricity | fuel | transport | direct
    amount: float             # per reference flow of product
    unit: str
    factor_key: str | None = None   # not needed for kind="direct"


@dataclass
class ProductSystem:
    """A cradle-to-gate inventory for one product, per reference flow."""
    product: str
    reference_flow: float     # e.g. 1.0
    reference_unit: str       # e.g. "t"
    inputs: list[FlowInput]


@dataclass
class Contribution:
    """One emission line item in the result, with an audit trail."""
    name: str
    scope: str
    kg_co2e: float
    detail: str


# ----------------------------------------------------------------------
# 4. CALCULATION ENGINE
# ----------------------------------------------------------------------
def calculate(system: ProductSystem) -> list[Contribution]:
    """Map every input to its scope and compute its kg CO2e."""
    contributions = []

    for inp in system.inputs:
        if inp.kind == "direct":
            contributions.append(Contribution(
                inp.name, "Scope 1", inp.amount,
                "released directly by the process"))
            continue

        if inp.factor_key not in EMISSION_FACTORS:
            raise KeyError(f"Unknown factor {inp.factor_key!r} for input {inp.name!r}")
        factor = EMISSION_FACTORS[inp.factor_key]

        if inp.kind == "fuel":
            # split: combustion -> Scope 1, upstream (WTT) -> Scope 3
            for label, scope in (("combustion", "Scope 1"), ("upstream", "Scope 3")):
                if label in factor:
                    per_unit = factor[label]
                    contributions.append(Contribution(
                        f"{inp.name} ({label})", scope, inp.amount * per_unit,
                        f"{inp.amount} {inp.unit} x {per_unit} kg CO2e/{factor['unit']}"))
        else:
            contributions.append(Contribution(
                inp.name, KIND_TO_SCOPE[inp.kind], inp.amount * factor["value"],
                f"{inp.amount} {inp.unit} x {factor['value']} kg CO2e/{factor['unit']}"))

    return contributions


# ----------------------------------------------------------------------
# 5. REPORTING
# ----------------------------------------------------------------------
def report(system: ProductSystem) -> None:
    contributions = calculate(system)
    total = sum(c.kg_co2e for c in contributions)
    per_unit = total / system.reference_flow

    print(f"Product:        {system.product}")
    print(f"Reference flow: {system.reference_flow} {system.reference_unit}")
    print(f"Boundary:       cradle-to-gate\n")

    print("Hotspot analysis (largest first):")
    for c in sorted(contributions, key=lambda c: c.kg_co2e, reverse=True):
        share = c.kg_co2e / total * 100
        print(f"  {c.name:<40} {c.scope:<9} {c.kg_co2e:>9.1f} kg CO2e  ({share:4.1f}%)")
        print(f"  {'':40} trail: {c.detail}")

    print("\nScope totals:")
    for scope in ("Scope 1", "Scope 2", "Scope 3"):
        value = sum(c.kg_co2e for c in contributions if c.scope == scope)
        print(f"  {scope:<9} {value:>9.1f} kg CO2e")

    print(f"\nTOTAL: {per_unit:.0f} kg CO2e per {system.reference_unit} {system.product}")
    return per_unit


# ----------------------------------------------------------------------
# 6. EXAMPLE: AMMONIA FROM NATURAL GAS (SMR), 1 tonne, cradle-to-gate
# ----------------------------------------------------------------------
# ~33 GJ natural gas per t NH3 including feedstock (IEA Ammonia
# Technology Roadmap typical value). In SMR the feedstock carbon leaves
# the plant as process CO2, so counting all natural gas as combusted
# still gives the correct Scope 1 total (carbon balance).
AMMONIA = ProductSystem(
    product="Ammonia",
    reference_flow=1.0,
    reference_unit="t",
    inputs=[
        FlowInput("Natural gas (feedstock + fuel)", "fuel", 33.0, "GJ (LHV)", "natural_gas_eu"),
        FlowInput("Grid electricity (imported)", "electricity", 80.0, "kWh", "electricity_eu"),
    ],
)


if __name__ == "__main__":
    per_tonne = report(AMMONIA)

    # Built-in sanity check: gas-based SMR ammonia should land in the
    # IEA benchmark band of ~1600-2600 kg CO2e per t NH3.
    print("\nBenchmark check (IEA band for gas-based SMR: 1600-2600 kg CO2e/t):",
          "PASS" if 1600 <= per_tonne <= 2600 else "FAIL")
