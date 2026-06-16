"""
test_acceptance.py - Acceptance-criteria checks for the Acacus MNVR simulator.

Run:  python -m tests.test_acceptance   (from the package root)

Validates:
  1. Base Report Case reproduces the report cost numbers exactly.
  2. Volume sensitivity reproduces Table 2.4b / 3.4.
  3. The phase recommendation changes when inputs / evidence change.
  4. KPI dashboard values are live (recompute from inputs), not hardcoded.
  5. Local content is phase-specific and GAFTA claims are evidence-controlled.
  6. The financial model updates from inputs.
  7. Export produces non-empty CSV and Excel.
"""
from __future__ import annotations

import sys

from core import model, config, costing, kpis, export


PASS, FAIL = "PASS", "FAIL"
_results = []


def check(name, cond, detail=""):
    _results.append((name, cond))
    print(f"  [{PASS if cond else FAIL}] {name}" + (f"  -> {detail}" if detail else ""))


def test_base_case_costs():
    print("\n1. Base Report Case cost numbers")
    ev = model.evaluate(model.base_report_case())
    c = ev.cost
    check("China baseline = 467.14", abs(c.china_baseline - 467.14) < 0.01, f"{c.china_baseline}")
    check("Jordan base = 475.04", abs(c.absorbed_standard_cost - 475.04) < 0.01,
          f"{c.absorbed_standard_cost}")
    check("Difference = 7.90", abs(c.delta_standard - 7.90) < 0.01, f"{c.delta_standard:+.2f}")
    pct = c.delta_standard / c.china_baseline
    check("Difference % ~ 1.7%", abs(pct - 0.017) < 0.002, f"{pct*100:.2f}%")


def test_volume_curve():
    print("\n2. Volume sensitivity (Table 2.4b / 3.4)")
    ev = model.evaluate(model.base_report_case())
    curve = {r["volume"]: r for r in costing.volume_curve(
        ev.cost.variable_unit_cost, config.REPORT_ANCHORS["fixed_overhead_year"], 467.14)}
    check("1,000 units -> 1,215.44", abs(curve[1000]["jordan_total"] - 1215.44) < 0.01,
          f"{curve[1000]['jordan_total']}")
    check("10,000 units -> 540.44", abs(curve[10000]["jordan_total"] - 540.44) < 0.01,
          f"{curve[10000]['jordan_total']}")
    check("30,000 units -> 490.44", abs(curve[30000]["jordan_total"] - 490.44) < 0.01,
          f"{curve[30000]['jordan_total']}")


def test_recommendation_changes():
    print("\n3. Phase recommendation responds to inputs / evidence")
    base = model.evaluate(model.base_report_case())
    base_rec = base.recommendation.recommended_phase

    ps = model.presets()
    reg_b, fm_b = model.preset_context("Phase B Growth Case")
    growth = model.evaluate(ps["Phase B Growth Case"], evidence_reg=reg_b, fmea_risks=fm_b)
    reg_c, fm_c = model.preset_context("Phase C Expansion Case")
    expand = model.evaluate(ps["Phase C Expansion Case"], evidence_reg=reg_c, fmea_risks=fm_c)

    check("Base case recommends Phase A", base_rec == "Phase A", base_rec)
    check("Base case holds Phase B", base.recommendation.phase_b_status == "Hold",
          base.recommendation.phase_b_status)
    check("Growth case unlocks Phase B (>= conditional)",
          growth.recommendation.recommended_phase in ("Phase B", "Phase C"),
          growth.recommendation.recommended_phase)
    check("Expansion case reaches Phase C",
          expand.recommendation.recommended_phase == "Phase C",
          expand.recommendation.recommended_phase)
    check("Recommendation actually differs across scenarios",
          len({base_rec, growth.recommendation.recommended_phase,
               expand.recommendation.recommended_phase}) >= 2)


