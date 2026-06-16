"""
charts.py - Plotly chart builders, themed to the navy/industrial palette.

Each function returns a go.Figure. Charts are driven entirely by computed values
passed in from the engine; they never recompute anything.
"""
from __future__ import annotations

import plotly.graph_objects as go

from core import config

T = config.THEME
_FONT = dict(family="Inter, Segoe UI, system-ui, sans-serif", color=T["ink"])


def _base_layout(fig: go.Figure, height: int = 360, title: str = ""):
    fig.update_layout(
        height=height, font=_FONT, title=title,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=40 if title else 16, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    fig.update_xaxes(gridcolor=T["line"], zeroline=False)
    fig.update_yaxes(gridcolor=T["line"], zeroline=False)
    return fig


def cost_bridge(bridge_rows, china_baseline: float, jordan_landed: float):
    """Waterfall from the China baseline to the Jordan landed cost."""
    measures, x, y, text = [], [], [], []
    for r in bridge_rows:
        x.append(r.label)
        if r.is_total:
            measures.append("absolute")
            y.append(r.value)
            text.append(f"${r.value:,.2f}")
        else:
            measures.append("relative")
            y.append(r.value)
            text.append(f"{r.value:+.2f}")
    fig = go.Figure(go.Waterfall(
        orientation="v", measure=measures, x=x, y=y, text=text, textposition="outside",
        connector=dict(line=dict(color=T["muted"])),
        increasing=dict(marker=dict(color=T["fail"])),
        decreasing=dict(marker=dict(color=T["pass"])),
        totals=dict(marker=dict(color=T["navy"])),
    ))
    _base_layout(fig, 380)
    fig.update_yaxes(title="USD / unit", range=[min(china_baseline, jordan_landed) - 8,
                                                max(china_baseline, jordan_landed) + 8])
    return fig


def volume_curve(curve_rows, china_baseline: float, selected_volume: int,
                 selected_total: float):
    vols = [r["volume"] for r in curve_rows]
    totals = [r["jordan_total"] for r in curve_rows]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=vols, y=totals, mode="lines+markers",
                             name="Jordan total / unit", line=dict(color=T["blue"], width=3)))
    fig.add_hline(y=china_baseline, line=dict(color=T["fail"], dash="dash"),
                  annotation_text=f"China baseline ${china_baseline:,.2f}",
                  annotation_position="top right")
    fig.add_trace(go.Scatter(x=[selected_volume], y=[selected_total], mode="markers",
                             name="Selected volume",
                             marker=dict(color=T["warn"], size=13, symbol="diamond",
                                         line=dict(color="#fff", width=1))))
    _base_layout(fig, 380)
    fig.update_xaxes(title="Annual volume (units/yr)", type="log")
    fig.update_yaxes(title="USD / unit")
    return fig


def local_content_bridge(bridge_rows):
    phases = [r["phase"] for r in bridge_rows]
    typical = [r["typical"] * 100 for r in bridge_rows]
    low = [r["low"] * 100 for r in bridge_rows]
    high = [r["high"] * 100 for r in bridge_rows]
    err_plus = [h - t for h, t in zip(high, typical)]
    err_minus = [t - l for t, l in zip(typical, low)]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=phases, y=typical, name="Local value added",
                         marker=dict(color=T["blue"]),
                         error_y=dict(type="data", symmetric=False,
                                      array=err_plus, arrayminus=err_minus,
                                      color=T["muted"])))
    fig.add_hline(y=config.TRADE["dz_threshold"] * 100, line=dict(color=T["warn"], dash="dot"),
                  annotation_text="Dev-Zone 30%", annotation_position="top left")
    fig.add_hline(y=config.TRADE["gafta_threshold"] * 100, line=dict(color=T["fail"], dash="dash"),
                  annotation_text="GAFTA 40%", annotation_position="bottom left")
    _base_layout(fig, 360)
    fig.update_yaxes(title="Local value added (%)", range=[0, 60])
    return fig


def kpi_status_bar(summary_counts: dict):
    order = ["Pass", "Warning", "Fail", "Missing"]
    colors = [config.STATUS_COLORS[s] for s in order]
    vals = [summary_counts.get(s, 0) for s in order]
    fig = go.Figure(go.Bar(x=order, y=vals, marker=dict(color=colors),
                           text=vals, textposition="outside"))
    _base_layout(fig, 280)
    fig.update_yaxes(title="KPI count")
    return fig


def oee_gauge(oee: float):
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=oee * 100,
        number=dict(suffix="%", font=dict(size=34, color=T["navy"])),
        gauge=dict(
            axis=dict(range=[0, 100], tickcolor=T["muted"]),
            bar=dict(color=T["blue"]),
            steps=[dict(range=[0, 60], color="#FBEAE8"),
                   dict(range=[60, 75], color="#FCF3E2"),
                   dict(range=[75, 85], color="#EAF3EC"),
                   dict(range=[85, 100], color="#D9EDE0")],
            threshold=dict(line=dict(color=T["navy"], width=3), value=75),
        ),
    ))
    _base_layout(fig, 260)
    return fig


def topsis_chart(sites, entropy, ctq, equal):
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Entropy", x=sites, y=entropy, marker=dict(color=T["navy"])))
    fig.add_trace(go.Bar(name="CTQ-priority", x=sites, y=ctq, marker=dict(color=T["blue"])))
    fig.add_trace(go.Bar(name="Equal", x=sites, y=equal, marker=dict(color=T["steel"])))
    _base_layout(fig, 380)
    fig.update_yaxes(title="Closeness coefficient C", range=[0, 0.7])
    fig.update_layout(barmode="group")
    return fig


def cash_flow_chart(flows):
    years = list(range(len(flows)))
    colors = [T["fail"] if f < 0 else T["pass"] for f in flows]
    fig = go.Figure(go.Bar(x=years, y=flows, marker=dict(color=colors),
                           text=[f"${f:,.0f}" for f in flows], textposition="outside"))
    _base_layout(fig, 300)
    fig.update_xaxes(title="Year", dtick=1)
    fig.update_yaxes(title="Cash flow (USD)")
    return fig


def sensitivity_chart(rows, x_label: str, y_key: str = "npv", y_label: str = "NPV (USD)"):
    xs = [r["value"] for r in rows]
    ys = [r[y_key] for r in rows]
    fig = go.Figure(go.Scatter(x=xs, y=ys, mode="lines+markers",
                               line=dict(color=T["blue"], width=3)))
    if y_key == "npv":
        fig.add_hline(y=0, line=dict(color=T["fail"], dash="dash"))
    _base_layout(fig, 320)
    fig.update_xaxes(title=x_label)
    fig.update_yaxes(title=y_label)
    return fig


def fmea_scatter(risks):
    xs = [r.occurrence for r in risks]
    ys = [r.severity for r in risks]
    sizes = [max(8, r.detection * 3) for r in risks]
    colors = [{"Red": T["fail"], "Amber": T["warn"], "Green": T["pass"]}[r.band] for r in risks]
    labels = [f"{r.rid}: {r.failure_mode}<br>RPN {r.rpn}" for r in risks]
    fig = go.Figure(go.Scatter(
        x=xs, y=ys, mode="markers+text", text=[r.rid for r in risks],
        textposition="top center",
        marker=dict(size=sizes, color=colors, line=dict(color="#fff", width=1)),
        hovertext=labels, hoverinfo="text"))
    _base_layout(fig, 380)
    fig.update_xaxes(title="Occurrence (1-10)", range=[0, 11], dtick=1)
    fig.update_yaxes(title="Severity (1-10)", range=[0, 11], dtick=1)
    return fig
