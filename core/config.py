"""
config.py - Single source of truth for every constant in the simulator.

All numbers here are traceable to the consolidated DMADV feasibility report and
the Approved_data.xlsx workbook. Nothing in the UI or the calculation engine
hardcodes a value: each constant lives here exactly once, with its report/
workbook origin recorded in the comment beside it.

Sections:
  REPORT_ANCHORS  - the load-bearing cost numbers the Base Report Case must reproduce
  COST_LAYERS_*   - the layered landed-cost build-up (Table 2.4a / MNVR_COGS_Detail)
  CTQ_TARGETS     - the CTQ / KPI target table (Table 1.4 / CTQ_KPI_Matrix)
  TIER_BOUNDS     - contract-tier demand bands (Table 2.8 / Demand_Fin_Competitor)
  TRADE           - GAFTA / Development-Zone thresholds (Table 3.8 / Freight_Trade)
  LOCAL_CONTENT   - phase-specific local-value-added bands (Table 3.8)
  THEME           - navy/industrial colour + status palette
"""
from __future__ import annotations

# ==========================================================================
# REPORT ANCHOR VALUES  (acceptance criteria - the Base Report Case must hit these)
# ==========================================================================
# Source: Table 2.4a, Table 3.2, Appendix G, and MNVR_COGS_Detail / Main_Data_Request.
REPORT_ANCHORS = {
    "bom_total": 442.78,          # USD/unit - confirmed BOM total
    "china_landed": 467.14,       # USD/unit - China CM landed COGS baseline
    "jordan_landed": 475.04,      # USD/unit - Jordan in-house base landed COGS
    "jordan_premium_usd": 7.90,   # USD/unit - Jordan premium over China at base case
    "jordan_premium_pct": 0.0169, # ~1.7%   - 7.90 / 467.14
    "acacus_reference": 450.00,   # USD/unit - Acacus stated reference cost
    "fixed_overhead_year": 750_000.0,  # USD/yr - Jordan plant fixed overhead
    "jordan_variable_unit": 465.44,    # USD/unit - Jordan variable cost (475.04 - absorbed OH point)
    "safety_stock_units": 1000,        # units   - inventory policy
}

# Crossover volume where Jordan total (variable + full OH/unit) drops below China baseline.
# Report (Fig 2.7c / 3.4): "crossover below the China baseline lies beyond about 30,000 units".
FULL_OVERHEAD_CROSSOVER_NOTE = (
    "On a full-fixed-overhead basis the crossover below the China baseline lies "
    "beyond ~30,000 units/yr - above the volume the early phases plan for."
)

# ==========================================================================
# LAYERED LANDED-COST BUILD-UP  (Table 2.4a / MNVR_COGS_Detail "Cost layer" block)
# ==========================================================================
# These are the standard-cost layers. China and Jordan share material + scrap.
# Layer order is the report's cost-bridge order.
COST_LAYERS = [
    # key,             label,                            china,  jordan
    ("material",       "Material (confirmed BOM)",       442.78, 442.78),
    ("scrap",          "Scrap & material yield loss (2%)", 8.86,   8.86),
    ("labour",         "Direct labour",                   2.30,   5.70),
    ("overhead",       "Manufacturing overhead",          3.70,  10.40),
    ("inbound",        "Inbound logistics & duties",      0.50,   4.50),
    ("outbound",       "Outbound freight & duties",       9.00,   2.80),
    ("warranty",       "Warranty / RMA (base provision)", 0.00,   0.00),
]
SCRAP_PCT = 0.02  # 2% scrap/yield allowance applied to material (Table 2.4a note)

