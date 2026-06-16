"""
kpis.py - Live CTQ / KPI evaluation engine.

Every KPI status is computed from the current scenario inputs against the report
CTQ targets (core.config.CTQ_TARGETS). Nothing is hardcoded as "pass" - the
status, colour, and gate impact all derive from the live value.

Status logic:
  direction 'max' (higher is better):  value >= target      -> Pass
                                        target > value >= acc -> Warning
                                        value < acceptable    -> Fail
  direction 'min' (lower is better):   value <= target      -> Pass
                                        target < value <= acc -> Warning
                                        value > acceptable    -> Fail
  value is None                        -> Missing (pending evidence)

A KPI's gate_impact (blocker / warning / info) decides whether a Fail blocks a
phase gate or only warns.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from core import config


@dataclass
class KPIStatus:
    key: str
    name: str
    unit: str
    direction: str
    target: float
    acceptable: float
    value: Optional[float]
    status: str            # Pass / Warning / Fail / Missing
    phase: str             # phase where it matters most
    dmadv: str
    gate_impact: str       # blocker / warning / info
    source: str
    color: str
    corrective_action: str

    @property
    def is_blocker_fail(self) -> bool:
        return self.gate_impact == "blocker" and self.status == "Fail"

    @property
    def is_blocker_warn(self) -> bool:
        return self.gate_impact == "blocker" and self.status == "Warning"


def _fmt(value: Optional[float], unit: str) -> str:
    if value is None:
        return "-"
    if unit == "%":
        return f"{value*100:.1f}%"
    if unit == "USD":
        return f"${value:,.2f}"
    if unit in ("days", "months", "count", "units"):
        return f"{value:g} {unit}"
    if unit == "ppm":
        return f"{value:,.0f} ppm"
    return f"{value:g}"


def _corrective(key: str, status: str) -> str:
    if status == "Pass":
        return ""
    actions = {
        "lead_jordan": "Tighten dispatch flow / hold finished-goods buffer for Jordan orders.",
        "lead_saudi": "Pre-clear customs documentation; stage cross-border stock.",
        "uae_stockout": "Hold transition stock and phase the cutover by customer (Gate G9).",
        "oee": "Improve availability/performance; define corrective action before Phase B (Gate G7).",
        "availability": "Reduce breakdown/changeover losses on the line.",
        "performance": "Address minor stops and speed losses against ideal cycle.",
        "quality_rate": "Reduce scrap/rework at SMT and final assembly.",
        "smt_fpy": "Re-qualify reflow profile and inspection; demonstrate >=95% over 3 lots (Gate G7).",
        "bga_voiding": "Control reflow profile; 100% X-ray at ramp (Gate G7).",
        "field_defect_ppm": "Carry warranty reserve; track RMA ppm and root-cause field returns.",
        "otif": "Add corridor redundancy/buffer; protect tight delivery windows.",
        "warranty_response": "Stage RMA stock and define after-sales response process.",
        "burn_in_fail": "Size burn-in racks to demand; lock release to completed log.",
        "rework_rate": "Tighten process control; trend rework down toward FPY target.",
        "scrap_rate": "Hold scrap within the 2% model allowance.",
        "certification": "Remediate design/process and re-test before launch (Gate G8).",
        "local_content": "Localise PCBA + custom items (Phase B); obtain customs ruling (Gate G6).",
        "ip_exposure": "Bring PCB in-house and control firmware; cover residual exposure with NDA.",
        "min_batch": "Design line for small-batch flexibility (<=100 units target).",
        "variant_readiness": "Build product-variant test capability (Phase C).",
        "landed_cost": "Ramp volume or right-size overhead; the premium is volume-sensitive.",
        "cost_delta": "Cost case is close - decide on lead time, resilience, IP, trade origin.",
    }
    return actions.get(key, "Define a corrective action and re-verify in pilot.")


def evaluate_kpi(key: str, value: Optional[float]) -> KPIStatus:
    spec = next((t for t in config.CTQ_TARGETS if t[0] == key), None)
    if spec is None:
        raise KeyError(f"Unknown KPI: {key}")
    _k, name, unit, direction, target, acceptable, phase, dmadv, gate_impact, source = spec

    if value is None:
        status = "Missing"
    elif direction == "max":
        if value >= target:
            status = "Pass"
        elif value >= acceptable:
            status = "Warning"
        else:
            status = "Fail"
    else:  # 'min' - lower is better
        if value <= target:
            status = "Pass"
        elif value <= acceptable:
            status = "Warning"
        else:
            status = "Fail"

    return KPIStatus(
        key=key, name=name, unit=unit, direction=direction,
        target=target, acceptable=acceptable, value=value,
        status=status, phase=phase, dmadv=dmadv, gate_impact=gate_impact,
        source=source, color=config.STATUS_COLORS[status],
        corrective_action=_corrective(key, status),
    )


def evaluate_all(values: dict[str, Optional[float]]) -> list[KPIStatus]:
    """Evaluate every CTQ in config order, pulling values from `values`.

    Derived KPIs (oee from a*p*q, landed/cost-delta from the cost model) are
    expected to already be present in `values`; anything absent is Missing.
    """
    out = []
    for spec in config.CTQ_TARGETS:
        key = spec[0]
        out.append(evaluate_kpi(key, values.get(key)))
    return out


def fmt_value(value: Optional[float], unit: str) -> str:
    return _fmt(value, unit)


def fmt_target(spec_target: float, spec_acceptable: float, unit: str, direction: str) -> str:
    arrow = "<=" if direction == "min" else ">="
    return f"{arrow} {_fmt(spec_target, unit)} (acc. {arrow} {_fmt(spec_acceptable, unit)})"


def summarise(statuses: list[KPIStatus]) -> dict:
    counts = {"Pass": 0, "Warning": 0, "Fail": 0, "Missing": 0}
    for s in statuses:
        counts[s.status] += 1
    blocker_fails = [s for s in statuses if s.is_blocker_fail]
    return {
        "counts": counts,
        "blocker_fails": [s.name for s in blocker_fails],
        "total": len(statuses),
    }


if __name__ == "__main__":
    vals = dict(config.CTQ_DEFAULTS)
    vals["oee"] = 0.75
    vals["landed_cost"] = 475.04
    vals["cost_delta"] = 7.90
    vals["local_content"] = 0.07
    rows = evaluate_all(vals)
    for r in rows:
        print(f"{r.status:8} {r.name:48} {fmt_value(r.value, r.unit):>14}  "
              f"[{r.gate_impact}]")
    print("\nSummary:", summarise(rows))
