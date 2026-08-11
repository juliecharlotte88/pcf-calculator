# PCF Calculator — Product Carbon Footprint for Chemical Products

An open-source **cradle-to-gate product carbon footprint (PCF) calculator** for
chemical products, built in Python. It computes Scope 1, 2 and 3 emissions per
unit of product, following the logic of **ISO 14067**, the **GHG Protocol**, and
the **TfS (Together for Sustainability) PCF Guideline** used in the chemical
industry.

> Built as a portfolio project by a chemical engineering graduate to connect
> process engineering fundamentals with practical climate-reporting needs
> (e.g. EU CBAM, customer PCF requests, Scope 3 accounting).

---

## Features

- **Interactive dashboard** (`app.py`, Streamlit) — load an example or build your
  own product system; get Scope 1/2/3 breakdown, hotspot chart, audit trail
  and benchmark check
- **Emission factor database** (JSON) — fuels, grid electricity, steam,
  transport and raw materials, each with a source and a data-quality rating
- **Scope-aware calculation engine** — automatic GHG Protocol mapping:
  - **Scope 1**: direct process emissions + on-site fuel combustion
  - **Scope 2**: purchased electricity and steam
  - **Scope 3**: upstream materials, fuel supply chain (well-to-tank), transport
- **Audit trail** — every line item keeps its calculation trail for traceability
- **Hotspot analysis** — contributions ranked by size
- **Validated example** — natural-gas SMR ammonia, checked against the
  IEA Ammonia Technology Roadmap benchmark band (~1.6–2.6 t CO₂e/t NH₃)

## Quick start

```bash
cd pcf-calculator

# one-time setup: isolated environment + dependencies
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest

# run the interactive dashboard  ->  http://localhost:8501
.venv/bin/streamlit run app.py

# run the CLI example
.venv/bin/python demo.py

# run the test suite (includes benchmark validation)
.venv/bin/pytest -v
```

## Example output

```
TOTAL: 2161 kg CO2e per t Ammonia
Scope 1  1857.9 kg CO2e   (natural gas combustion / process CO2)
Scope 2    19.2 kg CO2e   (imported electricity)
Scope 3   283.8 kg CO2e   (upstream natural gas supply)
```

This sits inside the IEA benchmark band for gas-based SMR ammonia —
the test suite asserts it stays there.

## Project structure

```
pcf-calculator/
├── app.py                        # Streamlit dashboard
├── carbon_calculator.py          # single-file version (zero dependencies)
├── demo.py                       # CLI example
├── requirements.txt              # dashboard dependency
├── conftest.py                   # puts project root on sys.path for pytest
├── data/
│   ├── emission_factors.json     # factors + sources + data-quality rating
│   └── examples/                 # worked systems (ammonia SMR, quicklime)
├── lca/
│   ├── models.py                 # ProductSystem, FlowInput
│   └── engine.py                 # scope mapping + calculation
└── tests/test_engine.py          # 13 tests incl. benchmark validation
```

## Methodology notes

- **Fuel split**: fuels carry two factors — *combustion* (→ Scope 1) and
  *upstream/well-to-tank* (→ Scope 3), so Scope 3 is not understated.
- **SMR carbon balance**: in steam methane reforming, feedstock carbon leaves
  as process CO₂, so total natural gas is counted as combusted; the Scope 1
  total is unaffected and correct.
- **Data quality**: factors carry a 1–5 pedigree-style rating, intended to seed
  Monte Carlo uncertainty analysis in a later phase.
- **Sources**: DEFRA 2025, IPCC 2006, EEA (~2024); some material factors are
  illustrative approximations. Replace with licensed data (ecoinvent, Sphera)
  for commercial studies.

## Roadmap

- [ ] **Phase 2** — co-product allocation (mass / energy / economic), showcased
      with chlor-alkali (NaOH + Cl₂ + H₂)
- [ ] **Phase 3** — Streamlit dashboard (built — deploy free via Streamlit Community Cloud)
- [ ] **Phase 4** — one-click Excel/PDF report export
- [ ] **Phase 5** — Monte Carlo uncertainty + sensitivity (tornado) analysis

## Single-file version

`carbon_calculator.py` (repo root) is a self-contained version of this tool —
zero dependencies, runs with plain `python3 carbon_calculator.py`, no setup.
The `lca/` package is the structured, tested version used for real work.

## Disclaimer

For learning and portfolio purposes. Emission factors are public or
illustrative values; do not use for regulatory reporting (e.g. CBAM
declarations) without verified, licensed datasets.
