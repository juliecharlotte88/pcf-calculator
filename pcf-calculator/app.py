"""Streamlit dashboard for the PCF calculator.

Run locally:   streamlit run app.py
Deploy free:   push this repo to GitHub, then deploy at share.streamlit.io
"""

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from lca import FlowInput, FootprintEngine, ProductSystem

DATA_DIR = Path(__file__).parent / "data"
INPUT_KINDS = ["material", "electricity", "fuel", "transport", "direct"]


@st.cache_data
def load_factor_db() -> tuple[pd.DataFrame, list[str]]:
    raw = json.loads((DATA_DIR / "emission_factors.json").read_text())
    rows = [
        {
            "key": key,
            "name": f["name"],
            "unit": f["unit"],
            "kg CO2e/unit": f.get("value", f.get("combustion")),
            "upstream kg CO2e/unit": f.get("upstream"),
            "source": f.get("source", ""),
            "data quality (1-5)": f.get("data_quality", ""),
        }
        for key, f in raw["factors"].items()
    ]
    return pd.DataFrame(rows), sorted(raw["factors"])


@st.cache_data
def load_examples() -> dict[str, dict]:
    return {
        data["product"]: data
        for path in sorted((DATA_DIR / "examples").glob("*.json"))
        for data in [json.loads(path.read_text())]
    }


@st.cache_resource
def get_engine() -> FootprintEngine:
    return FootprintEngine.from_json(DATA_DIR / "emission_factors.json")


st.set_page_config(page_title="PCF Calculator", page_icon="🏭", layout="wide")

factors_df, factor_keys = load_factor_db()
examples = load_examples()
engine = get_engine()

st.title("🏭 Product Carbon Footprint Calculator")
st.caption(
    "Cradle-to-gate PCF for chemical products · Scope 1/2/3 breakdown · "
    "ISO 14067 / TfS PCF Guideline logic"
)

tab_calc, tab_factors, tab_method = st.tabs(
    ["🧮 Calculator", "📚 Emission factors", "📖 Methodology"]
)

