"""Demo: cradle-to-gate PCF of ammonia (gas-based SMR).

Run from the project root:  python demo.py
"""

from lca import FootprintEngine, ProductSystem

engine = FootprintEngine.from_json("data/emission_factors.json")
system = ProductSystem.from_json("data/examples/ammonia_smr.json")
result = engine.calculate(system)

print(f"Product:        {system.product}")
print(f"Reference flow: {system.reference_flow} {system.reference_unit}")
print(f"Boundary:       cradle-to-gate\n")

print("Hotspot analysis (largest first):")
for c in result.top_contributors():
    share = c.kg_co2e / result.total * 100
    print(f"  {c.name:<40} {c.scope:<9} {c.kg_co2e:>9.1f} kg CO2e  ({share:4.1f}%)")
    print(f"  {'':40} trail: {c.detail}")

print("\nScope totals:")
for scope, value in result.scope_totals().items():
    print(f"  {scope:<9} {value:>9.1f} kg CO2e")

print(f"\nTOTAL: {result.per_reference_unit:.0f} kg CO2e per {system.reference_unit} {system.product}")
print("IEA benchmark band (gas-based SMR, cradle-to-gate): ~1600-2600 kg CO2e/t")