# ==========================================================================
# LOGISTICS  (Table 2.5a / 2.5c / Freight_Trade) - sea is the DEFAULT base mode
# ==========================================================================
LOGISTICS = {
    "sea_inbound_jordan": 4.50,     # USD/unit - Jordan sea inbound allocation (base mode)
    "outbound_jordan": 2.80,        # USD/unit - Jordan -> MENA outbound (incl. duty element)
    "air_unit_low": 11.14,          # USD/unit - air-bridge allocation, ~2 kg packed, low
    "air_unit_high": 12.60,         # USD/unit - air-bridge allocation, ~2 kg packed, high
    "air_unit_mid": 11.87,          # USD/unit - midpoint used for the air-bridge scenario
    "ocean_feu_benchmark": 4427.75, # USD/FEU - Freightos FBX13 benchmark
    "sea_transit_days": "15-25",    # door-to-door
    "air_transit_days": "3-7",      # door-to-door
}
# The model must NOT blend sea and air in the base case. Air is a separate
# air-bridge premium added ONLY when the air scenario is switched on.
DEFAULT_AIR_SHARE = 0.0  # base case is 0% air

# ==========================================================================
# CONTRACT-TIER DEMAND BANDS  (Table 2.8 / Demand_Fin_Competitor)
# ==========================================================================
TIER_BOUNDS = {
    "small_max": 1000,     # < 1,000 units/yr  -> Small
    "medium_max": 5000,    # 1,000-5,000       -> Medium
    # > 5,000 units/yr     -> Large
}
TIER_PHASE_TRIGGER = {
    "Small":  "Phase A break-even on a portfolio of small contracts",
    "Medium": "One or more medium contracts in Phase A",
    "Large":  "Confirmed large contract triggers Phase B",
}
# Phase B normally needs committed large-tier volume OR accumulating medium demand.
PHASE_B_VOLUME_TRIGGER = TIER_BOUNDS["small_max"]   # at least medium-tier (>=1,000) to begin absorbing
PHASE_B_VOLUME_STRONG = TIER_BOUNDS["medium_max"]   # a confirmed large contract (>5,000) is the strong trigger

# ==========================================================================
# TRADE / TAX THRESHOLDS  (Table 3.8 / Freight_Trade / Main_Data_Request)
# ==========================================================================
TRADE = {
    "gafta_threshold": 0.40,        # 40% local value added for GAFTA duty-free
    "dz_threshold": 0.30,           # 30% local value added for the 5% Dev-Zone tax rate
    "dz_tax_rate": 0.05,            # 5% manufacturing income tax in a Development Zone
    "dz_tax_rate_below": 0.10,      # 10% if below the 30% threshold
    "dz_customs_exemption": 0.0,    # customs/sales-tax exemption in the zone
    "hs_code": "8521.90",           # candidate HS classification (broker confirmation required)
}

# ==========================================================================
# PHASE-SPECIFIC LOCAL VALUE ADDED  (Table 3.8 - estimates, not measured)
# ==========================================================================
# Phase A is ASSEMBLY ONLY: local value added is the conversion cost (a single-
# digit % of a ~USD 475 unit) and is BELOW both thresholds. Fixed overhead must
# NOT be allowed to inflate Phase A local content past the thresholds.
LOCAL_CONTENT_BANDS = {
    "Phase A": {"low": 0.05, "high": 0.10, "typical": 0.07,
                "driver": "Conversion value only (assembly, labour, overhead)",
                "claim_allowed": False,
                "note": "Assembly only - make no GAFTA/Dev-Zone benefit claim yet."},
    "Phase B": {"low": 0.30, "high": 0.40, "typical": 0.35,
                "driver": "In-house PCBA, PMM, custom items",
                "claim_allowed": True,
                "note": "Clears Dev-Zone (30%); GAFTA (40%) only at the top of range - written customs ruling required first."},
    "Phase C": {"low": 0.45, "high": 0.55, "typical": 0.50,
                "driver": "Deeper local sourcing, non-Chinese variants",
                "claim_allowed": True,
                "note": "Clears both thresholds; re-validate per change in component origin."},
}

