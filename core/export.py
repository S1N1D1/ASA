"""
export.py - Build downloadable scenario summaries (CSV and Excel).

Exports the current inputs, the KPI table, the phase-gate result, the financial
summary, and the blockers / corrective actions. PDF is optional and only offered
if reportlab is importable, so the package stays installable without it.
"""
from __future__ import annotations

import io
from dataclasses import asdict

import pandas as pd

from core import kpis as kpi_mod


def _inputs_frame(ev) -> pd.DataFrame:
    s = ev.inputs
    rows = [
        ("Tested phase", s.tested_phase),
        ("Recommended phase", ev.recommendation.recommended_phase),
        ("Annual volume (units/yr)", s.annual_volume),
        ("Contract tier", ev.tier),
        ("Site", s.site),
        ("Selling price (USD)", s.selling_price),
        ("BOM cost (USD)", s.bom_cost),
        ("Direct labour (USD)", s.direct_labour),
        ("Mfg overhead (USD)", s.mfg_overhead),
        ("Inbound freight (USD)", s.inbound_freight),
        ("Outbound freight (USD)", s.outbound_freight),
        ("Fixed overhead (USD/yr)", s.fixed_overhead_year),
        ("Air-bridge on", s.air_bridge_on),
        ("Air share", s.air_share),
        ("Dev-Zone benefit on", s.dz_benefit_on),
        ("GAFTA benefit on", s.gafta_benefit_on),
        ("Customs ruling confirmed", s.customs_ruling_confirmed),
        ("SMT equipment ready", s.smt_equipment_ready),
        ("Phase B stable", s.phase_b_stable),
        ("Discount rate", s.discount_rate),
        ("CAPEX (USD)", s.capex),
        ("Horizon (years)", s.horizon_years),
        ("Warranty provision (%)", s.warranty_pct),
    ]
    return pd.DataFrame(rows, columns=["Input", "Value"])


def _kpi_frame(ev) -> pd.DataFrame:
    rows = []
    for k in ev.kpi_statuses:
        rows.append({
            "KPI": k.name,
            "Value": kpi_mod.fmt_value(k.value, k.unit),
            "Target": kpi_mod.fmt_target(k.target, k.acceptable, k.unit, k.direction),
            "Status": k.status,
            "DMADV": k.dmadv,
            "Gate impact": k.gate_impact,
            "Source": k.source,
            "Corrective action": k.corrective_action,
        })
    return pd.DataFrame(rows)


def _gate_frame(ev) -> pd.DataFrame:
    rows = []
    for name, g in ev.gates.items():
        for c in g.conditions:
            rows.append({
                "Phase": name,
                "Condition": c.requirement,
                "Status": c.status.value,
                "Critical": c.is_critical,
                "Detail": c.detail,
            })
    return pd.DataFrame(rows)


def _finance_frame(ev) -> pd.DataFrame:
    f = ev.finance
    rows = [
        ("Revenue (USD)", f"{f.revenue:,.0f}"),
        ("Total annual cost (USD)", f"{f.total_annual_cost:,.0f}"),
        ("Standard landed cost (USD/unit)", f"{f.unit_cost_standard:,.2f}"),
        ("Full-overhead unit cost (USD/unit)", f"{f.unit_cost_full:,.2f}"),
        ("Cost delta vs China (USD/unit)", f"{f.cost_delta_vs_china:+.2f}"),
        ("Gross margin (USD)", f"{f.gross_margin_usd:,.0f}"),
        ("Gross margin (%)", f"{f.gross_margin_pct*100:.1f}%"),
        ("EBITDA / operating contribution (USD)", f"{f.ebitda:,.0f}"),
        ("Effective tax rate", f"{f.tax_rate*100:.0f}%"),
        ("NPV (USD)", f"{f.npv:,.0f}" if f.npv is not None else "n/a"),
        ("IRR", f"{f.irr*100:.1f}%" if f.irr is not None else "n/a"),
        ("Simple payback (years)", f"{f.payback_years}" if f.payback_years else "n/a"),
        ("Break-even volume (units/yr)", f"{f.break_even_volume:,}" if f.break_even_volume else "n/a"),
    ]
    return pd.DataFrame(rows, columns=["Financial metric", "Value"])


def _decision_frame(ev) -> pd.DataFrame:
    r = ev.recommendation
    rows = [("Recommended phase", r.recommended_phase),
            ("Recommended status", r.recommended_status.value),
            ("Phase B status", r.phase_b_status),
            ("Phase C status", r.phase_c_status)]
    for b in r.main_blockers:
        rows.append(("Main blocker", b))
    for k in r.critical_kpis_failed:
        rows.append(("Critical KPI failed", k))
    for g in r.evidence_gaps:
        rows.append(("Evidence gap", g))
    for a in r.corrective_actions:
        rows.append(("Corrective action", a))
    return pd.DataFrame(rows, columns=["Item", "Detail"])


def to_csv(ev) -> bytes:
    buf = io.StringIO()
    for title, frame in [("INPUTS", _inputs_frame(ev)),
                         ("DECISION", _decision_frame(ev)),
                         ("KPIS", _kpi_frame(ev)),
                         ("PHASE GATES", _gate_frame(ev)),
                         ("FINANCIALS", _finance_frame(ev))]:
        buf.write(f"# {title}\n")
        frame.to_csv(buf, index=False)
        buf.write("\n")
    return buf.getvalue().encode("utf-8")


def to_excel(ev) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        _inputs_frame(ev).to_excel(xw, sheet_name="Inputs", index=False)
        _decision_frame(ev).to_excel(xw, sheet_name="Decision", index=False)
        _kpi_frame(ev).to_excel(xw, sheet_name="KPIs", index=False)
        _gate_frame(ev).to_excel(xw, sheet_name="Phase Gates", index=False)
        _finance_frame(ev).to_excel(xw, sheet_name="Financials", index=False)
    return buf.getvalue()


def pdf_available() -> bool:
    try:
        import reportlab  # noqa: F401
        return True
    except Exception:
        return False


def to_pdf(ev) -> bytes:
    """Optional PDF (only if reportlab is installed)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                    Table, TableStyle)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="Acacus MNVR Scenario Summary")
    styles = getSampleStyleSheet()
    elems = [Paragraph("Acacus MNVR - Scenario Summary", styles["Title"]),
             Paragraph(ev.recommendation.headline, styles["Heading2"]),
             Paragraph(ev.recommendation.rationale, styles["Normal"]),
             Spacer(1, 12)]

    def add_table(title, frame):
        elems.append(Paragraph(title, styles["Heading3"]))
        data = [list(frame.columns)] + frame.astype(str).values.tolist()
        t = Table(data, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3A5F")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CCCCCC")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        elems.append(t)
        elems.append(Spacer(1, 12))

    add_table("Decision", _decision_frame(ev))
    add_table("Financial summary", _finance_frame(ev))
    add_table("KPI table", _kpi_frame(ev)[["KPI", "Value", "Target", "Status"]])
    doc.build(elems)
    return buf.getvalue()
