"""
model.py - Central orchestrator for the Acacus MNVR simulator.

Defines the single ScenarioInputs dataclass that every page binds to, the
scenario presets (including the Base Report Case that must reproduce the report
numbers exactly), the input-validation checks, and the `evaluate()` function
that runs the whole engine - costing, local content, KPIs, financials, FMEA,
and the phase-gate recommendation - in one place.

All dashboard pages call evaluate(); none recompute anything locally.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional

from core import config, costing, local_content, kpis, financials, fmea, evidence
from core import gates as gates_mod


# ==========================================================================
# Scenario inputs - the single source the whole app binds to
# ==========================================================================
@dataclass
class ScenarioInputs:
    # --- demand / phase / site ---
    annual_volume: int = 5000
    tested_phase: str = "Phase A"          # the phase the user is testing
    site: str = "KHBTDA - Mafraq"

    # --- cost build-up (USD/unit) ---
    bom_cost: float = 442.78
    scrap_pct: float = 0.02
    direct_labour: float = 5.70
    mfg_overhead: float = 10.40
    inbound_freight: float = 4.50          # sea inbound (base mode)
    outbound_freight: float = 2.80
    fixed_overhead_year: float = 750_000.0

    # --- logistics scenario ---
    air_bridge_on: bool = False            # activates the air-bridge premium
    air_share: float = 0.0                 # share of units on air (0 in base)
    air_premium_per_unit: float = 11.87    # USD/unit air allocation when on

    # --- trade / tax switches ---
    dz_benefit_on: bool = False            # claim the Development-Zone 5% rate
    gafta_benefit_on: bool = False         # claim GAFTA duty-free
    add_validated_local_items: bool = False  # Phase A: add explicitly validated local value
    extra_local_value_usd: float = 0.0

    # --- financial assumptions (design-basis) ---
    selling_price: float = 520.0
    discount_rate: float = 0.12
    capex: float = 600_000.0
    horizon_years: int = 5
    warranty_pct: float = 0.0              # of selling price (base = 0)
    duty_incentive: float = 0.0            # net duty/tax/incentive USD/unit (base = 0)

    # --- KPI values the user can drive (defaults = report targets/benchmarks) ---
    kpi_values: dict = field(default_factory=lambda: dict(config.CTQ_DEFAULTS))

    # --- evidence / equipment readiness flags used by gates ---
    smt_equipment_ready: bool = False
    phase_b_stable: bool = False           # required before Phase C
    customs_ruling_confirmed: bool = False

    # baseline
    china_baseline: float = 467.14


# ==========================================================================
# Presets
# ==========================================================================
def base_report_case() -> ScenarioInputs:
    """The Base Report Case MUST reproduce the report's cost numbers exactly."""
    return ScenarioInputs()  # defaults already encode the report base case


def _preset(**over) -> ScenarioInputs:
    s = base_report_case()
    for k, v in over.items():
        setattr(s, k, v)
    return s


def presets() -> dict[str, ScenarioInputs]:
    conservative_kpis = dict(config.CTQ_DEFAULTS)
    conservative_kpis.update({"oee": 0.70, "smt_fpy": 0.94, "otif": 0.92})
    optimistic_kpis = dict(config.CTQ_DEFAULTS)
    optimistic_kpis.update({"oee": 0.86, "smt_fpy": 0.985, "otif": 0.97,
                            "availability": 0.92, "performance": 0.96, "quality_rate": 0.99})
    highwar_kpis = dict(config.CTQ_DEFAULTS)
    highwar_kpis.update({"field_defect_ppm": 9000.0, "warranty_response": 8.0})
    return {
        "Base Report Case": base_report_case(),
        "Conservative Case": _preset(annual_volume=2500, kpi_values=conservative_kpis,
                                     selling_price=500.0),
        "Optimistic Case": _preset(annual_volume=10000, kpi_values=optimistic_kpis,
                                   selling_price=540.0),
        "Air-Bridge Emergency Case": _preset(air_bridge_on=True, air_share=1.0),
        "Phase B Growth Case": _preset(annual_volume=7500, tested_phase="Phase B",
                                       smt_equipment_ready=True, customs_ruling_confirmed=True,
                                       dz_benefit_on=True,
                                       kpi_values={**config.CTQ_DEFAULTS,
                                                   "oee": 0.80, "smt_fpy": 0.97,
                                                   "local_content": 0.35}),
        "Phase C Expansion Case": _preset(annual_volume=15000, tested_phase="Phase C",
                                          smt_equipment_ready=True, phase_b_stable=True,
                                          customs_ruling_confirmed=True, dz_benefit_on=True,
                                          gafta_benefit_on=True,
                                          kpi_values={**config.CTQ_DEFAULTS,
                                                      "oee": 0.86, "smt_fpy": 0.985,
                                                      "local_content": 0.49,
                                                      "certification": 1.0}),
        "No GAFTA Benefit Case": _preset(gafta_benefit_on=False, dz_benefit_on=False),
        "High Warranty Risk Case": _preset(warranty_pct=0.0143, kpi_values=highwar_kpis),
    }