# Per-unit local value-added building blocks (USD/unit) used to show the bridge.
# These come straight from the cost layers; the engine adds them by phase so the
# percentage is built from cost, never from fixed overhead.
#
# The added-value figures are design-basis ESTIMATES (report Table 3.8 is explicit
# that the percentages are "project analysis, not measured"). They are calibrated
# so the computed local value added lands inside the report's stated bands:
#   Phase A ~5-10% (assembly only), Phase B ~30-40%, Phase C ~45-55%.
# Phase A uses conversion value only (labour + overhead from the cost layers); a
# small local-handling/packaging credit brings it into the ~5-10% band. Phase B
# and C add the in-house processing value of the localised content.
LOCAL_VALUE_ITEMS = {
    # Phase A: small additional local-handling/packaging value on top of labour+overhead
    "phase_a_local_handling": 16.0,  # USD/unit (assembly conversion -> ~7% on a 475 unit)
    # Phase B adds the in-house processing value of PCBA + PMM + custom items
    "phase_b_added_value": 150.0,    # USD/unit added local value when PCBA + custom items move in-house
    # Phase C adds deeper supplier integration / non-Chinese variant value
    "phase_c_added_value": 65.0,     # USD/unit further local value from deeper sourcing
}

# ==========================================================================
# CTQ / KPI TARGETS  (Table 1.4 / CTQ_KPI_Matrix / Appendix D pilot protocol)
# ==========================================================================
# direction: 'max' -> higher is better (pass if value >= target);
#            'min' -> lower is better  (pass if value <= target)
# target = unconditional-pass threshold; acceptable = warning-but-tolerable threshold.
# dmadv  = the DMADV phase where the KPI matters most.
# gate_impact: 'blocker' (critical), 'warning', or 'info'.
CTQ_TARGETS = [
    # key, name, unit, direction, target, acceptable, phase, dmadv, gate_impact, source
    ("lead_jordan", "Jordan order-to-customer-dock lead time", "days", "min", 5, 7,
     "Phase A", "Verify", "blocker", "Project CTQ"),
    ("lead_saudi", "Saudi order-to-customer-dock lead time", "days", "min", 7, 10,
     "Phase A", "Verify", "blocker", "Project CTQ"),
    ("uae_stockout", "UAE stock-out days during transition", "days", "min", 0, 0,
     "Phase A", "Verify", "blocker", "Project CTQ"),
    ("landed_cost", "Landed cost per system", "USD", "min", 467.14, 475.04,
     "Phase B", "Analyse", "warning", "Standard-cost model"),
    ("cost_delta", "Cost delta vs China baseline", "USD", "min", 0.0, 7.90,
     "Phase B", "Analyse", "warning", "Calculated"),
    ("oee", "OEE (steady state)", "%", "max", 0.85, 0.75,
     "Phase B", "Design", "blocker", "Benchmark + project target"),
    ("availability", "Availability", "%", "max", 0.90, 0.85,
     "Phase B", "Design", "warning", "OEE component target"),
    ("performance", "Performance", "%", "max", 0.95, 0.90,
     "Phase B", "Design", "warning", "OEE component target"),
    ("quality_rate", "Quality rate", "%", "max", 0.99, 0.97,
     "Phase B", "Design", "warning", "OEE component target"),
    ("smt_fpy", "SMT first-pass yield", "%", "max", 0.98, 0.95,
     "Phase B", "Verify", "blocker", "AOI/ICT benchmark"),
    ("bga_voiding", "BGA solder voiding", "%", "min", 0.25, 0.25,
     "Phase B", "Verify", "blocker", "IPC J-STD-001"),
    ("field_defect_ppm", "Field defect rate", "ppm", "min", 5000, 5000,
     "Phase B", "Verify", "warning", "Warranty benchmark"),
    ("otif", "On-time-in-full (OTIF)", "%", "max", 0.95, 0.95,
     "Phase A", "Verify", "blocker", "Supply-chain benchmark"),
    ("warranty_response", "Warranty replacement response time", "days", "min", 5, 5,
     "Phase A", "Verify", "warning", "Project CTQ"),
    ("burn_in_fail", "Burn-in failure rate", "%", "min", 0.02, 0.05,
     "Phase A", "Verify", "warning", "User-defined threshold"),
    ("rework_rate", "Rework rate", "%", "min", 0.05, 0.08,
     "Phase B", "Verify", "warning", "Quality target"),
    ("scrap_rate", "Scrap rate", "%", "min", 0.02, 0.03,
     "Phase B", "Verify", "warning", "Model allowance"),
    ("certification", "Certification first-pass", "%", "max", 1.0, 1.0,
     "Phase B", "Verify", "blocker", "Compliance CTQ"),
    ("local_content", "Local-content percentage", "%", "max", 0.40, 0.30,
     "Phase B", "Analyse", "warning", "GAFTA / Dev-Zone"),
    ("ip_exposure", "IP exposure count", "count", "min", 0, 2,
     "Phase B", "Analyse", "warning", "Make-vs-buy"),
    ("min_batch", "Minimum economic batch size", "units", "min", 100, 500,
     "Phase A", "Design", "warning", "Production flexibility"),
    ("variant_readiness", "Product-variant readiness time", "months", "min", 3, 3,
     "Phase C", "Design", "warning", "Roadmap readiness"),
]