with tab_calc:
    choice = st.selectbox("Load an example product", ["(start blank)", *examples])

    # Reload the editor whenever a different example is picked.
    if choice != st.session_state.get("loaded"):
        st.session_state["loaded"] = choice
        st.session_state["version"] = st.session_state.get("version", 0) + 1
    version = st.session_state.get("version", 0)

    if choice == "(start blank)":
        initial_rows = pd.DataFrame(
            [
                {
                    "name": "Natural gas",
                    "kind": "fuel",
                    "amount": 1.0,
                    "unit": "GJ (LHV)",
                    "factor_key": "natural_gas_eu",
                }
            ]
        )
    else:
        initial_rows = pd.DataFrame(examples[choice]["inputs"])

    col1, col2, col3 = st.columns([2, 1, 1])
    product = col1.text_input(
        "Product name",
        value=examples[choice]["product"] if choice != "(start blank)" else "My product",
        key=f"product_{version}",
    )
    ref_flow = col2.number_input(
        "Reference flow", value=1.0, min_value=1e-6, key=f"flow_{version}"
    )
    ref_unit = col3.text_input("Reference unit", value="t", key=f"unit_{version}")

    st.markdown("##### Inputs per reference flow")
    edited = st.data_editor(
        initial_rows,
        key=f"editor_{version}",
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "name": st.column_config.TextColumn("Input", required=True),
            "kind": st.column_config.SelectboxColumn(
                "Kind",
                options=INPUT_KINDS,
                required=True,
                help="material/electricity/transport -> upstream scopes; fuel -> split; direct -> Scope 1",
            ),
            "amount": st.column_config.NumberColumn(
                "Amount", min_value=0.0, required=True
            ),
            "unit": st.column_config.TextColumn("Unit"),
            "factor_key": st.column_config.SelectboxColumn(
                "Emission factor",
                options=factor_keys,
                help="Not needed for kind = direct (amount is then kg CO2e emitted on site)",
            ),
        },
    )

    if st.button("Calculate footprint", type="primary"):
        inputs, errors = [], []
        for i, row in edited.iterrows():
            name = str(row.get("name") or "").strip()
            if not name:
                continue
            kind = row.get("kind")
            factor_key = row.get("factor_key")
            if pd.isna(factor_key):
                factor_key = None
            if kind != "direct" and factor_key is None:
                errors.append(
                    f"Row {i + 1} ({name}): choose an emission factor, or use kind 'direct'."
                )
                continue
            try:
                inputs.append(
                    FlowInput(
                        name=name,
                        kind=kind,
                        amount=float(row.get("amount") or 0.0),
                        unit=str(row.get("unit") or ""),
                        factor_key=factor_key,
                    )
                )
            except ValueError as exc:
                errors.append(f"Row {i + 1}: {exc}")

        if not inputs and not errors:
            errors.append("Add at least one input row.")

        for error in errors:
            st.error(error)

        if inputs and not errors:
            system = ProductSystem(
                product=product,
                reference_flow=ref_flow,
                reference_unit=ref_unit,
                inputs=inputs,
            )
            result = engine.calculate(system)
            per_unit = result.per_reference_unit

            st.subheader(f"{per_unit:,.0f} kg CO₂e per {ref_unit} {product}")

            totals = result.scope_totals()
            c1, c2, c3 = st.columns(3)
            c1.metric("Scope 1 — direct + combustion", f"{totals['Scope 1']:,.0f} kg")
            c2.metric("Scope 2 — purchased energy", f"{totals['Scope 2']:,.0f} kg")
            c3.metric("Scope 3 — upstream", f"{totals['Scope 3']:,.0f} kg")

            contrib = pd.DataFrame(
                [
                    {
                        "Input": c.name,
                        "Scope": c.scope,
                        "kg CO2e": round(c.kg_co2e, 1),
                        "Calculation trail": c.detail,
                    }
                    for c in result.top_contributors()
                ]
            )
            st.markdown("##### Hotspot analysis")
            st.bar_chart(contrib, x="Input", y="kg CO2e", color="Scope")

            st.markdown("##### Audit trail")
            st.dataframe(contrib, use_container_width=True, hide_index=True)

            benchmark = examples.get(choice, {}).get("benchmark")
            if benchmark:
                message = (
                    f"{benchmark['label']}: "
                    f"{benchmark['low']:,.0f}-{benchmark['high']:,.0f} {benchmark['unit']}"
                )
                if benchmark["low"] <= per_unit <= benchmark["high"]:
                    st.success(f"✅ Within benchmark — {message}")
                else:
                    st.warning(f"⚠️ Outside benchmark — {message}")

with tab_factors:
    st.markdown("Emission factor database (kg CO2e per stated unit).")
    st.dataframe(factors_df, use_container_width=True, hide_index=True)

with tab_method:
    st.markdown(
        """
**Boundary:** cradle-to-gate, per reference flow of product.

**Scope mapping (GHG Protocol):**

| Input kind | Scope |
|---|---|
| `direct` (process emissions, e.g. calcination CO₂) | Scope 1 |
| `fuel` — combustion part | Scope 1 |
| `fuel` — upstream / well-to-tank part | Scope 3 |
| `electricity`, purchased steam | Scope 2 |
| `material`, `transport` | Scope 3 |

**SMR note:** in steam methane reforming, feedstock carbon leaves the plant as
process CO₂, so total natural gas is counted as combusted — the Scope 1 total
is correct by carbon balance.

**Data sources:** DEFRA 2025, IPCC 2006, EEA (~2024); some material factors are
illustrative. Replace with licensed data (ecoinvent, Sphera) for commercial studies.

Built with Python + Streamlit.
"""
    )

st.caption(
    "Educational/portfolio tool — not for regulatory reporting without verified datasets."
)