SITES = ["KA II - Sahab", "Al-Hassan - Irbid", "Al-Tajamouat - Sahab",
         "Al-Muwaqqar - Amman", "KHBTDA - Mafraq"]


# Some presets also advance the evidence register and close FMEA risks, so the
# examiner can see the recommendation actually change (not just the inputs).
def _register_with(updates: dict[str, str]) -> list:
    reg = evidence.default_register()
    for e in reg:
        if e.key in updates:
            e.status = updates[e.key]
    return reg


def _fmea_with(closed_keys: set) -> list:
    risks = fmea.default_fmea()
    for r in risks:
        if r.rid in closed_keys:
            r.status = "Mitigated"
    return risks


# Maps preset name -> (evidence updates, mitigated FMEA risk ids). Presets not
# listed here use the default register / FMEA (the report's current position).
PRESET_EVIDENCE = {
    "Phase B Growth Case": (
        {"roo_method": evidence.CONFIRMED, "hs_code": evidence.CONFIRMED,
         "supplier_qual": evidence.CONFIRMED, "equipment_ready": evidence.CONFIRMED,
         "smt_capability": evidence.CONFIRMED, "cost_basis": evidence.CONFIRMED,
         "site_breakpoint": evidence.CONFIRMED},
        {"F1", "F2", "F3", "F4"}),
    "Phase C Expansion Case": (
        {"roo_method": evidence.CONFIRMED, "hs_code": evidence.CONFIRMED,
         "supplier_qual": evidence.CONFIRMED, "equipment_ready": evidence.CONFIRMED,
         "smt_capability": evidence.CONFIRMED, "cost_basis": evidence.CONFIRMED,
         "site_breakpoint": evidence.CONFIRMED, "certification": evidence.CONFIRMED,
         "oee_pilot": evidence.CONFIRMED, "uae_continuity": evidence.CONFIRMED,
         "pilot_validation": evidence.CONFIRMED},
        {"F1", "F2", "F3", "F4"}),
}


def preset_context(name: str):
    """Return (evidence_reg, fmea_risks) tailored for a preset, or (None, None)."""
    spec = PRESET_EVIDENCE.get(name)
    if not spec:
        return None, None
    ev_updates, closed = spec
    return _register_with(ev_updates), _fmea_with(closed)


# ==========================================================================
# Input validation - detect impossible / inconsistent assumptions
# ==========================================================================
def validate(s: ScenarioInputs) -> list[str]:
    errs: list[str] = []
    if s.annual_volume < 0:
        errs.append("Annual volume cannot be negative.")
    if not (0.0 <= s.air_share <= 1.0):
        errs.append("Air share must be between 0% and 100%.")
    if s.scrap_pct < 0:
        errs.append("Scrap allowance cannot be below 0%.")
    k = s.kpi_values
    if k.get("oee", 0) > 1.0:
        errs.append("OEE cannot exceed 100%.")
    if k.get("smt_fpy", 0) > 1.0:
        errs.append("SMT first-pass yield cannot exceed 100%.")
    if k.get("bga_voiding", 0) < 0:
        errs.append("BGA voiding cannot be below 0%.")
    if k.get("rework_rate", 0) < 0 or k.get("scrap_rate", 0) < 0:
        errs.append("Scrap / rework rate cannot be below 0%.")
    # Trade-benefit consistency (also enforced in local_content with a blocker flag)
    if s.gafta_benefit_on and s.tested_phase == "Phase A":
        errs.append("GAFTA benefit enabled in Phase A (assembly only) - local content "
                    "is well below 40%; this claim is invalid.")
    if s.tested_phase == "Phase B" and not s.smt_equipment_ready:
        errs.append("Phase B is being tested while SMT/PCBA equipment readiness is false.")
    if s.tested_phase == "Phase C" and not s.phase_b_stable:
        errs.append("Phase C is being tested while Phase B stability is false.")
    return errs


