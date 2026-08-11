"""Tests for the core engine, including validation against the
IEA Ammonia Technology Roadmap benchmark band for gas-based SMR."""

from pathlib import Path

import pytest

from lca import FlowInput, FootprintEngine, ProductSystem

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture
def engine() -> FootprintEngine:
    return FootprintEngine.from_json(DATA_DIR / "emission_factors.json")


def make_system(inputs: list[FlowInput]) -> ProductSystem:
    return ProductSystem(product="test", reference_flow=1.0, reference_unit="t", inputs=inputs)


class TestScopeMapping:
    def test_material_is_scope_3(self, engine):
        system = make_system(
            [FlowInput("Naphtha", "material", 100.0, "kg", "naphtha")]
        )
        result = engine.calculate(system)
        assert result.scope_totals()["Scope 3"] == pytest.approx(100.0 * 0.62)
        assert result.total == pytest.approx(62.0)

    def test_electricity_is_scope_2(self, engine):
        system = make_system(
            [FlowInput("Grid power", "electricity", 1000.0, "kWh", "electricity_eu")]
        )
        result = engine.calculate(system)
        assert result.scope_totals()["Scope 2"] == pytest.approx(1000.0 * 0.24)

    def test_direct_emission_is_scope_1(self, engine):
        system = make_system(
            [FlowInput("Process CO2", "direct", 500.0, "kg CO2e")]
        )
        result = engine.calculate(system)
        assert result.scope_totals()["Scope 1"] == pytest.approx(500.0)

    def test_fuel_splits_combustion_scope1_upstream_scope3(self, engine):
        system = make_system(
            [FlowInput("Natural gas", "fuel", 2.0, "GJ (LHV)", "natural_gas_eu")]
        )
        result = engine.calculate(system)
        totals = result.scope_totals()
        assert totals["Scope 1"] == pytest.approx(2.0 * 56.3)  # combustion
        assert totals["Scope 3"] == pytest.approx(2.0 * 8.6)  # upstream
        assert totals["Scope 2"] == pytest.approx(0.0)

    def test_transport_is_scope_3(self, engine):
        system = make_system(
            [FlowInput("Truck freight", "transport", 250.0, "t.km", "transport_truck_hgv")]
        )
        result = engine.calculate(system)
        assert result.scope_totals()["Scope 3"] == pytest.approx(250.0 * 0.09)


class TestValidation:
    def test_unknown_factor_raises(self, engine):
        system = make_system(
            [FlowInput("Mystery", "material", 1.0, "kg", "does_not_exist")]
        )
        with pytest.raises(KeyError):
            engine.calculate(system)

    def test_invalid_input_kind_raises(self):
        with pytest.raises(ValueError, match="kind must be one of"):
            FlowInput("Bad", "magic", 1.0, "kg", "naphtha")

    def test_non_direct_input_requires_factor_key(self):
        with pytest.raises(ValueError, match="factor_key is required"):
            FlowInput("No factor", "material", 1.0, "kg")

    def test_contributions_have_audit_trail(self, engine):
        system = make_system(
            [FlowInput("Natural gas", "fuel", 2.0, "GJ (LHV)", "natural_gas_eu")]
        )
        result = engine.calculate(system)
        assert all(c.detail for c in result.contributions)


class TestAmmoniaBenchmark:
    """Gas-based SMR ammonia should land in the IEA benchmark band of
    roughly 1.6-2.6 t CO2e per t NH3 (cradle-to-gate, incl. upstream gas).
    This is the test that proves the model is physically sensible."""

    def test_ammonia_total_within_iea_band(self, engine):
        system = ProductSystem.from_json(DATA_DIR / "examples" / "ammonia_smr.json")
        result = engine.calculate(system)
        assert 1600.0 <= result.per_reference_unit <= 2600.0

    def test_ammonia_dominated_by_scope_1(self, engine):
        system = ProductSystem.from_json(DATA_DIR / "examples" / "ammonia_smr.json")
        totals = engine.calculate(system).scope_totals()
        assert totals["Scope 1"] > totals["Scope 2"] + totals["Scope 3"]


class TestQuicklimeBenchmark:
    """Gas-fired quicklime: process CO2 from calcination stoichiometry
    (CaCO3 -> CaO + CO2) dominates; total sits in the typical published band."""

    def test_quicklime_total_within_band(self, engine):
        system = ProductSystem.from_json(DATA_DIR / "examples" / "quicklime.json")
        result = engine.calculate(system)
        assert 900.0 <= result.per_reference_unit <= 1300.0

    def test_quicklime_scope_1_dominates(self, engine):
        system = ProductSystem.from_json(DATA_DIR / "examples" / "quicklime.json")
        result = engine.calculate(system)
        scope_1 = result.scope_totals()["Scope 1"]
        assert scope_1 / result.total > 0.9
