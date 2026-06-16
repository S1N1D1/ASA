"""
evidence.py - Evidence and validation register.

Holds the report's evidence confirmation register (Appendix E) and the quality/
evidence gates (Appendix A). Each item carries a status from the taxonomy:

    Confirmed | Provisional | Benchmark | Pending | Missing | Blocked

Evidence status FEEDS the phase-gate logic. The gate engine reads specific keyed
items from here, so for example:
    * customs ruling Missing  -> GAFTA claim cannot be Confirmed
    * SMT validation Missing  -> Phase B cannot be recommended
    * certification Pending   -> Phase C cannot be recommended

The default statuses encode the report's current position (most Phase B/C
evidence is Pending/Benchmark; the cost basis is Confirmed). The user can change
any status on the Validation Register page and the gates re-evaluate live.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from core import config

# Status helpers --------------------------------------------------------------
CONFIRMED = "Confirmed"
PROVISIONAL = "Provisional"
BENCHMARK = "Benchmark"
PENDING = "Pending"
MISSING = "Missing"
BLOCKED = "Blocked"

# Which statuses count as "sufficient evidence" for a gate to rely on the item.
SUFFICIENT = {CONFIRMED}
# Benchmark/Provisional are tolerable for a CONDITIONAL pass but not a hard pass.
TOLERABLE = {CONFIRMED, BENCHMARK, PROVISIONAL}


@dataclass
class EvidenceItem:
    key: str
    item: str
    current_evidence: str       # what is held today
    status: str                 # taxonomy status
    required_validation: str
    owner: str
    gate: str                   # the gate it blocks (G1..G10)

    @property
    def is_sufficient(self) -> bool:
        return self.status in SUFFICIENT

    @property
    def is_tolerable(self) -> bool:
        return self.status in TOLERABLE


# Default register (Appendix E + Table A.1 gates). Keys are referenced by gates.py.
def default_register() -> list[EvidenceItem]:
    return [
        EvidenceItem("overhead_absorption",
                     "Overhead-absorption volume behind USD 475.04",
                     "Standard-cost build-up; USD 750k overhead", PROVISIONAL,
                     "Reconcile implied absorption volume with 5,000-10,000-unit sizing",
                     "Finance", "G2"),
        EvidenceItem("roo_method",
                     "Rule-of-origin calculation method",
                     "GAFTA 40% / Dev-Zone 30% (sourced)", PENDING,
                     "Written ruling on which costs count as local and the base used",
                     "Trade", "G6"),
        EvidenceItem("hs_code",
                     "HS classification 8521.90",
                     "Candidate in project cost register", PENDING,
                     "Customs-broker confirmation", "Trade", "G6"),
        EvidenceItem("sea_quote",
                     "Sea & air freight rates",
                     "Freightos / forwarder benchmarks", BENCHMARK,
                     "Contracted carrier and forwarder quotations", "Logistics", "G5"),
        EvidenceItem("supplier_qual",
                     "Key-part supplier qualification",
                     "Single-origin assumed", PENDING,
                     "Dual-source qualification: SSD/MB/PMM/modem", "Supply chain", "G4"),
        EvidenceItem("smt_capability",
                     "SMT FPY and BGA capability",
                     "Benchmark targets", PENDING,
                     "Pilot-lot data to FPY >=98%, BGA <=25%", "Quality", "G7"),
        EvidenceItem("equipment_ready",
                     "PCBA equipment readiness",
                     "Acacus-owned machines; readiness inspection due", PENDING,
                     "Production-ready approval and readiness inspection", "Quality", "G7"),
        EvidenceItem("oee_pilot",
                     "OEE, OTIF, PPM, RMA, burn-in",
                     "Targets with named instruments", PENDING,
                     "Pilot-line measurement per Appendix D", "Operations", "Pre-launch"),
        EvidenceItem("warranty_rate",
                     "Warranty accrual rate",
                     "Base 0; 1.43% benchmark", BENCHMARK,
                     "Set reserve from field RMA data", "Finance", "Year 1+"),
        EvidenceItem("ndaa",
                     "NDAA 889/1260H & FAR posture",
                     "Legal commentary (2026)", PENDING,
                     "Current legal review; component-origin map", "Legal", "G10"),
        EvidenceItem("site_breakpoint",
                     "Site selection breakpoint (Mafraq vs Amman)",
                     "TOPSIS short-list of three", PENDING,
                     "Phase 4 financial resolution of tax-vs-distance", "Programme", "G3"),
        EvidenceItem("cost_basis",
                     "Cost-basis validation (BOM + landed layers)",
                     "Reconciled BOM; standard-cost layers", CONFIRMED,
                     "Replace benchmark freight with contracted quotes", "Finance", "G2"),
        EvidenceItem("uae_continuity",
                     "UAE continuity / cutover plan",
                     "Safety stock 1,000 units; dual-run plan", PROVISIONAL,
                     "Demonstrate zero stock-out through cutover", "Programme", "G9"),
        EvidenceItem("certification",
                     "Certification first-pass (EN 50155, IEC 62368-1, CE, FCC, SASO)",
                     "Compliance target", PENDING,
                     "First-submission type-test results", "Compliance", "G8"),
        EvidenceItem("pilot_validation",
                     "Phase A pilot validation",
                     "Protocol defined (Appendix D)", PENDING,
                     "Run pilot lot; capture build/test/dispatch records", "Operations", "Gate A"),
    ]


def register_index(reg: list[EvidenceItem]) -> dict[str, EvidenceItem]:
    return {e.key: e for e in reg}


def summarise(reg: list[EvidenceItem]) -> dict:
    counts = {s: 0 for s in config.EVIDENCE_STATES}
    for e in reg:
        counts[e.status] = counts.get(e.status, 0) + 1
    confidence = (counts.get(CONFIRMED, 0) / len(reg)) if reg else 0.0
    return {"counts": counts, "confidence": round(confidence, 3), "total": len(reg)}


def confidence_label(confidence: float) -> str:
    if confidence >= 0.6:
        return "High"
    if confidence >= 0.3:
        return "Moderate"
    return "Early / provisional"


if __name__ == "__main__":
    reg = default_register()
    s = summarise(reg)
    print("Evidence summary:", s)
    print("Confidence label:", confidence_label(s["confidence"]))
