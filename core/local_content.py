"""
local_content.py - Rule-of-origin and local-value-added engine.

Implements the report's central rule-of-origin finding (section 3.8, Table 3.8):

  * Local content is PHASE-SPECIFIC. Phase A is assembly only, so its local value
    added is the conversion cost (a single-digit % of a ~USD 475 unit) and sits
    BELOW both thresholds. Phase B brings PCBA + custom items in-house and lands
    in the 30-40% band. Phase C reaches above 40%.

  * Fixed overhead is NEVER allowed to push Phase A local content past the
    thresholds. Local value is built from cost layers (conversion + in-house
    added value), not from spreading fixed overhead onto low volume.

  * The two thresholds are the 30% Development-Zone rate-step and the 40% GAFTA
    rule of origin. A benefit claim is only valid when (a) the phase clears the
    threshold AND (b) the supporting customs evidence is confirmed. Switching a
    benefit on without evidence is flagged as a BLOCKED / invalid assumption.
"""
from __future__ import annotations

from dataclasses import dataclass

from core import config


@dataclass
class LocalContentResult:
    phase: str
    local_value_added_usd: float    # USD/unit of local value added
    unit_basis: float               # USD/unit basis the % is taken against
    lva_pct: float                  # local value added as a fraction

    dz_threshold: float
    gafta_threshold: float
    dz_status: str                  # 'Clears' / 'At margin' / 'Below'
    gafta_status: str

    claim_allowed_by_phase: bool    # does the phase structurally allow a claim?
    dz_claim_valid: bool            # claim valid (threshold + evidence)?
    gafta_claim_valid: bool
    driver: str
    note: str
    flags: list[str]                # warnings / blockers


def _layer(jordan_cost, key: str) -> float:
    """Pull a Jordan cost-layer value (USD/unit) from the standard build-up."""
    for k, _l, _c, jordan in config.COST_LAYERS:
        if k == key:
            return jordan
    return 0.0


def compute_local_content(
    *,
    phase: str,
    # user-controllable inputs:
    add_validated_local_items: bool = False,   # Phase A: explicitly add validated local value
    extra_local_value_usd: float = 0.0,        # additional confirmed local value (USD/unit)
    dz_benefit_on: bool = False,               # user switched the Dev-Zone benefit on
    gafta_benefit_on: bool = False,            # user switched the GAFTA benefit on
    # evidence status (from the validation register):
    customs_ruling_confirmed: bool = False,
    unit_basis: float = config.REPORT_ANCHORS["jordan_landed"],
) -> LocalContentResult:
    """Compute phase-specific local value added and validate any benefit claim."""
    band = config.LOCAL_CONTENT_BANDS[phase]
    flags: list[str] = []

    # --- Build local value added from COST LAYERS, never from fixed overhead ---
    if phase == "Phase A":
        # Conversion value only: labour + overhead + local handling/packaging.
        local_value = (_layer(None, "labour") + _layer(None, "overhead")
                       + config.LOCAL_VALUE_ITEMS["phase_a_local_handling"])
        # The user may add explicitly validated local items (e.g. local harness/enclosure).
        if add_validated_local_items:
            local_value += extra_local_value_usd
        else:
            extra_local_value_usd = 0.0
    elif phase == "Phase B":
        local_value = (_layer(None, "labour") + _layer(None, "overhead")
                       + config.LOCAL_VALUE_ITEMS["phase_b_added_value"]
                       + extra_local_value_usd)
    else:  # Phase C
        local_value = (_layer(None, "labour") + _layer(None, "overhead")
                       + config.LOCAL_VALUE_ITEMS["phase_b_added_value"]
                       + config.LOCAL_VALUE_ITEMS["phase_c_added_value"]
                       + extra_local_value_usd)

    lva_pct = round(local_value / unit_basis, 4) if unit_basis else 0.0

    dz_t = config.TRADE["dz_threshold"]
    gafta_t = config.TRADE["gafta_threshold"]

    def status(pct, t):
        if pct >= t:
            return "Clears"
        if pct >= t - 0.05:
            return "At margin"
        return "Below"

    dz_status = status(lva_pct, dz_t)
    gafta_status = status(lva_pct, gafta_t)

    # --- Validate benefit claims: threshold AND evidence ---
    claim_allowed_by_phase = band["claim_allowed"]

    dz_claim_valid = False
    gafta_claim_valid = False

    if dz_benefit_on:
        if not claim_allowed_by_phase or lva_pct < dz_t:
            flags.append(
                f"BLOCKED: Development-Zone benefit switched on, but {phase} local "
                f"content ({lva_pct*100:.0f}%) is below the 30% threshold - invalid claim.")
        elif not customs_ruling_confirmed:
            flags.append(
                "WARNING: Development-Zone benefit claimed without a confirmed customs "
                "ruling - treat as provisional, not confirmed.")
            dz_claim_valid = False
        else:
            dz_claim_valid = True

    if gafta_benefit_on:
        if not claim_allowed_by_phase or lva_pct < gafta_t:
            flags.append(
                f"BLOCKED: GAFTA benefit switched on, but {phase} local content "
                f"({lva_pct*100:.0f}%) is below the 40% rule-of-origin threshold - invalid claim.")
        elif not customs_ruling_confirmed:
            flags.append(
                "WARNING: GAFTA benefit claimed without a written customs ruling on the "
                "rule-of-origin method - cannot be treated as confirmed.")
            gafta_claim_valid = False
        else:
            gafta_claim_valid = True

    if phase == "Phase A" and (dz_benefit_on or gafta_benefit_on):
        flags.append(
            "Phase A is assembly only - the report is explicit that Phase A should "
            "not overclaim GAFTA / Dev-Zone benefit.")

    return LocalContentResult(
        phase=phase,
        local_value_added_usd=round(local_value, 2),
        unit_basis=round(unit_basis, 2),
        lva_pct=lva_pct,
        dz_threshold=dz_t,
        gafta_threshold=gafta_t,
        dz_status=dz_status,
        gafta_status=gafta_status,
        claim_allowed_by_phase=claim_allowed_by_phase,
        dz_claim_valid=dz_claim_valid,
        gafta_claim_valid=gafta_claim_valid,
        driver=band["driver"],
        note=band["note"],
        flags=flags,
    )


def local_content_bridge() -> list[dict]:
    """Phase A -> B -> C local-content bridge for the chart (Table 3.8 estimates)."""
    out = []
    for phase in ("Phase A", "Phase B", "Phase C"):
        b = config.LOCAL_CONTENT_BANDS[phase]
        out.append({
            "phase": phase,
            "low": b["low"], "high": b["high"], "typical": b["typical"],
            "driver": b["driver"],
            "vs_dz": "Clears" if b["typical"] >= config.TRADE["dz_threshold"] else "Below",
            "vs_gafta": ("Clears" if b["typical"] >= config.TRADE["gafta_threshold"]
                         else ("At margin" if b["high"] >= config.TRADE["gafta_threshold"] else "Below")),
        })
    return out


if __name__ == "__main__":
    for ph in ("Phase A", "Phase B", "Phase C"):
        r = compute_local_content(phase=ph, gafta_benefit_on=True, customs_ruling_confirmed=False)
        print(f"{ph}: LVA={r.lva_pct*100:.1f}%  DZ={r.dz_status}  GAFTA={r.gafta_status}  "
              f"gafta_valid={r.gafta_claim_valid}")
        for f in r.flags:
            print(f"    - {f}")
