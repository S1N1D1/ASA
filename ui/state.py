"""
state.py - Shared scenario state for the UI.

Holds the single ScenarioInputs in st.session_state, renders the global sidebar
controls (preset, volume, phase, key switches), and runs ONE model.evaluate()
per script run. Every page reads the resulting Evaluation, so the whole app is
consistent and there is no duplicated calculation.
"""
from __future__ import annotations

import streamlit as st

from core import model, config


_KEY = "scenario_inputs"
_EVID = "evidence_reg"
_FMEA = "fmea_risks"


def _ensure_state():
    if _KEY not in st.session_state:
        st.session_state[_KEY] = model.base_report_case()
    if _EVID not in st.session_state:
        from core import evidence
        st.session_state[_EVID] = evidence.default_register()
    if _FMEA not in st.session_state:
        from core import fmea
        st.session_state[_FMEA] = fmea.default_fmea()


def get_inputs() -> model.ScenarioInputs:
    _ensure_state()
    return st.session_state[_KEY]


def set_inputs(s: model.ScenarioInputs):
    st.session_state[_KEY] = s


def get_evidence():
    _ensure_state()
    return st.session_state[_EVID]


def get_fmea():
    _ensure_state()
    return st.session_state[_FMEA]


def apply_preset(name: str):
    """Load a preset and its tailored evidence/FMEA context."""
    ps = model.presets()
    if name in ps:
        set_inputs(ps[name])
        reg, risks = model.preset_context(name)
        if reg is not None:
            st.session_state[_EVID] = reg
            st.session_state[_FMEA] = risks
        else:
            from core import evidence, fmea
            st.session_state[_EVID] = evidence.default_register()
            st.session_state[_FMEA] = fmea.default_fmea()


def evaluate() -> model.Evaluation:
    """Run the engine once for the current state."""
    return model.evaluate(get_inputs(), evidence_reg=get_evidence(),
                          fmea_risks=get_fmea())


def sidebar_controls():
    """Global controls shown under the nav. Returns nothing; mutates state."""
    s = get_inputs()
    st.markdown("<hr style='margin:8px 0;border:none;border-top:1px solid rgba(255,255,255,0.15)'>",
                unsafe_allow_html=True)
    st.caption("SCENARIO")

    preset_names = list(model.presets().keys())
    chosen = st.selectbox("Preset", preset_names, index=0, key="preset_select")
    if st.button("Load preset", use_container_width=True):
        apply_preset(chosen)
        st.rerun()

    s.annual_volume = st.number_input(
        "Annual volume (units/yr)", min_value=0, max_value=100000,
        value=int(s.annual_volume), step=500)
    s.tested_phase = st.selectbox(
        "Phase to test", ["Phase A", "Phase B", "Phase C"],
        index=["Phase A", "Phase B", "Phase C"].index(s.tested_phase))

    set_inputs(s)
    tier = model.contract_tier(s.annual_volume)
    st.caption(f"Contract tier: **{tier}**  -  {config.TIER_PHASE_TRIGGER[tier]}")
