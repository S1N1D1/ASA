"""
fmea.py - Process FMEA and risk register (report Table C.1 / Appendix C).

Each risk scores Severity (S), Occurrence (O), Detection (D) on 1-10, with
RPN = S x O x D. Shading bands: red >= 125, amber 80-124, green < 80.

High RPN or unresolved critical risks affect the phase recommendation: each risk
is tagged with the phase it blocks (A / B / C / None). The gate engine reads any
OPEN risk with a high RPN that blocks a phase and treats it as a gate concern.
"""
from __future__ import annotations

from dataclasses import dataclass

RPN_RED = 125
RPN_AMBER = 80


@dataclass
class FMEARisk:
    rid: str
    step: str
    failure_mode: str
    affected_ctq: str
    severity: int
    occurrence: int
    detection: int
    control: str
    owner_gate: str
    blocks_phase: str       # 'A' / 'B' / 'C' / 'None'
    status: str = "Open"    # Open / Mitigated / Closed

    @property
    def rpn(self) -> int:
        return self.severity * self.occurrence * self.detection

    @property
    def band(self) -> str:
        r = self.rpn
        if r >= RPN_RED:
            return "Red"
        if r >= RPN_AMBER:
            return "Amber"
        return "Green"

    @property
    def is_critical_open(self) -> bool:
        return self.status == "Open" and self.rpn >= RPN_RED


def default_fmea() -> list[FMEARisk]:
    return [
        FMEARisk("F1", "Plant sizing", "Overhead-absorption volume mismatch",
                 "Landed cost", 6, 6, 5, "Parameterise OH and plant size",
                 "Finance / Pre-Phase B", "B"),
        FMEARisk("F2", "Capacity planning", "Demand below break-even volume",
                 "Landed cost", 8, 6, 3, "Contract-trigger gating",
                 "Ops / Pre-Phase B", "B"),
        FMEARisk("F3", "Origin certification", "Rule-of-origin rejection",
                 "Local content", 8, 4, 4, "Written customs ruling before capex",
                 "Trade / Pre-Phase B", "B"),
        FMEARisk("F4", "PCB outsourcing", "Board-level IP leakage",
                 "IP exposure", 7, 3, 6, "In-house PCB; firmware control; NDA",
                 "Engineering / Phase B", "B"),
        FMEARisk("F5", "Inbound logistics", "Sea-corridor disruption",
                 "OTIF", 6, 5, 4, "Dual corridor; air bridge; buffer",
                 "Logistics / Pre-Phase A", "A"),
        FMEARisk("F6", "After-sales", "Warranty returns above provision",
                 "Field defect rate", 6, 4, 5, "1.43% sensitivity reserve",
                 "Finance / Year 1-3", "None"),
        FMEARisk("F7", "SMT / reflow", "Solder defects (FPY < 98%)",
                 "SMT FPY", 7, 5, 3, "AOI / ICT; process qualification",
                 "Quality / Phase B", "B"),
        FMEARisk("F8", "Inspection", "Defect escapes AOI / ICT",
                 "Field defect rate", 7, 3, 5, "Test-coverage design",
                 "Quality / Phase B", "B"),
        FMEARisk("F9", "Sourcing", "Key-part supplier delay",
                 "OTIF", 7, 5, 3, "Dual-source; planned stock",
                 "Supply chain / Pre-Phase A", "A"),
        FMEARisk("F10", "Reflow / X-ray", "BGA voiding > 25%",
                 "BGA voiding", 8, 4, 3, "Inline X-ray; profile control",
                 "Quality / Phase B", "B"),
        FMEARisk("F11", "Customs classification", "HS-code misclassification",
                 "Local content", 6, 4, 4, "Broker validation",
                 "Trade / Pre-Phase A", "A"),
        FMEARisk("F12", "Clearance", "Customs clearance delay",
                 "OTIF", 5, 4, 4, "Broker; pre-clearance",
                 "Trade / Pre-Phase A", "A"),
        FMEARisk("F13", "Staffing", "SMT / quality-engineer shortage",
                 "SMT FPY", 6, 4, 4, "Recruit / train; locate near Amman",
                 "HR / Pre-Phase A-B", "B"),
        FMEARisk("F14", "Type testing", "Certification first-pass failure",
                 "Certification", 7, 3, 3, "Design-for-compliance; pre-test",
                 "Compliance / Pre-launch", "B"),
        FMEARisk("F15", "Burn-in", "Insufficient rack capacity",
                 "OTIF", 6, 5, 2, "Parallel racks sized to demand",
                 "Mfg eng / Phase A-B", "A"),
        FMEARisk("F16", "Transition", "UAE stock-out during cutover",
                 "UAE stock-out", 8, 3, 3, "Dual-run; transition stock",
                 "Programme / Transition", "A"),
        FMEARisk("F17", "Site selection", "Mafraq coordination/travel cost overrun",
                 "Landed cost", 5, 4, 4, "Resolve breakpoint in Phase 4 model",
                 "Programme / Pre-Phase A", "A"),
    ]


def summarise(risks: list[FMEARisk]) -> dict:
    bands = {"Red": 0, "Amber": 0, "Green": 0}
    for r in risks:
        bands[r.band] += 1
    critical_open = [r for r in risks if r.is_critical_open]
    return {
        "bands": bands,
        "critical_open": critical_open,
        "max_rpn": max((r.rpn for r in risks), default=0),
        "total": len(risks),
    }


def critical_open_for_phase(risks: list[FMEARisk], phase_letter: str) -> list[FMEARisk]:
    """Open red-band risks that block a given phase ('A'/'B'/'C')."""
    return [r for r in risks
            if r.is_critical_open and r.blocks_phase == phase_letter]


if __name__ == "__main__":
    risks = default_fmea()
    s = summarise(risks)
    print(f"Risks: {s['total']} | bands {s['bands']} | max RPN {s['max_rpn']}")
    print("Critical-open (RPN>=125):")
    for r in s["critical_open"]:
        print(f"  {r.rid} {r.failure_mode:38} RPN={r.rpn} blocks={r.blocks_phase}")
