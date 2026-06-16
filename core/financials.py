"""
financials.py - Financial model for the simulator.

Builds revenue, contribution, EBITDA, NPV, IRR, simple payback and break-even
volume from the cost model output and the user's financial assumptions. Also
provides one-variable sensitivity sweeps (volume, price, cost, air freight,
warranty, scrap, discount rate).

All financial assumptions are design-basis placeholders and are clearly labelled
as such; the model updates live from user inputs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from core import config


@dataclass
class FinanceResult:
    annual_volume: int
    selling_price: float
    unit_cost_full: float          # full-overhead unit cost at this volume
    unit_cost_standard: float      # standard landed cost
    revenue: float
    total_annual_cost: float       # variable*volume + fixed overhead
    gross_margin_usd: float
    gross_margin_pct: float
    unit_margin: float
    annual_contribution: float     # (price - variable) * volume
    fixed_overhead_year: float
    ebitda: float                  # contribution - fixed overhead (pre-tax operating)
    tax_rate: float
    after_tax_operating: float
    cost_delta_vs_china: float

    capex: float
    discount_rate: float
    horizon_years: int
    cash_flows: list[float]
    npv: Optional[float]
    irr: Optional[float]
    payback_years: Optional[float]
    break_even_volume: Optional[int]

    meets_hurdle: bool
    note: str = ("Illustrative: capex, opex, selling price and discount rate are "
                 "design-basis assumptions, not booked figures.")


def _npv(rate: float, flows: list[float]) -> float:
    return sum(cf / ((1 + rate) ** t) for t, cf in enumerate(flows))


def _irr(flows: list[float]) -> Optional[float]:
    """Bisection IRR; returns None if there is no sign change."""
    if not flows or all(f >= 0 for f in flows) or all(f <= 0 for f in flows):
        return None
    lo, hi = -0.9, 5.0
    f_lo = _npv(lo, flows)
    if f_lo * _npv(hi, flows) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = _npv(mid, flows)
        if abs(f_mid) < 1e-7:
            return mid
        if f_lo * f_mid < 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def compute_finance(
    *,
    annual_volume: int,
    selling_price: float,
    variable_unit_cost: float,
    standard_landed_cost: float,
    china_baseline: float,
    fixed_overhead_year: float,
    capex: float,
    discount_rate: float,
    horizon_years: int,
    tax_rate: float,
    dz_benefit_valid: bool,
) -> FinanceResult:
    volume = max(1, int(annual_volume))

    fixed_oh_unit = fixed_overhead_year / volume
    unit_cost_full = round(variable_unit_cost + fixed_oh_unit, 2)

    revenue = round(selling_price * volume, 2)
    total_annual_cost = round(variable_unit_cost * volume + fixed_overhead_year, 2)
    unit_margin = round(selling_price - unit_cost_full, 2)
    gross_margin_usd = round(revenue - total_annual_cost, 2)
    gross_margin_pct = round(gross_margin_usd / revenue, 4) if revenue else 0.0
    annual_contribution = round((selling_price - variable_unit_cost) * volume, 2)
    ebitda = round(annual_contribution - fixed_overhead_year, 2)

    # Apply the Development-Zone tax rate only if the benefit claim is valid;
    # otherwise use the higher below-threshold rate.
    effective_tax = tax_rate if dz_benefit_valid else config.TRADE["dz_tax_rate_below"]
    after_tax = ebitda * (1 - effective_tax) if ebitda > 0 else ebitda
    after_tax = round(after_tax, 2)

    flows = [-capex] + [after_tax] * horizon_years
    npv = round(_npv(discount_rate, flows), 0)
    irr = _irr(flows)
    irr = round(irr, 4) if irr is not None else None

    # Simple payback
    cum, payback = -capex, None
    for yr in range(1, horizon_years + 1):
        cum += after_tax
        if cum >= 0 and after_tax:
            prev = cum - after_tax
            payback = round(yr - 1 + (-prev / after_tax), 2)
            break

    # Break-even volume: where contribution covers fixed overhead.
    cps = selling_price - variable_unit_cost
    be = int(round(fixed_overhead_year / cps)) if cps > 0 else None

    return FinanceResult(
        annual_volume=volume, selling_price=selling_price,
        unit_cost_full=unit_cost_full, unit_cost_standard=standard_landed_cost,
        revenue=revenue, total_annual_cost=total_annual_cost,
        gross_margin_usd=gross_margin_usd, gross_margin_pct=gross_margin_pct,
        unit_margin=unit_margin, annual_contribution=annual_contribution,
        fixed_overhead_year=fixed_overhead_year, ebitda=ebitda,
        tax_rate=effective_tax, after_tax_operating=after_tax,
        cost_delta_vs_china=round(standard_landed_cost - china_baseline, 2),
        capex=capex, discount_rate=discount_rate, horizon_years=horizon_years,
        cash_flows=[round(f, 0) for f in flows], npv=npv, irr=irr,
        payback_years=payback, break_even_volume=be,
        meets_hurdle=(npv is not None and npv >= config.FINANCE_DEFAULTS["npv_hurdle"]),
    )


# --------------------------------------------------------------------------
# One-variable sensitivity
# --------------------------------------------------------------------------
def sensitivity_sweep(base_kwargs: dict, variable: str,
                      values: list[float]) -> list[dict]:
    """Sweep one financial variable and report NPV / margin / unit cost."""
    out = []
    for v in values:
        kw = dict(base_kwargs)
        kw[variable] = v
        r = compute_finance(**kw)
        out.append({
            "value": v,
            "npv": r.npv,
            "ebitda": r.ebitda,
            "unit_cost_full": r.unit_cost_full,
            "gross_margin_pct": r.gross_margin_pct,
            "irr": r.irr,
        })
    return out


if __name__ == "__main__":
    r = compute_finance(
        annual_volume=5000, selling_price=520.0, variable_unit_cost=465.44,
        standard_landed_cost=475.04, china_baseline=467.14,
        fixed_overhead_year=750000.0, capex=600000.0, discount_rate=0.12,
        horizon_years=5, tax_rate=0.05, dz_benefit_valid=False,
    )
    print(f"Revenue        : ${r.revenue:,.0f}")
    print(f"EBITDA         : ${r.ebitda:,.0f}")
    print(f"Unit cost(full): ${r.unit_cost_full}")
    print(f"NPV            : ${r.npv:,.0f}")
    print(f"IRR            : {r.irr*100:.1f}%" if r.irr else "IRR: n/a")
    print(f"Payback        : {r.payback_years} yrs")
    print(f"Break-even vol : {r.break_even_volume:,} units")
    print(f"Meets hurdle   : {r.meets_hurdle}")