def test_kpi_live():
    print("\n4. KPI dashboard is live (not hardcoded)")
    s1 = model.base_report_case()
    ev1 = model.evaluate(s1)
    oee1 = next(k for k in ev1.kpi_statuses if k.key == "oee")

    s2 = model.base_report_case()
    s2.kpi_values = dict(s2.kpi_values)
    s2.kpi_values.update({"availability": 0.80, "performance": 0.80, "quality_rate": 0.90})
    ev2 = model.evaluate(s2)
    oee2 = next(k for k in ev2.kpi_statuses if k.key == "oee")

    check("OEE recomputes from a*p*q when inputs change",
          oee1.value != oee2.value, f"{oee1.value} -> {oee2.value}")
    check("Lowered OEE moves status toward Fail",
          oee2.status in ("Fail", "Warning"), oee2.status)
    # landed cost KPI tracks the cost engine
    lc_kpi = next(k for k in ev1.kpi_statuses if k.key == "landed_cost")
    check("Landed-cost KPI equals cost engine output",
          abs(lc_kpi.value - ev1.cost.absorbed_standard_cost) < 0.01, f"{lc_kpi.value}")


def test_local_content_evidence():
    print("\n5. Local content phase-specific + evidence-controlled")
    # Phase A GAFTA claim must be blocked
    sA = model.base_report_case(); sA.tested_phase = "Phase A"; sA.gafta_benefit_on = True
    evA = model.evaluate(sA)
    check("Phase A local content below 40%", evA.local.lva_pct < 0.40, f"{evA.local.lva_pct*100:.0f}%")
    check("Phase A GAFTA claim blocked",
          any("BLOCKED" in f for f in evA.local.flags), "blocked flag present")
    # Phase C with confirmed ruling can validate GAFTA
    reg_c, fm_c = model.preset_context("Phase C Expansion Case")
    evC = model.evaluate(model.presets()["Phase C Expansion Case"],
                         evidence_reg=reg_c, fmea_risks=fm_c)
    check("Phase C local content clears thresholds", evC.local.lva_pct >= 0.40,
          f"{evC.local.lva_pct*100:.0f}%")
    # Fixed overhead must NOT inflate Phase A above thresholds even at tiny volume
    sLow = model.base_report_case(); sLow.tested_phase = "Phase A"; sLow.annual_volume = 100
    evLow = model.evaluate(sLow)
    check("Tiny-volume Phase A still below Dev-Zone 30% (no OH inflation)",
          evLow.local.lva_pct < 0.30, f"{evLow.local.lva_pct*100:.0f}%")


def test_financials_update():
    print("\n6. Financial model updates from inputs")
    s1 = model.base_report_case(); s1.annual_volume = 5000
    s2 = model.base_report_case(); s2.annual_volume = 20000
    f1 = model.evaluate(s1).finance
    f2 = model.evaluate(s2).finance
    check("Revenue scales with volume", f2.revenue > f1.revenue, f"{f1.revenue} -> {f2.revenue}")
    check("Full-OH unit cost falls with volume", f2.unit_cost_full < f1.unit_cost_full,
          f"{f1.unit_cost_full} -> {f2.unit_cost_full}")
    check("NPV changes with volume", f1.npv != f2.npv, f"{f1.npv} -> {f2.npv}")


def test_exports():
    print("\n7. Export integrity")
    ev = model.evaluate(model.base_report_case())
    csv = export.to_csv(ev)
    xlsx = export.to_excel(ev)
    check("CSV non-empty", len(csv) > 200, f"{len(csv)} bytes")
    check("Excel non-empty", len(xlsx) > 1000, f"{len(xlsx)} bytes")


def test_validation_checks():
    print("\n8. Input validation detects impossible assumptions")
    s = model.base_report_case()
    s.kpi_values = dict(s.kpi_values); s.kpi_values["oee"] = 1.5
    s.air_share = 1.5; s.annual_volume = -10
    errs = model.validate(s)
    check("OEE > 100% caught", any("OEE" in e for e in errs))
    check("Air > 100% caught", any("Air" in e for e in errs))
    check("Negative volume caught", any("negative" in e.lower() for e in errs))


def main():
    test_base_case_costs()
    test_volume_curve()
    test_recommendation_changes()
    test_kpi_live()
    test_local_content_evidence()
    test_financials_update()
    test_exports()
    test_validation_checks()

    total = len(_results)
    passed = sum(1 for _n, c in _results if c)
    print(f"\n{'='*52}\nRESULT: {passed}/{total} checks passed.")
    failed = [n for n, c in _results if not c]
    if failed:
        print("FAILED:")
        for n in failed:
            print(f"  - {n}")
        sys.exit(1)
    print("All acceptance checks passed.")


if __name__ == "__main__":
    main()
