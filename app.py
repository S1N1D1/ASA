"""
app.py - Entry point for the Acacus MNVR Manufacturing Relocation Simulator.

Run with:  streamlit run app.py

A decision-support simulator (not just a dashboard): the user changes assumptions
and evidence, the engine recalculates the financial, operational, logistics,
local-content and KPI results, and automatically recommends the relocation phase
(A / B / C) under the report's DMADV phase-gate logic.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.auth import check_password
from core.data_loader import load_project_data
from ui import pages
from ui import state as S

st.set_page_config(
    page_title="Acacus MNVR Relocation Simulator",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded",
)

_CSS = Path(__file__).parent / "assets" / "style.css"
if _CSS.exists():
    st.markdown(f"<style>{_CSS.read_text()}</style>", unsafe_allow_html=True)


@st.cache_data(show_spinner="Loading controlled data...")
def _load():
    return load_project_data()


PAGES = {
    "Executive Decision": pages.executive,
    "Scenario Inputs": pages.scenario_inputs,
    "Cost & Volume Model": pages.cost_volume,
    "KPI / CTQ Dashboard": pages.kpi_dashboard,
    "Phase-Gate Engine": pages.phase_gate,
    "Local Content & Trade": pages.local_content_page,
    "Financial Model": pages.financial_model,
    "Site Decision / TOPSIS": pages.site_decision,
    "Risk & FMEA": pages.risk_fmea,
    "Validation Register": pages.validation_register,
    "Export Summary": pages.export_summary,
}


def main():
    if not check_password():
        st.stop()

    try:
        data = _load()
    except FileNotFoundError as e:
        st.error(f"**Data file missing.** {e}")
        st.stop()
    except Exception as e:  # noqa: BLE001
        st.error(f"**Could not read Approved_data.xlsx.** {e}")
        st.info("Check that the workbook in data/ has the expected sheet names.")
        st.stop()

    with st.sidebar:
        st.markdown(
            "<div style='padding:6px 0 8px 0'>"
            "<div style='font-size:1.15rem;font-weight:800'>🛰️ Acacus MNVR</div>"
            "<div style='font-size:0.78rem;opacity:0.8;margin-top:-2px'>"
            "Relocation Feasibility Simulator</div></div>",
            unsafe_allow_html=True)
        page = st.radio("Navigate", list(PAGES.keys()), label_visibility="collapsed")
        S.sidebar_controls()
        if not data.source_ok:
            st.warning("Workbook values differ from the report anchors; "
                       "Base Case may not reproduce 475.04.")

    PAGES[page](data)


if __name__ == "__main__":
    main()