# ==========================================================================
# Full evaluation - one call runs the whole engine
# ==========================================================================
@dataclass
class Evaluation:
    inputs: ScenarioInputs
    cost: costing.CostResult
    local: local_content.LocalContentResult
    kpi_statuses: list
    kpi_summary: dict
    finance: financials.FinanceResult
    fmea_risks: list
    fmea_summary: dict
    evidence_reg: list
    evidence_summary: dict
    gates: dict
    recommendation: object
    tier: str
    validation_errors: list


def contract_tier(volume: int) -> str:
    if volume < config.TIER_BOUNDS["small_max"]:
        return "Small"
    if volume <= config.TIER_BOUNDS["medium_max"]:
        return "Medium"
    return "Large"


def evaluate(s: ScenarioInputs,
             evidence_reg: Optional[list] = None,
             fmea_risks: Optional[list] = None) -> Evaluation:
    """Run the entire engine for one scenario and return a bundled Evaluation."""
    if evidence_reg is None:
        evidence_reg = evidence.default_register()
    if fmea_risks is None:
        fmea_risks = fmea.default_fmea()

    errs = validate(s)

    # --- cost ---
    cost = costing.compute_cost(
        bom=s.bom_cost, scrap_pct=s.scrap_pct, labour=s.direct_labour,
        overhead=s.mfg_overhead, inbound=s.inbound_freight, outbound=s.outbound_freight,
        warranty_pct=s.warranty_pct, selling_price=s.selling_price,
        annual_volume=s.annual_volume,
        air_share=(s.air_share if s.air_bridge_on else 0.0),
        air_premium_per_unit=s.air_premium_per_unit,
        duty_incentive=s.duty_incentive, china_baseline=s.china_baseline,
        fixed_overhead_year=s.fixed_overhead_year,
    )

    # --- local content (phase-specific) ---
    local = local_content.compute_local_content(
        phase=s.tested_phase,
        add_validated_local_items=s.add_validated_local_items,
        extra_local_value_usd=s.extra_local_value_usd,
        dz_benefit_on=s.dz_benefit_on, gafta_benefit_on=s.gafta_benefit_on,
        customs_ruling_confirmed=s.customs_ruling_confirmed,
        unit_basis=cost.absorbed_standard_cost,
    )

    # --- KPIs (inject derived values: oee, landed cost, cost delta, local content) ---
    kvals = dict(s.kpi_values)
    a = kvals.get("availability"); p = kvals.get("performance"); q = kvals.get("quality_rate")
    if a is not None and p is not None and q is not None:
        kvals["oee"] = round(a * p * q, 4)
    kvals["landed_cost"] = cost.absorbed_standard_cost
    kvals["cost_delta"] = cost.delta_standard
    kvals["local_content"] = local.lva_pct
    kpi_statuses = kpis.evaluate_all(kvals)
    kpi_summary = kpis.summarise(kpi_statuses)

    # --- financials ---
    fin = financials.compute_finance(
        annual_volume=s.annual_volume, selling_price=s.selling_price,
        variable_unit_cost=cost.variable_unit_cost,
        standard_landed_cost=cost.absorbed_standard_cost,
        china_baseline=s.china_baseline, fixed_overhead_year=s.fixed_overhead_year,
        capex=s.capex, discount_rate=s.discount_rate, horizon_years=s.horizon_years,
        tax_rate=config.TRADE["dz_tax_rate"], dz_benefit_valid=local.dz_claim_valid,
    )

    fmea_summary = fmea.summarise(fmea_risks)

    # --- gates + recommendation ---
    gate_set = gates_mod.build_gates(s, cost, local, kpi_statuses, fin,
                                     evidence_reg, fmea_risks)
    rec = gates_mod.recommend_phase(gate_set, s, cost, local, kpi_statuses, fin,
                                    evidence_reg, fmea_risks)

    ev_summary = evidence.summarise(evidence_reg)

    return Evaluation(
        inputs=s, cost=cost, local=local, kpi_statuses=kpi_statuses,
        kpi_summary=kpi_summary, finance=fin, fmea_risks=fmea_risks,
        fmea_summary=fmea_summary, evidence_reg=evidence_reg,
        evidence_summary=ev_summary, gates=gate_set, recommendation=rec,
        tier=contract_tier(s.annual_volume), validation_errors=errs,
    )