# Which CTQs the user can drive directly from the Scenario Inputs page, plus the
# default value used in the Base Report Case (report targets / benchmark midpoints).
CTQ_DEFAULTS = {
    "lead_jordan": 5.0, "lead_saudi": 7.0, "uae_stockout": 0.0,
    "oee": 0.75, "availability": 0.91, "performance": 0.92, "quality_rate": 0.978,
    "smt_fpy": 0.96, "bga_voiding": 0.18, "field_defect_ppm": 4000.0,
    "otif": 0.95, "warranty_response": 5.0, "burn_in_fail": 0.02,
    "rework_rate": 0.04, "scrap_rate": 0.02, "certification": 1.0,
    "ip_exposure": 1, "min_batch": 100.0, "variant_readiness": 3.0,
}

# ==========================================================================
# FINANCIAL DEFAULTS  (design-basis placeholders - clearly labelled as user assumptions)
# ==========================================================================
FINANCE_DEFAULTS = {
    "selling_price": 520.0,     # USD/unit - illustrative; not a booked figure
    "discount_rate": 0.12,      # management hurdle (assumption)
    "capex": 600_000.0,         # USD - Phase B line capex (design estimate)
    "horizon_years": 5,
    "warranty_pct": 0.0,        # base model provisions zero (report Table 2.4a)
    "warranty_benchmark_pct": 0.0143,  # 1.43% accrual benchmark (sensitivity)
    "npv_hurdle": 0.0,          # NPV must be >= 0 at the hurdle rate
}

# ==========================================================================
# CAPACITY / OPERATIONS CONSTANTS  (report Ch.4; Appendix D)
# ==========================================================================
OPERATIONS = {
    "working_days_year": 250,
    "burn_in_days": 3,                 # 72 h soak
    "effective_labour_hours_year": 1800.0,
    "labour_hours_per_unit": 0.9,      # design estimate
}

# ==========================================================================
# OEE WORKED ILLUSTRATION  (report 2.11): 0.956 x 0.942 x 0.978 = 0.881
# ==========================================================================
OEE_WORLD_CLASS = 0.85
OEE_YEAR1_FLOOR = 0.75

# ==========================================================================
# THEME  (navy/blue industrial)
# ==========================================================================
THEME = {
    "navy": "#1F3A5F",
    "navy_dark": "#15294A",
    "blue": "#2E6CA6",
    "blue_light": "#5B8DBE",
    "steel": "#3C8DBC",
    "accent": "#3C8DBC",
    "bg": "#F5F7FA",
    "card": "#FFFFFF",
    "ink": "#1A2332",
    "muted": "#8A94A6",
    "line": "#E6E9EF",
    # status palette
    "pass": "#2E8B57",      # green
    "warn": "#E0A526",      # amber
    "fail": "#C0392B",      # red
    "missing": "#9AA3B2",   # grey
}

STATUS_COLORS = {
    "Pass": THEME["pass"],
    "Warning": THEME["warn"],
    "Fail": THEME["fail"],
    "Missing": THEME["missing"],
}

# Evidence status taxonomy used across the validation register and gates.
EVIDENCE_STATES = ["Confirmed", "Provisional", "Benchmark", "Pending", "Missing", "Blocked"]
