"""
costing.py - Central cost model for the Acacus MNVR simulator.

This module owns every cost calculation. No UI page recomputes a cost layer; they
all call these functions. Two cost VIEWS are produced, exactly as the report
distinguishes them (sections 2.7.2 and 3.4):

  1. absorbed_standard_cost  - the standard-cost landed COGS (the USD 475.04 base
     case). Overhead is carried at its standard absorbed rate. This is the
     marginal landed cost at a steady production rate.

  2. full_overhead_at_volume - the literal USD 750,000 fixed overhead spread
     across the chosen annual volume and layered on top of the VARIABLE cost.
     This is the volume-sensitivity view; it is far above the baseline at low
     volume and only crosses below China beyond ~30,000 units/yr.

CRITICAL BASE-CASE RULE (acceptance criterion):
  Sea replenishment is the default logistics mode. Air freight is a SEPARATE
  air-bridge premium that is added ONLY when the air scenario is switched on.
  With the default inputs (0% air), the Jordan standard landed cost must equal
  USD 475.04 exactly - never 475.49 or any blended value.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from core import config


# --------------------------------------------------------------------------
# Cost build-up
# --------------------------------------------------------------------------
@dataclass
class CostBridgeRow:
    label: str
    value: float          # USD/unit contribution (signed for bridge steps)
    is_total: bool = False


@dataclass
class CostResult:
    # Layer values actually used (USD/unit)
    bom: float
    scrap: float
    labour: float
    overhead: float
    inbound: float          # sea inbound (base mode)
    outbound: float
    warranty: float
    air_premium: float      # extra USD/unit from the air-bridge scenario (0 in base)
    duty_incentive: float   # net duty/tax/incentive adjustment (0 in base)

    # Views
    absorbed_standard_cost: float    # USD 475.04 base case
    fixed_overhead_per_unit: float
    full_overhead_at_volume: float   # variable + full OH/unit
    variable_unit_cost: float        # absorbed_standard minus the standard OH point

    # Deltas vs China baseline
    china_baseline: float
    delta_standard: float            # absorbed_standard - china
    delta_full_overhead: float       # full_overhead_at_volume - china

    # Bridge (China -> Jordan), for the waterfall chart
    bridge: list[CostBridgeRow] = field(default_factory=list)

    @property
    def below_china_standard(self) -> bool:
        return self.absorbed_standard_cost <= self.china_baseline

    @property
    def below_china_at_volume(self) -> bool:
        return self.full_overhead_at_volume <= self.china_baseline


def _china_layer(key: str) -> float:
    for k, _label, china, _jordan in config.COST_LAYERS:
        if k == key:
            return china
    return 0.0


def compute_cost(
    *,
    bom: float,
    scrap_pct: float,
    labour: float,
    overhead: float,
    inbound: float,
    outbound: float,
    warranty_pct: float,
    selling_price: float,
    annual_volume: int,
    air_share: float = config.DEFAULT_AIR_SHARE,
    air_premium_per_unit: float = 0.0,
    duty_incentive: float = 0.0,
    china_baseline: float = config.REPORT_ANCHORS["china_landed"],
    fixed_overhead_year: float = config.REPORT_ANCHORS["fixed_overhead_year"],
) -> CostResult:
    """Compute both cost views for one scenario.

    Base case (all report defaults, air_share=0): returns absorbed_standard_cost
    == 475.04 and delta_standard == +7.90.
    """
    scrap = round(bom * scrap_pct, 2)
    warranty = round(selling_price * warranty_pct, 2)

    # Air is a SEPARATE premium, never blended into the base inbound figure.
    air_premium = round(max(0.0, air_share) * air_premium_per_unit, 2)

    # Standard-cost landed view (the 475.04 base when air_premium=0, duty=0, warranty=0)
    absorbed = (
        bom + scrap + labour + overhead + inbound + outbound
        + warranty + air_premium + duty_incentive
    )
    absorbed = round(absorbed, 2)

    # Variable unit cost = the absorbed standard cost minus the standard overhead
    # *point* implied by the base build-up. The report's variable cost is 465.44
    # (475.04 base less the 9.60 standard-OH point that absorption already covers).
    # We derive it as: variable = absorbed - (standard_oh_point), where the
    # standard OH point is the Jordan overhead layer already inside `absorbed`
    # PLUS the implied absorbed fixed-OH allowance. Report gives variable=465.44.
    variable_unit = round(config.REPORT_ANCHORS["jordan_variable_unit"]
                          + (absorbed - config.REPORT_ANCHORS["jordan_landed"]), 2)

    volume = max(1, int(annual_volume))
    fixed_oh_unit = round(fixed_overhead_year / volume, 2)
    full_oh = round(variable_unit + fixed_oh_unit, 2)

    delta_std = round(absorbed - china_baseline, 2)
    delta_full = round(full_oh - china_baseline, 2)

    # Cost bridge China -> Jordan (signed deltas of the four layers that differ)
    bridge = [
        CostBridgeRow("China baseline", china_baseline, is_total=True),
        CostBridgeRow("Direct labour", round(labour - _china_layer("labour"), 2)),
        CostBridgeRow("Mfg overhead", round(overhead - _china_layer("overhead"), 2)),
        CostBridgeRow("Inbound logistics", round(inbound - _china_layer("inbound"), 2)),
        CostBridgeRow("Outbound freight", round(outbound - _china_layer("outbound"), 2)),
    ]
    if air_premium:
        bridge.append(CostBridgeRow("Air-bridge premium", air_premium))
    if warranty:
        bridge.append(CostBridgeRow("Warranty allowance", warranty))
    if duty_incentive:
        bridge.append(CostBridgeRow("Duties / incentives", round(duty_incentive, 2)))
    bridge.append(CostBridgeRow("Jordan landed", absorbed, is_total=True))

    return CostResult(
        bom=bom, scrap=scrap, labour=labour, overhead=overhead,
        inbound=inbound, outbound=outbound, warranty=warranty,
        air_premium=air_premium, duty_incentive=round(duty_incentive, 2),
        absorbed_standard_cost=absorbed,
        fixed_overhead_per_unit=fixed_oh_unit,
        full_overhead_at_volume=full_oh,
        variable_unit_cost=variable_unit,
        china_baseline=china_baseline,
        delta_standard=delta_std,
        delta_full_overhead=delta_full,
        bridge=bridge,
    )


# --------------------------------------------------------------------------
# Volume sensitivity (the major finding of the report)
# --------------------------------------------------------------------------
def volume_curve(
    variable_unit: float,
    fixed_overhead_year: float,
    china_baseline: float,
    points: Optional[list[int]] = None,
) -> list[dict]:
    """Jordan total cost/unit vs annual volume, on the full-overhead basis.

    Reproduces Table 2.4b / 3.4 when variable_unit=465.44 and OH=750,000:
      1,000 -> 1,215.44 ; 10,000 -> 540.44 ; 30,000 -> 490.44.
    """
    if points is None:
        points = [1000, 2500, 5000, 7500, 10000, 15000, 20000, 30000]
    out = []
    for v in points:
        v = max(1, int(v))
        oh_unit = fixed_overhead_year / v
        total = round(variable_unit + oh_unit, 2)
        out.append({
            "volume": v,
            "fixed_oh_unit": round(oh_unit, 2),
            "jordan_total": total,
            "delta_vs_china": round(total - china_baseline, 2),
            "below_china": total <= china_baseline,
        })
    return out


def full_overhead_crossover(variable_unit: float, fixed_overhead_year: float,
                            china_baseline: float) -> Optional[int]:
    """Volume at which Jordan full-overhead cost drops to/below the China baseline."""
    headroom = china_baseline - variable_unit
    if headroom <= 0:
        return None  # variable already above baseline; never crosses
    return int(round(fixed_overhead_year / headroom))


# --------------------------------------------------------------------------
# Warranty-provision sensitivity (Table 3.3)
# --------------------------------------------------------------------------
def warranty_sensitivity(jordan_base: float, china_baseline: float,
                         rates: Optional[list[float]] = None) -> list[dict]:
    if rates is None:
        rates = [0.0, 0.005, 0.0143, 0.02]
    out = []
    for r in rates:
        prov = round(jordan_base * r, 2)
        total = round(jordan_base + prov, 2)
        out.append({
            "rate": r,
            "provision": prov,
            "jordan_total": total,
            "delta_vs_china": round(total - china_baseline, 2),
        })
    return out


if __name__ == "__main__":
    # Base Report Case self-check
    a = config.REPORT_ANCHORS
    base = compute_cost(
        bom=a["bom_total"], scrap_pct=config.SCRAP_PCT,
        labour=5.70, overhead=10.40, inbound=4.50, outbound=2.80,
        warranty_pct=0.0, selling_price=520.0, annual_volume=5000,
        air_share=0.0, air_premium_per_unit=11.87,
    )
    print(f"Jordan standard landed : {base.absorbed_standard_cost}  (expect 475.04)")
    print(f"Delta vs China         : {base.delta_standard:+.2f}  (expect +7.90)")
    print(f"Variable unit cost     : {base.variable_unit_cost}  (expect 465.44)")
    vc = volume_curve(base.variable_unit_cost, a["fixed_overhead_year"], a["china_landed"])
    print("\nVolume curve check:")
    for r in vc:
        if r["volume"] in (1000, 10000, 30000):
            print(f"  {r['volume']:>6}: {r['jordan_total']:>9.2f}  (Δ {r['delta_vs_china']:+.2f})")
    print(f"\nCrossover volume: ~{full_overhead_crossover(base.variable_unit_cost, a['fixed_overhead_year'], a['china_landed']):,} units")
