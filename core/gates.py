"""
gates.py - Phase-gate decision engine.

This is where everything converges. Each gate (Phase A / B / C) is a set of
evidence-based CONDITIONS, not a calendar phase. A condition's pass/warn/fail is
derived LIVE from:
  * the cost model        (e.g. financial tolerability at the chosen volume)
  * the KPI statuses      (e.g. SMT FPY, OEE, OTIF, BGA - blocker KPIs)
  * the local-content engine (Dev-Zone / GAFTA threshold + valid claim)
  * the evidence register  (customs ruling, SMT validation, certification...)
  * the FMEA register      (open red-band risks blocking a phase)
  * the contract tier      (volume trigger for Phase B)

Decision logic is CONJUNCTIVE: a single failed critical condition forces HOLD,
regardless of how many others pass. The recommendation engine then derives the
recommended phase from the gate states and lists blockers, warnings, and the
corrective actions required to unlock the next phase.

The user does NOT pick the outcome. They set assumptions / evidence; the engine
computes Phase A / B / C.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from core import config
from core import evidence as ev_mod
from core import fmea as fmea_mod


class GateStatus(str, Enum):
    GO = "GO"
    HOLD = "HOLD"
    PARTIAL = "PARTIAL"


@dataclass
class GateCondition:
    requirement: str
    status: GateStatus          # GO / PARTIAL / HOLD (computed live)
    is_critical: bool
    detail: str = ""
    corrective: str = ""

    @property
    def passes(self) -> bool:
        return self.status == GateStatus.GO


@dataclass
class PhaseGate:
    phase: str                  # "Phase A" / "Phase B" / "Phase C"
    title: str
    conditions: list[GateCondition]

    @property
    def critical(self) -> list[GateCondition]:
        return [c for c in self.conditions if c.is_critical]

    @property
    def failed_critical(self) -> list[GateCondition]:
        return [c for c in self.critical if c.status == GateStatus.HOLD]

    @property
    def warning_conditions(self) -> list[GateCondition]:
        return [c for c in self.conditions if c.status == GateStatus.PARTIAL]

    @property
    def pass_count(self) -> int:
        return sum(1 for c in self.conditions if c.passes)

    @property
    def decision(self) -> GateStatus:
        if self.failed_critical:
            return GateStatus.HOLD
        if all(c.passes for c in self.conditions):
            return GateStatus.GO
        return GateStatus.PARTIAL

    @property
    def decision_reason(self) -> str:
        d = self.decision
        if d == GateStatus.HOLD:
            names = "; ".join(c.requirement for c in self.failed_critical)
            return f"HOLD - critical condition(s) not met: {names}."
        if d == GateStatus.PARTIAL:
            n = len(self.conditions) - self.pass_count
            return (f"CONDITIONAL - no critical blocker, but {n} condition(s) "
                    f"still open. Proceed only with documented corrective actions.")
        return "GO - all conditions satisfied under the current scenario and evidence."


# --------------------------------------------------------------------------
# Small helpers that translate live state into a GO / PARTIAL / HOLD condition
# --------------------------------------------------------------------------
def _kpi(kpi_statuses, key):
    return next((k for k in kpi_statuses if k.key == key), None)


def _kpi_condition(kpi_statuses, key, *, critical, label=None):
    k = _kpi(kpi_statuses, key)
    if k is None or k.value is None:
        st = GateStatus.HOLD if critical else GateStatus.PARTIAL
        return GateCondition(label or key, st, critical,
                             "No value - pending evidence.",
                             "Capture the measurement in pilot.")
    if k.status == "Pass":
        st = GateStatus.GO
    elif k.status == "Warning":
        st = GateStatus.PARTIAL
    else:  # Fail
        st = GateStatus.HOLD if critical else GateStatus.PARTIAL
    label = label or k.name
    from core import kpis as _kpis
    detail = f"{_kpis.fmt_value(k.value, k.unit)} vs target."
    return GateCondition(label, st, critical, detail, k.corrective_action)


def _evidence_condition(reg_idx, key, requirement, *, critical):
    item = reg_idx.get(key)
    if item is None:
        return GateCondition(requirement, GateStatus.PARTIAL, critical,
                             "Item not in register.", "")
    if item.is_sufficient:
        st = GateStatus.GO
    elif item.is_tolerable:
        st = GateStatus.PARTIAL
    else:
        st = GateStatus.HOLD if critical else GateStatus.PARTIAL
    return GateCondition(requirement, st, critical,
                         f"Evidence: {item.status} ({item.current_evidence}).",
                         item.required_validation)


# --------------------------------------------------------------------------
# Gate builders (live)
# --------------------------------------------------------------------------
def _phase_a(s, cost, local, kpi_statuses, fin, reg_idx, fmea_risks) -> PhaseGate:
    C = []
    # Financial tolerability under the selected scenario (standard cost view).
    # Phase A's case is lead time + continuity, not cost; a positive premium is
    # tolerable (PARTIAL), but a runaway full-overhead cost at tiny volume warns.
    cost_ok = cost.delta_standard <= 25.0
    C.append(GateCondition(
        "Jordan assembly financially tolerable (standard cost)",
        GateStatus.GO if cost_ok else GateStatus.PARTIAL, False,
        f"Standard landed delta vs China {cost.delta_standard:+.2f} USD/unit.",
        "Phase A is justified on lead time/continuity, not unit cost."))
    # Lead-time CTQs
    C.append(_kpi_condition(kpi_statuses, "lead_jordan", critical=True))
    C.append(_kpi_condition(kpi_statuses, "lead_saudi", critical=True))
    # UAE transition continuity (stock-out = 0)
    C.append(_kpi_condition(kpi_statuses, "uae_stockout", critical=True,
                            label="UAE transition stock-out days = 0"))
    # OEE planning target >= 75% (or corrective action)
    oee = _kpi(kpi_statuses, "oee")
    oee_ok = oee is not None and oee.value is not None and oee.value >= config.OEE_YEAR1_FLOOR
    C.append(GateCondition(
        "OEE planning target >= 75% (or corrective action defined)",
        GateStatus.GO if oee_ok else GateStatus.PARTIAL, False,
        f"OEE {oee.value*100:.0f}%." if oee and oee.value is not None else "OEE pending.",
        "Define corrective action to reach the 75% Year-1 floor."))
    # OTIF achievable
    C.append(_kpi_condition(kpi_statuses, "otif", critical=True))
    # Assembly/test/burn-in/QA resources (pilot validation evidence)
    C.append(_evidence_condition(reg_idx, "pilot_validation",
                                 "Assembly, test, burn-in & QA resources available",
                                 critical=False))
    # UAE continuity evidence (transition stock / cutover)
    C.append(_evidence_condition(reg_idx, "uae_continuity",
                                 "UAE continuity / cutover plan ready", critical=True))
    # No open red-band FMEA risk that blocks Phase A
    a_risks = fmea_mod.critical_open_for_phase(fmea_risks, "A")
    C.append(GateCondition(
        "No critical (RPN>=125) open risk blocking Phase A",
        GateStatus.GO if not a_risks else GateStatus.HOLD, True,
        ("None." if not a_risks else
         "; ".join(f"{r.rid} {r.failure_mode}" for r in a_risks)),
        "Close or mitigate the blocking risk before commercial ramp."))
    return PhaseGate("Phase A", "Jordan assembly", C)


def _phase_b(s, cost, local, kpi_statuses, fin, reg_idx, fmea_risks) -> PhaseGate:
    C = []
    # Volume trigger: confirmed large contract OR accumulating medium demand.
    vol = s.annual_volume
    if vol > config.PHASE_B_VOLUME_STRONG:
        vst, vdetail = GateStatus.GO, f"{vol:,} units/yr - large-tier (strong trigger)."
    elif vol >= config.PHASE_B_VOLUME_TRIGGER:
        vst, vdetail = GateStatus.PARTIAL, f"{vol:,} units/yr - medium-tier (accumulating demand)."
    else:
        vst, vdetail = GateStatus.HOLD, f"{vol:,} units/yr - below the Phase B volume trigger."
    C.append(GateCondition("Committed volume supports Phase B", vst, True, vdetail,
                           "Secure a large contract or a stable medium-contract base."))
    # Overhead absorption at the committed volume
    absorb_ok = fin.unit_cost_full <= cost.china_baseline * 1.10
    C.append(GateCondition(
        "Annual volume supports overhead absorption",
        GateStatus.GO if absorb_ok else GateStatus.PARTIAL, True,
        f"Full-overhead unit cost ${fin.unit_cost_full:,.2f} at this volume.",
        "Ramp volume or right-size the USD 750k fixed overhead."))
    # SMT/PCBA equipment readiness (input flag + evidence)
    eq_ok = s.smt_equipment_ready and reg_idx.get("equipment_ready") and \
        reg_idx["equipment_ready"].is_tolerable
    C.append(GateCondition(
        "SMT/PCBA equipment readiness confirmed",
        GateStatus.GO if (s.smt_equipment_ready and reg_idx.get("equipment_ready") and reg_idx["equipment_ready"].is_sufficient)
        else (GateStatus.PARTIAL if s.smt_equipment_ready else GateStatus.HOLD), True,
        f"Equipment readiness flag = {s.smt_equipment_ready}.",
        "Procure / recommission and inspect the SMT line (Gate G7)."))
    # SMT FPY (>=98 target, >=95 acceptable with corrective action)
    C.append(_kpi_condition(kpi_statuses, "smt_fpy", critical=True))
    # BGA voiding <= 25%
    C.append(_kpi_condition(kpi_statuses, "bga_voiding", critical=True))
    # OEE >= 75%
    C.append(_kpi_condition(kpi_statuses, "oee", critical=True))
    # OTIF >= 95%
    C.append(_kpi_condition(kpi_statuses, "otif", critical=True))
    # Burn-in / rework / scrap within thresholds (warnings)
    C.append(_kpi_condition(kpi_statuses, "burn_in_fail", critical=False))
    C.append(_kpi_condition(kpi_statuses, "rework_rate", critical=False))
    C.append(_kpi_condition(kpi_statuses, "scrap_rate", critical=False))
    # Customs / local-content ruling available (GAFTA / Dev-Zone)
    C.append(_evidence_condition(reg_idx, "roo_method",
                                 "Customs / rule-of-origin ruling available", critical=True))
    # Local-content pathway credible (clears Dev-Zone at least)
    dz_ok = local.lva_pct >= config.TRADE["dz_threshold"]
    C.append(GateCondition(
        "Local-content / rule-of-origin pathway credible",
        GateStatus.GO if dz_ok else GateStatus.PARTIAL, True,
        f"Local value added {local.lva_pct*100:.0f}% ({local.dz_status} vs 30% Dev-Zone).",
        "Localise PCBA + custom items to clear the threshold."))
    # Supplier qualification + equipment validation not missing
    C.append(_evidence_condition(reg_idx, "supplier_qual",
                                 "Supplier qualification & validated costs", critical=True))
    # Financial model does not fail the hurdle
    C.append(GateCondition(
        "Financial model within management hurdle",
        GateStatus.GO if fin.meets_hurdle else GateStatus.PARTIAL, False,
        f"NPV ${fin.npv:,.0f} at {fin.discount_rate*100:.0f}% hurdle.",
        "Improve volume/price or defer capital until the case clears."))
    # No open red-band FMEA risk blocking Phase B
    b_risks = fmea_mod.critical_open_for_phase(fmea_risks, "B")
    C.append(GateCondition(
        "No critical (RPN>=125) open risk blocking Phase B",
        GateStatus.GO if not b_risks else GateStatus.HOLD, True,
        ("None." if not b_risks else
         "; ".join(f"{r.rid} {r.failure_mode} (RPN {r.rpn})" for r in b_risks)),
        "Close or mitigate the blocking FMEA risks (e.g. RoO ruling, IP control)."))
    return PhaseGate("Phase B", "In-house PCBA & custom items", C)


def _phase_c(s, cost, local, kpi_statuses, fin, reg_idx, fmea_risks) -> PhaseGate:
    C = []
    # Phase B performance stable
    C.append(GateCondition(
        "Phase B performance stable",
        GateStatus.GO if s.phase_b_stable else GateStatus.HOLD, True,
        f"Phase B stable flag = {s.phase_b_stable}.",
        "Demonstrate stable Phase B yield, OTIF and cost before Phase C."))
    # Higher volume / broader-MENA demand justifies deeper integration
    vol_ok = s.annual_volume > config.PHASE_B_VOLUME_STRONG
    C.append(GateCondition(
        "Higher volume & broader-MENA demand justify deeper integration",
        GateStatus.GO if vol_ok else GateStatus.PARTIAL, True,
        f"{s.annual_volume:,} units/yr.",
        "Confirm broader-MENA contract base / roadmap demand."))
    # Product-variant roadmap active
    C.append(_kpi_condition(kpi_statuses, "variant_readiness", critical=False,
                            label="Product-variant roadmap active (<=3 months)"))
    # Local-content supports stronger RoO (clears GAFTA 40%)
    gafta_ok = local.lva_pct >= config.TRADE["gafta_threshold"]
    C.append(GateCondition(
        "Local content supports stronger rule-of-origin (>=40% GAFTA)",
        GateStatus.GO if gafta_ok else GateStatus.PARTIAL, True,
        f"Local value added {local.lva_pct*100:.0f}% ({local.gafta_status} vs 40% GAFTA).",
        "Deepen local sourcing / non-Chinese variants to clear GAFTA."))
    # Local supplier integration evidence confirmed
    C.append(_evidence_condition(reg_idx, "supplier_qual",
                                 "Local supplier integration evidence confirmed", critical=True))
    # Certification & regulatory compliance complete
    C.append(_kpi_condition(kpi_statuses, "certification", critical=True))
    C.append(_evidence_condition(reg_idx, "certification",
                                 "Certification evidence complete", critical=True))
    # FMEA high-risk items controlled + corrective actions closed
    open_red = [r for r in fmea_risks if r.is_critical_open]
    C.append(GateCondition(
        "FMEA high-risk items controlled / corrective actions closed",
        GateStatus.GO if not open_red else GateStatus.HOLD, True,
        ("All red-band risks closed/mitigated." if not open_red
         else f"{len(open_red)} red-band risk(s) still open."),
        "Close the remaining red-band FMEA actions before Phase C."))
    return PhaseGate("Phase C", "Deeper local supplier integration", C)


def build_gates(s, cost, local, kpi_statuses, fin, evidence_reg, fmea_risks) -> dict:
    reg_idx = ev_mod.register_index(evidence_reg)
    return {
        "Phase A": _phase_a(s, cost, local, kpi_statuses, fin, reg_idx, fmea_risks),
        "Phase B": _phase_b(s, cost, local, kpi_statuses, fin, reg_idx, fmea_risks),
        "Phase C": _phase_c(s, cost, local, kpi_statuses, fin, reg_idx, fmea_risks),
    }


# --------------------------------------------------------------------------
# Recommendation engine
# --------------------------------------------------------------------------
@dataclass
class Recommendation:
    headline: str
    recommended_phase: str          # highest phase cleared to start ("Phase A" / "None")
    recommended_status: GateStatus
    phase_b_status: str             # "Unlocked" / "Hold" / "Conditional"
    phase_c_status: str             # "Justified" / "Not justified" / "Conditional"
    rationale: str
    main_blockers: list[str]
    warning_conditions: list[str]
    critical_kpis_failed: list[str]
    evidence_gaps: list[str]
    corrective_actions: list[str]
    provisional: bool = True


def _status_word(d: GateStatus, justified_word: str, hold_word: str) -> str:
    if d == GateStatus.GO:
        return justified_word
    if d == GateStatus.PARTIAL:
        return "Conditional"
    return hold_word


def recommend_phase(gate_set, s, cost, local, kpi_statuses, fin,
                    evidence_reg, fmea_risks) -> Recommendation:
    order = ["Phase A", "Phase B", "Phase C"]
    go_phase, go_status = "None", GateStatus.HOLD
    for name in order:
        d = gate_set[name].decision
        if d in (GateStatus.GO, GateStatus.PARTIAL):
            go_phase, go_status = name, d
        else:
            break  # conjunctive: cannot recommend a later phase past a HOLD

    gb = gate_set["Phase B"].decision
    gc = gate_set["Phase C"].decision
    phase_b_word = _status_word(gb, "Unlocked", "Hold")
    phase_c_word = _status_word(gc, "Justified", "Not justified")

    # The phase being held that we want to unlock next
    if go_phase == "Phase A":
        next_phase = "Phase B"
    elif go_phase == "Phase B":
        next_phase = "Phase C"
    else:
        next_phase = "Phase A" if go_phase == "None" else "Phase C"

    next_gate = gate_set.get(next_phase, gate_set["Phase B"])
    main_blockers = [c.requirement for c in next_gate.failed_critical]
    warnings = [c.requirement for c in next_gate.warning_conditions]

    # Critical KPI fails (blocker-class)
    crit_kpis = [k.name for k in kpi_statuses if k.is_blocker_fail]

    # Evidence gaps (not yet sufficient) on the next phase's evidence-backed conditions
    evidence_gaps = []
    for e in evidence_reg:
        if e.status in (ev_mod.PENDING, ev_mod.MISSING, ev_mod.BLOCKED):
            evidence_gaps.append(f"{e.item} ({e.status})")

    # Corrective actions: the blocking conditions phrased as work
    corrective = []
    for c in next_gate.failed_critical:
        if c.corrective:
            corrective.append(c.corrective)
    for c in next_gate.warning_conditions:
        if c.corrective and c.corrective not in corrective:
            corrective.append(c.corrective)

    # Headline + rationale
    if go_phase == "None":
        headline = "Hold - not ready to start any phase"
        rationale = ("A critical Phase A condition is unmet under the current "
                     "scenario and evidence. Resolve the Phase A blockers first.")
    else:
        title = gate_set[go_phase].title
        verb = "Proceed with" if go_status == GateStatus.GO else "Proceed (with corrective actions) with"
        headline = f"{verb} {go_phase}"
        if go_status == GateStatus.GO:
            rationale = (f"{go_phase} ({title}) clears all of its conditions under this "
                         f"scenario. {next_phase} is {('Unlocked' if next_phase=='Phase B' and gb==GateStatus.GO else phase_b_word if next_phase=='Phase B' else phase_c_word)}; "
                         f"commit only to {go_phase} now and pursue the next-phase evidence in parallel.")
        else:
            rationale = (f"{go_phase} ({title}) has no critical blocker but some open "
                         f"conditions - proceed with documented corrective actions. "
                         f"{next_phase} remains conditional pending its critical evidence.")

    return Recommendation(
        headline=headline,
        recommended_phase=go_phase,
        recommended_status=go_status,
        phase_b_status=phase_b_word,
        phase_c_status=phase_c_word,
        rationale=rationale,
        main_blockers=main_blockers,
        warning_conditions=warnings,
        critical_kpis_failed=crit_kpis,
        evidence_gaps=evidence_gaps[:8],
        corrective_actions=corrective[:8],
        provisional=True,
    )


if __name__ == "__main__":
    from core import model
    ev = model.evaluate(model.base_report_case())
    print("RECOMMENDATION:", ev.recommendation.headline)
    print("  Phase B:", ev.recommendation.phase_b_status,
          "| Phase C:", ev.recommendation.phase_c_status)
    print("  Blockers:", ev.recommendation.main_blockers[:4])
    for name, g in ev.gates.items():
        print(f"  {name}: {g.decision.value} ({g.pass_count}/{len(g.conditions)})")
