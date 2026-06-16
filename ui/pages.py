"""
pages.py - All simulator pages.

Every page calls ui.state.evaluate() to get the single shared Evaluation, then
renders. No page recomputes a cost, KPI, gate, or financial number.

Pages:
  Executive Decision | Scenario Inputs | Cost & Volume Model | KPI / CTQ Dashboard
  Phase-Gate Engine | Local Content & Trade | Financial Model | Site Decision (TOPSIS)
  Risk & FMEA | Validation Register | Export Summary
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import config, model, costing, local_content, kpis as kpi_mod, export
from core import evidence as ev_mod
from core.gates import GateStatus
from ui import components as C
from ui import charts
from ui import state as S


# ==========================================================================
# 1. EXECUTIVE DECISION
# ==========================================================================
def executive(_data):
    ev = S.evaluate()
    r = ev.recommendation
    C.page_header("Management summary", "Executive Decision",
                  "One-screen readout of the recommended phase, the cost and KPI position, "
                  "and the actions required to unlock the next phase.")

    if ev.validation_errors:
        C.note("Input check: " + " ".join(ev.validation_errors), "warn")

    C.decision_banner(r.headline, r.rationale, r.recommended_status)

    # Phase status chips
    c1, c2, c3 = st.columns(3)
    with c1:
        C.phase_chip("Phase A - Jordan assembly",
                     "Recommended" if r.recommended_phase == "Phase A" and r.recommended_status == GateStatus.GO
                     else ("Conditional" if r.recommended_phase == "Phase A" else
                           ev.gates["Phase A"].decision.value))
    with c2:
        C.phase_chip("Phase B - In-house PCBA", r.phase_b_status)
    with c3:
        C.phase_chip("Phase C - Deeper integration", r.phase_c_status)

    st.write("")
    # Headline metrics
    cost, fin, lc = ev.cost, ev.finance, ev.local
    m = st.columns(4)
    with m[0]:
        C.metric_card("Jordan landed cost", f"${cost.absorbed_standard_cost:,.2f}",
                      f"{cost.delta_standard:+.2f} vs China",
                      "Standard-cost base view",
                      config.THEME["fail"] if cost.delta_standard > 0 else config.THEME["pass"])
    with m[1]:
        C.metric_card("Cost vs China baseline", f"${cost.china_baseline:,.2f}",
                      f"{ev.inputs.annual_volume:,} units - {ev.tier} tier", "Baseline reference")
    with m[2]:
        oee = next((k for k in ev.kpi_statuses if k.key == "oee"), None)
        C.metric_card("OEE", kpi_mod.fmt_value(oee.value, "%") if oee else "-",
                      oee.status if oee else "", "Target >=75% Yr1 / 85% Yr3",
                      oee.color if oee else None)
    with m[3]:
        C.metric_card("Local content", f"{lc.lva_pct*100:.0f}%",
                      f"DZ {lc.dz_status} / GAFTA {lc.gafta_status}",
                      f"{ev.inputs.tested_phase} (assembly-only at A)",
                      config.THEME["pass"] if lc.lva_pct >= config.TRADE["dz_threshold"]
                      else config.THEME["warn"])

    m2 = st.columns(4)
    kc = ev.kpi_summary["counts"]
    with m2[0]:
        C.metric_card("Lead time (Jordan)",
                      kpi_mod.fmt_value(next(k.value for k in ev.kpi_statuses if k.key == "lead_jordan"), "days"),
                      "Target <=5 / acc <=7 days")
    with m2[1]:
        C.metric_card("Financial result (NPV)",
                      f"${fin.npv:,.0f}" if fin.npv is not None else "n/a",
                      "Meets hurdle" if fin.meets_hurdle else "Below hurdle",
                      f"at {fin.discount_rate*100:.0f}% over {fin.horizon_years} yrs",
                      config.THEME["pass"] if fin.meets_hurdle else config.THEME["fail"])
    with m2[2]:
        C.metric_card("KPI status", f"{kc['Pass']} pass / {kc['Fail']} fail",
                      f"{kc['Warning']} warning, {kc['Missing']} missing")
    with m2[3]:
        conf = ev.evidence_summary["confidence"]
        C.metric_card("Evidence confidence", ev_mod.confidence_label(conf),
                      f"{ev.evidence_summary['counts'].get('Confirmed',0)}/{ev.evidence_summary['total']} confirmed")

    st.write("")
    left, right = st.columns(2)
    with left:
        st.markdown("##### Main blockers to the next phase")
        if r.main_blockers:
            for b in r.main_blockers:
                st.markdown(f"- {b}")
        else:
            st.markdown("- None - the next phase has no critical blocker under this scenario.")
        if r.critical_kpis_failed:
            st.markdown("##### Critical KPIs failing")
            for k in r.critical_kpis_failed:
                st.markdown(f"- {k}")
    with right:
        st.markdown("##### Required next actions")
        if r.corrective_actions:
            for a in r.corrective_actions:
                st.markdown(f"- {a}")
        else:
            st.markdown("- Confirm signed evidence for the modelled checks before committing capital.")

    C.note("The relocation is conditionally positive. Phase A is the practical entry "
           "point on lead time and continuity; Phase B requires committed volume, "
           "SMT/PCBA evidence and a written customs ruling; Phase C follows only after "
           "broader integration and demand maturity. All outputs are provisional until "
           "evidence is confirmed.", "note")


# ==========================================================================
# 2. SCENARIO INPUTS
# ==========================================================================
def scenario_inputs(_data):
    s = S.get_inputs()
    C.page_header("Assumptions", "Scenario Inputs",
                  "Change any assumption and every downstream result - cost, KPIs, "
                  "local content, financials, and the phase recommendation - recalculates.")

    tabs = st.tabs(["Cost build-up", "Logistics & trade", "KPIs / CTQs",
                    "Financials", "Evidence flags"])

    with tabs[0]:
        c = st.columns(2)
        s.bom_cost = c[0].number_input("BOM / material cost (USD/unit)", 0.0, 2000.0,
                                       float(s.bom_cost), 1.0)
        s.scrap_pct = c[1].number_input("Scrap allowance (%)", 0.0, 0.2,
                                        float(s.scrap_pct), 0.005, format="%.3f")
        s.direct_labour = c[0].number_input("Direct labour (USD/unit)", 0.0, 100.0,
                                            float(s.direct_labour), 0.1)
        s.mfg_overhead = c[1].number_input("Manufacturing overhead (USD/unit)", 0.0, 200.0,
                                           float(s.mfg_overhead), 0.1)
        s.inbound_freight = c[0].number_input("Inbound freight - sea (USD/unit)", 0.0, 100.0,
                                              float(s.inbound_freight), 0.1)
        s.outbound_freight = c[1].number_input("Outbound freight (USD/unit)", 0.0, 100.0,
                                               float(s.outbound_freight), 0.1)
        s.fixed_overhead_year = c[0].number_input("Annual fixed overhead (USD/yr)", 0.0,
                                                  5_000_000.0, float(s.fixed_overhead_year), 10000.0)
        C.note("Base Report Case defaults reproduce the report's USD 475.04 Jordan landed "
               "cost and the +USD 7.90 (1.7%) premium exactly.", "note")

    with tabs[1]:
        c = st.columns(2)
        s.air_bridge_on = c[0].toggle("Activate air-bridge scenario", value=s.air_bridge_on,
                                      help="Sea is the default base mode. Air is a separate "
                                           "premium added only when this is on.")
        s.air_share = c[1].slider("Air share of units", 0.0, 1.0, float(s.air_share), 0.05,
                                  disabled=not s.air_bridge_on)
        s.air_premium_per_unit = c[0].number_input("Air premium (USD/unit)", 0.0, 50.0,
                                                   float(s.air_premium_per_unit), 0.1,
                                                   disabled=not s.air_bridge_on)
        st.markdown("**Trade & tax**")
        c2 = st.columns(2)
        s.dz_benefit_on = c2[0].toggle("Claim Development-Zone 5% rate", value=s.dz_benefit_on)
        s.gafta_benefit_on = c2[1].toggle("Claim GAFTA duty-free", value=s.gafta_benefit_on)
        s.customs_ruling_confirmed = c2[0].toggle("Customs ruling confirmed",
                                                  value=s.customs_ruling_confirmed)
        if s.tested_phase == "Phase A":
            s.add_validated_local_items = c2[1].toggle("Add validated local items (Phase A)",
                                                       value=s.add_validated_local_items)
            if s.add_validated_local_items:
                s.extra_local_value_usd = st.number_input(
                    "Validated local value added (USD/unit)", 0.0, 200.0,
                    float(s.extra_local_value_usd), 1.0)

    with tabs[2]:
        st.caption("These drive the live KPI dashboard and the gate engine. "
                   "OEE is computed from availability x performance x quality.")
        k = dict(s.kpi_values)
        c = st.columns(3)
        k["availability"] = c[0].slider("Availability", 0.5, 1.0, float(k.get("availability", 0.91)), 0.005)
        k["performance"] = c[1].slider("Performance", 0.5, 1.0, float(k.get("performance", 0.92)), 0.005)
        k["quality_rate"] = c[2].slider("Quality rate", 0.5, 1.0, float(k.get("quality_rate", 0.978)), 0.005)
        st.caption(f"-> OEE = {k['availability']*k['performance']*k['quality_rate']*100:.1f}%")
        c = st.columns(3)
        k["smt_fpy"] = c[0].slider("SMT first-pass yield", 0.8, 1.0, float(k.get("smt_fpy", 0.96)), 0.005)
        k["bga_voiding"] = c[1].slider("BGA voiding", 0.0, 0.5, float(k.get("bga_voiding", 0.18)), 0.01)
        k["otif"] = c[2].slider("OTIF", 0.7, 1.0, float(k.get("otif", 0.95)), 0.005)
        c = st.columns(3)
        k["lead_jordan"] = c[0].number_input("Jordan lead time (days)", 0.0, 30.0, float(k.get("lead_jordan", 5.0)), 0.5)
        k["lead_saudi"] = c[1].number_input("Saudi lead time (days)", 0.0, 30.0, float(k.get("lead_saudi", 7.0)), 0.5)
        k["uae_stockout"] = c[2].number_input("UAE stock-out days", 0.0, 30.0, float(k.get("uae_stockout", 0.0)), 1.0)
        c = st.columns(3)
        k["field_defect_ppm"] = c[0].number_input("Field defect rate (ppm)", 0.0, 50000.0, float(k.get("field_defect_ppm", 4000.0)), 100.0)
        k["rework_rate"] = c[1].slider("Rework rate", 0.0, 0.2, float(k.get("rework_rate", 0.04)), 0.005)
        k["scrap_rate"] = c[2].slider("Scrap rate", 0.0, 0.1, float(k.get("scrap_rate", 0.02)), 0.005)
        c = st.columns(3)
        k["certification"] = c[0].slider("Certification first-pass", 0.0, 1.0, float(k.get("certification", 1.0)), 0.05)
        k["ip_exposure"] = c[1].number_input("IP exposure count", 0, 10, int(k.get("ip_exposure", 1)), 1)
        k["burn_in_fail"] = c[2].slider("Burn-in failure rate", 0.0, 0.2, float(k.get("burn_in_fail", 0.02)), 0.005)
        c = st.columns(3)
        k["min_batch"] = c[0].number_input("Min economic batch (units)", 1.0, 2000.0, float(k.get("min_batch", 100.0)), 10.0)
        k["variant_readiness"] = c[1].number_input("Variant readiness (months)", 0.0, 24.0, float(k.get("variant_readiness", 3.0)), 0.5)
        k["warranty_response"] = c[2].number_input("Warranty response (days)", 0.0, 30.0, float(k.get("warranty_response", 5.0)), 0.5)
        s.kpi_values = k

    with tabs[3]:
        c = st.columns(2)
        s.selling_price = c[0].number_input("Selling price (USD/unit)", 0.0, 2000.0, float(s.selling_price), 5.0)
        s.discount_rate = c[1].number_input("Discount rate", 0.0, 0.5, float(s.discount_rate), 0.01)
        s.capex = c[0].number_input("CAPEX (USD)", 0.0, 10_000_000.0, float(s.capex), 50000.0)
        s.horizon_years = int(c[1].number_input("Planning horizon (years)", 1, 15, int(s.horizon_years), 1))
        s.warranty_pct = c[0].number_input("Warranty provision (% of price)", 0.0, 0.1, float(s.warranty_pct), 0.001, format="%.4f")
        C.note("Financial assumptions are design-basis placeholders, clearly labelled as such "
               "throughout - not booked figures.", "note")

    with tabs[4]:
        st.caption("Equipment / stability flags read by the phase-gate engine.")
        c = st.columns(3)
        s.smt_equipment_ready = c[0].toggle("SMT/PCBA equipment ready", value=s.smt_equipment_ready)
        s.phase_b_stable = c[1].toggle("Phase B performance stable", value=s.phase_b_stable)
        s.site = c[2].selectbox("Selected site", model.SITES,
                                index=model.SITES.index(s.site) if s.site in model.SITES else 4)

    S.set_inputs(s)

    # Live mini-readout so the user sees the effect immediately
    ev = S.evaluate()
    st.markdown("##### Live result")
    cc = st.columns(4)
    cc[0].metric("Jordan landed", f"${ev.cost.absorbed_standard_cost:,.2f}",
                 f"{ev.cost.delta_standard:+.2f} vs China")
    cc[1].metric("Recommended phase", ev.recommendation.recommended_phase)
    cc[2].metric("Phase B", ev.recommendation.phase_b_status)
    cc[3].metric("KPIs passing", f"{ev.kpi_summary['counts']['Pass']}/{ev.kpi_summary['total']}")


# ==========================================================================
# 3. COST & VOLUME MODEL
# ==========================================================================
def cost_volume(_data):
    ev = S.evaluate()
    cost = ev.cost
    C.page_header("Cost engine", "Cost & Volume Model",
                  "The layered landed-cost build-up, the China-to-Jordan cost bridge, and "
                  "the volume sensitivity that is the report's central cost finding.")

    cc = st.columns(4)
    cc[0].metric("China baseline", f"${cost.china_baseline:,.2f}")
    cc[1].metric("Jordan standard landed", f"${cost.absorbed_standard_cost:,.2f}",
                 f"{cost.delta_standard:+.2f}")
    cc[2].metric("Premium %", f"{(cost.delta_standard/cost.china_baseline)*100:.1f}%")
    cc[3].metric("Full-overhead at volume", f"${cost.full_overhead_at_volume:,.2f}",
                 f"{cost.delta_full_overhead:+.2f} at {ev.inputs.annual_volume:,} units")

    st.markdown("##### Cost bridge: China baseline to Jordan landed")
    st.plotly_chart(charts.cost_bridge(cost.bridge, cost.china_baseline,
                                       cost.absorbed_standard_cost),
                    use_container_width=True)
    C.section_caption("Four layers move the result: Jordan adds labour, start-up overhead and "
                      "inbound freight, but saves on the outbound leg. The premium is the residual "
                      "of offsetting effects - a close case decided by non-cost factors.")

    st.markdown("##### Layered build-up")
    rows = []
    for key, label, china, jordan in config.COST_LAYERS:
        used = {"material": cost.bom, "scrap": cost.scrap, "labour": cost.labour,
                "overhead": cost.overhead, "inbound": cost.inbound,
                "outbound": cost.outbound, "warranty": cost.warranty}.get(key, jordan)
        rows.append({"Cost layer": label, "China CM (USD)": f"{china:,.2f}",
                     "Jordan in-house (USD)": f"{used:,.2f}",
                     "Difference": f"{used-china:+.2f}"})
    if cost.air_premium:
        rows.append({"Cost layer": "Air-bridge premium", "China CM (USD)": "0.00",
                     "Jordan in-house (USD)": f"{cost.air_premium:,.2f}",
                     "Difference": f"{cost.air_premium:+.2f}"})
    rows.append({"Cost layer": "Landed COGS", "China CM (USD)": f"{cost.china_baseline:,.2f}",
                 "Jordan in-house (USD)": f"{cost.absorbed_standard_cost:,.2f}",
                 "Difference": f"{cost.delta_standard:+.2f}"})
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.markdown("##### Volume sensitivity (full fixed-overhead absorption)")
    curve = costing.volume_curve(cost.variable_unit_cost, ev.inputs.fixed_overhead_year,
                                 cost.china_baseline)
    st.plotly_chart(charts.volume_curve(curve, cost.china_baseline,
                                        ev.inputs.annual_volume, cost.full_overhead_at_volume),
                    use_container_width=True)
    vdf = pd.DataFrame([{
        "Annual volume": f"{r['volume']:,}",
        "Fixed OH / unit (USD)": f"{r['fixed_oh_unit']:,.2f}",
        "Jordan total / unit (USD)": f"{r['jordan_total']:,.2f}",
        "Δ vs China": f"{r['delta_vs_china']:+.2f}",
        "Tier": model.contract_tier(r["volume"]),
    } for r in curve])
    st.dataframe(vdf, use_container_width=True, hide_index=True)
    C.note(config.FULL_OVERHEAD_CROSSOVER_NOTE + " At start-up volumes the fully loaded Jordan "
           "cost is above the China baseline because the same fixed overhead is spread across "
           "fewer units - so Phase B should be gated behind committed volume.", "note")

    st.markdown("##### Warranty-provision sensitivity")
    wdf = pd.DataFrame([{
        "Warranty provision": f"{w['rate']*100:.2f}%",
        "Provision / unit (USD)": f"{w['provision']:,.2f}",
        "Jordan total (USD)": f"{w['jordan_total']:,.2f}",
        "Δ vs China": f"{w['delta_vs_china']:+.2f}",
    } for w in costing.warranty_sensitivity(cost.absorbed_standard_cost, cost.china_baseline)])
    st.dataframe(wdf, use_container_width=True, hide_index=True)


# ==========================================================================
# 4. KPI / CTQ DASHBOARD
# ==========================================================================
def kpi_dashboard(_data):
    ev = S.evaluate()
    C.page_header("Live CTQ tracking", "KPI / CTQ Dashboard",
                  "Every value is computed from the current scenario - nothing is fixed. "
                  "Status uses the report's pass / acceptable thresholds.")

    kc = ev.kpi_summary["counts"]
    cc = st.columns(4)
    cc[0].markdown(C.pill(f"Pass {kc['Pass']}"), unsafe_allow_html=True)
    cc[1].markdown(C.pill(f"Warning {kc['Warning']}"), unsafe_allow_html=True)
    cc[2].markdown(C.pill(f"Fail {kc['Fail']}"), unsafe_allow_html=True)
    cc[3].markdown(C.pill(f"Missing {kc['Missing']}"), unsafe_allow_html=True)

    left, right = st.columns([2, 1])
    with right:
        st.plotly_chart(charts.kpi_status_bar(kc), use_container_width=True)
        oee = next((k for k in ev.kpi_statuses if k.key == "oee"), None)
        if oee and oee.value is not None:
            st.plotly_chart(charts.oee_gauge(oee.value), use_container_width=True)
    with left:
        rows = []
        for k in ev.kpi_statuses:
            rows.append({
                "KPI / CTQ": k.name,
                "Current": kpi_mod.fmt_value(k.value, k.unit),
                "Target": kpi_mod.fmt_target(k.target, k.acceptable, k.unit, k.direction),
                "Status": k.status,
                "DMADV": k.dmadv,
                "Source": k.source,
                "Gate impact": k.gate_impact,
            })
        df = pd.DataFrame(rows)

        def _color(val):
            return f"color:{config.STATUS_COLORS.get(val,'#000')};font-weight:700"
        styled = df.style.map(_color, subset=["Status"])
        st.dataframe(styled, use_container_width=True, hide_index=True, height=560)

    fails = [k for k in ev.kpi_statuses if k.status in ("Fail", "Warning") and k.corrective_action]
    if fails:
        st.markdown("##### Corrective actions for KPIs below target")
        for k in fails:
            st.markdown(f"- **{k.name}** ({k.status}): {k.corrective_action}")


# ==========================================================================
# 5. PHASE-GATE ENGINE
# ==========================================================================
def phase_gate(_data):
    ev = S.evaluate()
    r = ev.recommendation
    C.page_header("Decision engine", "Phase-Gate Engine",
                  "Evidence-based conditions - not calendar phases. A single failed critical "
                  "condition holds a phase. The recommendation is computed, not chosen.")

    C.decision_banner(r.headline, r.rationale, r.recommended_status)
    cc = st.columns(3)
    with cc[0]:
        C.phase_chip("Phase A", ev.gates["Phase A"].decision.value)
    with cc[1]:
        C.phase_chip("Phase B", r.phase_b_status)
    with cc[2]:
        C.phase_chip("Phase C", r.phase_c_status)

    st.write("")
    for name in ["Phase A", "Phase B", "Phase C"]:
        g = ev.gates[name]
        d = g.decision
        badge = C.pill(d.value)
        with st.expander(f"{name} - {g.title}  ({g.pass_count}/{len(g.conditions)} conditions pass)",
                         expanded=(name == r.recommended_phase or
                                   (name == "Phase B" and r.recommended_phase == "Phase A"))):
            st.markdown(badge + f"  &nbsp; {g.decision_reason}", unsafe_allow_html=True)
            rows = []
            for c in g.conditions:
                rows.append({
                    "Condition": c.requirement,
                    "Status": c.status.value,
                    "Critical": "Yes" if c.is_critical else "-",
                    "Detail": c.detail,
                })
            df = pd.DataFrame(rows)
            cmap = {"GO": config.THEME["pass"], "PARTIAL": config.THEME["warn"],
                    "HOLD": config.THEME["fail"]}

            def _col(v):
                return f"color:{cmap.get(v,'#000')};font-weight:700"
            st.dataframe(df.style.map(_col, subset=["Status"]),
                         use_container_width=True, hide_index=True)

    st.markdown("##### Decision output")
    o = st.columns(2)
    with o[0]:
        st.markdown(f"**Recommended phase:** {r.recommended_phase} ({r.recommended_status.value})")
        st.markdown(f"**Phase B status:** {r.phase_b_status}")
        st.markdown(f"**Phase C status:** {r.phase_c_status}")
        if r.main_blockers:
            st.markdown("**Blocking conditions (next phase):**")
            for b in r.main_blockers:
                st.markdown(f"- {b}")
    with o[1]:
        if r.warning_conditions:
            st.markdown("**Warning conditions:**")
            for w in r.warning_conditions:
                st.markdown(f"- {w}")
        if r.corrective_actions:
            st.markdown("**Required corrective actions:**")
            for a in r.corrective_actions:
                st.markdown(f"- {a}")


# ==========================================================================
# 6. LOCAL CONTENT & TRADE
# ==========================================================================
def local_content_page(_data):
    ev = S.evaluate()
    lc = ev.local
    C.page_header("Rule of origin", "Local Content & Trade Eligibility",
                  "Local content is phase-specific. Phase A is assembly only and sits below "
                  "both thresholds; benefit claims are evidence-controlled.")

    cc = st.columns(4)
    cc[0].metric("Tested phase", ev.inputs.tested_phase)
    cc[1].metric("Local value added", f"{lc.lva_pct*100:.0f}%", lc.driver)
    cc[2].metric("Dev-Zone (30%)", lc.dz_status,
                 "Valid claim" if lc.dz_claim_valid else "Not a confirmed claim")
    cc[3].metric("GAFTA (40%)", lc.gafta_status,
                 "Valid claim" if lc.gafta_claim_valid else "Not a confirmed claim")

    for f in lc.flags:
        kind = "fail" if f.startswith("BLOCKED") else "warn"
        C.note(f, kind)

    st.markdown("##### Local-content bridge by phase (Table 3.8 estimates)")
    st.plotly_chart(charts.local_content_bridge(local_content.local_content_bridge()),
                    use_container_width=True)
    C.section_caption("Phase A delivers lead time and continuity but not the trade/tax benefits. "
                      "Phase B clears the 30% Development-Zone threshold and reaches the 40% GAFTA "
                      "threshold only at the top of its range; Phase C clears both.")

    st.markdown("##### Eligibility detail")
    rows = []
    for ph in ["Phase A", "Phase B", "Phase C"]:
        b = config.LOCAL_CONTENT_BANDS[ph]
        rows.append({
            "Phase": ph,
            "Est. local value added": f"{int(b['low']*100)}-{int(b['high']*100)}%",
            "vs 30% Dev-Zone": "Clears" if b["typical"] >= 0.30 else "Below",
            "vs 40% GAFTA": ("Clears" if b["typical"] >= 0.40
                             else ("At margin" if b["high"] >= 0.40 else "Below")),
            "Main driver": b["driver"],
            "Claim allowed": "Yes" if b["claim_allowed"] else "No (no claim yet)",
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.markdown("##### Trade-benefit status under this scenario")
    def _label(on, valid, thr_ok):
        if not on:
            return "Not claimed"
        if not thr_ok:
            return "Blocked claim (below threshold)"
        if not valid:
            return "Evidence required (provisional)"
        return "Confirmed benefit"
    tb = st.columns(2)
    tb[0].markdown(f"**Development-Zone 5% rate:** "
                   f"{_label(ev.inputs.dz_benefit_on, lc.dz_claim_valid, lc.lva_pct>=0.30)}")
    tb[1].markdown(f"**GAFTA duty-free:** "
                   f"{_label(ev.inputs.gafta_benefit_on, lc.gafta_claim_valid, lc.lva_pct>=0.40)}")
    C.note(f"Effective tax rate applied in the financial model: "
           f"{ev.finance.tax_rate*100:.0f}% "
           f"({'Development-Zone rate - valid claim' if lc.dz_claim_valid else 'below-threshold rate - no confirmed benefit'}). "
           f"Candidate HS code {config.TRADE['hs_code']} requires customs-broker confirmation.", "note")


# ==========================================================================
# 7. FINANCIAL MODEL
# ==========================================================================
def financial_model(_data):
    ev = S.evaluate()
    f = ev.finance
    C.page_header("Financial model", "Financial Model",
                  "Revenue, margin, EBITDA, NPV, IRR, payback and break-even - all live from "
                  "the cost engine and your assumptions.")

    cc = st.columns(4)
    cc[0].metric("Revenue", f"${f.revenue:,.0f}")
    cc[1].metric("EBITDA", f"${f.ebitda:,.0f}")
    cc[2].metric("NPV", f"${f.npv:,.0f}" if f.npv is not None else "n/a",
                 "Meets hurdle" if f.meets_hurdle else "Below hurdle")
    cc[3].metric("IRR", f"{f.irr*100:.1f}%" if f.irr is not None else "n/a")
    cc = st.columns(4)
    cc[0].metric("Unit cost (full OH)", f"${f.unit_cost_full:,.2f}")
    cc[1].metric("Gross margin", f"{f.gross_margin_pct*100:.1f}%")
    cc[2].metric("Simple payback", f"{f.payback_years} yrs" if f.payback_years else "n/a")
    cc[3].metric("Break-even volume", f"{f.break_even_volume:,}" if f.break_even_volume else "n/a")

    st.markdown("##### Cash-flow profile")
    st.plotly_chart(charts.cash_flow_chart(f.cash_flows), use_container_width=True)
    C.note(f.note, "note")

    st.markdown("##### Sensitivity")
    var = st.selectbox("Sweep variable", ["Annual volume", "Selling price", "Discount rate",
                                          "Variable unit cost", "Fixed overhead"])
    base_kwargs = dict(
        annual_volume=f.annual_volume, selling_price=f.selling_price,
        variable_unit_cost=ev.cost.variable_unit_cost,
        standard_landed_cost=ev.cost.absorbed_standard_cost,
        china_baseline=ev.cost.china_baseline, fixed_overhead_year=ev.inputs.fixed_overhead_year,
        capex=ev.inputs.capex, discount_rate=ev.inputs.discount_rate,
        horizon_years=ev.inputs.horizon_years, tax_rate=config.TRADE["dz_tax_rate"],
        dz_benefit_valid=ev.local.dz_claim_valid,
    )
    from core import financials as fin_mod
    if var == "Annual volume":
        vals = [1000, 2500, 5000, 7500, 10000, 15000, 20000, 30000]
        rows = fin_mod.sensitivity_sweep(base_kwargs, "annual_volume", vals)
        st.plotly_chart(charts.sensitivity_chart(rows, "Annual volume (units/yr)"),
                        use_container_width=True)
    elif var == "Selling price":
        vals = [round(f.selling_price * m, 0) for m in (0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.15)]
        rows = fin_mod.sensitivity_sweep(base_kwargs, "selling_price", vals)
        st.plotly_chart(charts.sensitivity_chart(rows, "Selling price (USD)"),
                        use_container_width=True)
    elif var == "Discount rate":
        vals = [0.08, 0.10, 0.12, 0.15, 0.18, 0.20]
        rows = fin_mod.sensitivity_sweep(base_kwargs, "discount_rate", vals)
        st.plotly_chart(charts.sensitivity_chart(rows, "Discount rate"),
                        use_container_width=True)
    elif var == "Variable unit cost":
        base_v = ev.cost.variable_unit_cost
        vals = [round(base_v * m, 2) for m in (0.95, 0.98, 1.0, 1.02, 1.05, 1.10)]
        rows = fin_mod.sensitivity_sweep(base_kwargs, "variable_unit_cost", vals)
        st.plotly_chart(charts.sensitivity_chart(rows, "Variable unit cost (USD)"),
                        use_container_width=True)
    else:
        vals = [500000, 600000, 750000, 900000, 1100000, 1300000]
        rows = fin_mod.sensitivity_sweep(base_kwargs, "fixed_overhead_year", vals)
        st.plotly_chart(charts.sensitivity_chart(rows, "Fixed overhead (USD/yr)"),
                        use_container_width=True)


# ==========================================================================
# 8. SITE DECISION / TOPSIS
# ==========================================================================
_TOPSIS = {
    "sites": ["KA II - Sahab", "Al-Hassan - Irbid", "Al-Tajamouat - Sahab",
              "Al-Muwaqqar - Amman", "KHBTDA - Mafraq"],
    "entropy": [0.427, 0.497, 0.360, 0.410, 0.579],
    "ctq": [0.551, 0.394, 0.514, 0.556, 0.471],
    "equal": [0.528, 0.412, 0.468, 0.531, 0.510],
    "shortlist": ["Al-Muwaqqar - Amman", "KA II - Sahab", "KHBTDA - Mafraq"],
}


def site_decision(_data):
    ev = S.evaluate()
    C.page_header("Site selection", "Site Decision (TOPSIS)",
                  "TOPSIS narrows the field to a robust short-list of three and surfaces the "
                  "Mafraq-vs-Amman trade-off. It is an input to the Design and Verify phases.")

    st.plotly_chart(charts.topsis_chart(_TOPSIS["sites"], _TOPSIS["entropy"],
                                        _TOPSIS["ctq"], _TOPSIS["equal"]),
                    use_container_width=True)
    C.section_caption("Mafraq leads under entropy weights (driven by the dominant incentives "
                      "criterion) and trails under the other two; the Amman-adjacent sites lead "
                      "under CTQ-priority and equal weights.")

    rows = []
    for i, s in enumerate(_TOPSIS["sites"]):
        rows.append({
            "Site": s,
            "Entropy C": f"{_TOPSIS['entropy'][i]:.3f}",
            "CTQ-priority C": f"{_TOPSIS['ctq'][i]:.3f}",
            "Equal C": f"{_TOPSIS['equal'][i]:.3f}",
            "On short-list": "Yes" if s in _TOPSIS["shortlist"] else "-",
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    cc = st.columns(2)
    cc[0].markdown("**Robust short-list:** " + ", ".join(_TOPSIS["shortlist"]))
    cc[1].markdown(f"**Selected for this scenario:** {ev.inputs.site}")
    C.note("Criteria groups: cost (land, distances, labour cost), logistics, capability "
           "(labour availability, infrastructure, electronics ecosystem) and strategic "
           "(incentives, expansion, customs/export). The final choice is a tax-vs-distance "
           "financial breakpoint resolved in the Phase 4 model, then fed into the phase gates - "
           "site selection is not separate from the phase decision.", "note")


# ==========================================================================
# 9. RISK & FMEA
# ==========================================================================
def risk_fmea(_data):
    ev = S.evaluate()
    risks = ev.fmea_risks
    s = ev.fmea_summary
    C.page_header("Risk control", "Risk & FMEA",
                  "Process FMEA (S x O x D = RPN). High RPN or unresolved critical risks affect "
                  "the phase recommendation.")

    cc = st.columns(4)
    cc[0].metric("Risks tracked", s["total"])
    cc[1].metric("Red band (RPN>=125)", s["bands"]["Red"])
    cc[2].metric("Amber band", s["bands"]["Amber"])
    cc[3].metric("Max RPN", s["max_rpn"])

    left, right = st.columns([3, 2])
    with right:
        st.plotly_chart(charts.fmea_scatter(risks), use_container_width=True)
        C.section_caption("Bubble size = detection difficulty. Top-right (high severity x "
                          "occurrence) and large bubbles are the priorities.")
    with left:
        rows = []
        for r in risks:
            rows.append({
                "ID": r.rid, "Process step": r.step, "Failure mode": r.failure_mode,
                "Affected CTQ": r.affected_ctq, "S": r.severity, "O": r.occurrence,
                "D": r.detection, "RPN": r.rpn, "Band": r.band,
                "Blocks": r.blocks_phase, "Status": r.status,
            })
        df = pd.DataFrame(rows)
        cmap = {"Red": config.THEME["fail"], "Amber": config.THEME["warn"],
                "Green": config.THEME["pass"]}

        def _col(v):
            return f"color:{cmap.get(v,'#000')};font-weight:700"
        st.dataframe(df.style.map(_col, subset=["Band"]),
                     use_container_width=True, hide_index=True, height=520)

    if s["critical_open"]:
        st.markdown("##### Open critical risks affecting the recommendation")
        for r in s["critical_open"]:
            st.markdown(f"- **{r.rid} {r.failure_mode}** (RPN {r.rpn}, blocks Phase "
                        f"{r.blocks_phase}): {r.control}")


# ==========================================================================
# 10. VALIDATION REGISTER
# ==========================================================================
def validation_register(_data):
    C.page_header("Evidence", "Validation Register",
                  "Mark each evidence item. Status feeds the phase-gate logic directly - a "
                  "missing customs ruling blocks a GAFTA claim; missing SMT validation holds "
                  "Phase B.")

    reg = S.get_evidence()
    ev = S.evaluate()
    summ = ev.evidence_summary
    cc = st.columns(6)
    for i, stt in enumerate(config.EVIDENCE_STATES):
        cc[i].metric(stt, summ["counts"].get(stt, 0))
    st.caption(f"Evidence confidence: **{ev_mod.confidence_label(summ['confidence'])}** "
               f"({summ['counts'].get('Confirmed',0)}/{summ['total']} confirmed)")

    st.markdown("##### Evidence confirmation register")
    changed = False
    for item in reg:
        cols = st.columns([3, 2, 2])
        cols[0].markdown(f"**{item.item}**  \n<span style='color:#8A94A6;font-size:0.8rem'>"
                         f"Held: {item.current_evidence} - Gate {item.gate} - {item.owner}</span>",
                         unsafe_allow_html=True)
        new_status = cols[1].selectbox(
            "Status", config.EVIDENCE_STATES,
            index=config.EVIDENCE_STATES.index(item.status) if item.status in config.EVIDENCE_STATES else 3,
            key=f"ev_{item.key}", label_visibility="collapsed")
        if new_status != item.status:
            item.status = new_status
            changed = True
        cols[2].markdown(f"<span style='font-size:0.8rem;color:#5c6675'>"
                         f"{item.required_validation}</span>", unsafe_allow_html=True)

    if changed:
        st.session_state["evidence_reg"] = reg
        st.rerun()

    C.note("Example linkages enforced by the engine: customs ruling Pending -> GAFTA claim "
           "cannot be Confirmed; SMT validation Pending -> Phase B cannot be recommended; "
           "certification Pending -> Phase C cannot be recommended.", "note")


# ==========================================================================
# 11. EXPORT SUMMARY
# ==========================================================================
def export_summary(_data):
    ev = S.evaluate()
    C.page_header("Export", "Export Summary",
                  "Download the current scenario: inputs, KPI table, phase-gate result, "
                  "financial summary, and blockers / corrective actions.")

    r = ev.recommendation
    cc = st.columns(3)
    cc[0].metric("Recommended phase", r.recommended_phase)
    cc[1].metric("Phase B", r.phase_b_status)
    cc[2].metric("Phase C", r.phase_c_status)

    st.write("")
    d = st.columns(3)
    with d[0]:
        st.download_button("Download CSV", data=export.to_csv(ev),
                           file_name="acacus_mnvr_scenario.csv", mime="text/csv",
                           use_container_width=True)
    with d[1]:
        st.download_button("Download Excel", data=export.to_excel(ev),
                           file_name="acacus_mnvr_scenario.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           use_container_width=True)
    with d[2]:
        if export.pdf_available():
            st.download_button("Download PDF", data=export.to_pdf(ev),
                               file_name="acacus_mnvr_scenario.pdf",
                               mime="application/pdf", use_container_width=True)
        else:
            st.button("PDF (install reportlab)", disabled=True, use_container_width=True)

    st.markdown("##### Preview - decision")
    rows = [("Recommended phase", r.recommended_phase),
            ("Recommended status", r.recommended_status.value),
            ("Phase B status", r.phase_b_status),
            ("Phase C status", r.phase_c_status)]
    st.dataframe(pd.DataFrame(rows, columns=["Item", "Value"]),
                 use_container_width=True, hide_index=True)
    if r.main_blockers:
        st.markdown("**Main blockers:** " + "; ".join(r.main_blockers))
    if r.corrective_actions:
        st.markdown("**Corrective actions:** " + "; ".join(r.corrective_actions))
