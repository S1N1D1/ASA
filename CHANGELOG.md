# Change Log

Summary of what was rebuilt and fixed relative to the previous simulator package.

## Cost model
- **Fixed the base case.** The previous app blended sea and air freight by default
  (`sea_share = 0.85` plus an air premium), so the base Jordan landed cost did not
  equal the report's USD 475.04. Sea is now the default base mode (0% air); the Base
  Report Case reproduces **USD 475.04** and the **+USD 7.90 (1.7%)** premium exactly.
- Air freight is now a **separate air-bridge premium**, added only when the
  air-bridge scenario is switched on, and shown as its own bridge step - never
  blended into the base case.
- The two cost views are now explicit and both validated against the report:
  the **absorbed standard cost** (USD 475.04 base) and the **full-overhead-at-volume**
  view that reproduces Table 2.4b / 3.4 (1,000 -> 1,215.44; 10,000 -> 540.44;
  30,000 -> 490.44).
- Added the **China-to-Jordan cost bridge** (waterfall) and the **warranty-provision
  sensitivity** (Table 3.3).

## Local content & rule of origin
- **Removed the fixed-overhead inflation bug.** The previous logic divided local
  value (including fixed overhead per unit) by total cost, which could make Phase A
  appear to pass GAFTA at low volume. Local content is now **phase-specific** and
  built from cost layers only: Phase A ~7% (assembly only, below both thresholds),
  Phase B ~35% (clears 30% Dev-Zone, below 40% GAFTA), Phase C ~49% (clears both) -
  matching report Table 3.8 bands.
- Trade-benefit claims are now **evidence-controlled**: switching on GAFTA or
  Development-Zone benefits without clearing the threshold is flagged **Blocked
  (invalid)**; clearing the threshold without a confirmed customs ruling is flagged
  **Evidence required (provisional)**.

## KPIs / CTQs
- KPI dashboard values are now **fully live** - every status is computed from the
  current scenario against the report's pass/acceptable thresholds. OEE is derived
  from availability x performance x quality; landed cost and cost delta come straight
  from the cost engine. No hardcoded or fixed KPI values remain.
- Expanded coverage to the full CTQ set (lead times, UAE stock-out, landed cost,
  cost delta, OEE and its components, SMT FPY, BGA voiding, field defect ppm, OTIF,
  warranty response, burn-in, rework, scrap, certification, local content, IP
  exposure, minimum batch, variant readiness) with DMADV phase, source and gate
  impact per KPI.

## Phase-gate engine
- Gates are now **evidence-based conditions** evaluated **live** from the cost model,
  KPI statuses, local-content result, evidence register, FMEA register and contract
  tier - not hardcoded toggles. Conjunctive logic: one failed critical condition
  forces HOLD.
- Phase B is gated on the **contract-tier volume trigger** (medium accumulating /
  large confirmed), overhead absorption, SMT/PCBA readiness and quality, customs
  ruling, supplier qualification, the financial hurdle, and open red-band FMEA risks.
- The **recommendation engine** computes the phase (A/B/C) and lists blockers,
  failing critical KPIs, evidence gaps and corrective actions. The user no longer
  picks the outcome.

## Architecture
- Introduced a **single calculation engine** under `core/` (config, data_loader,
  costing, local_content, kpis, financials, fmea, evidence, gates, model) with one
  `evaluate()` entry point. Every page calls it; no duplicated formulas, no
  page-level recomputation.
- **All constants live once** in `core/config.py`, traceable to the report/workbook.
- Added a shared `ui/state.py` so the whole app reads one scenario and one result.

## New pages and features
- Added **Phase-Gate Engine**, **Local Content & Trade**, **Risk & FMEA**,
  **Validation Register** and **Export Summary** pages; rebuilt the **Executive
  Decision**, **Scenario Inputs**, **Cost & Volume**, **KPI Dashboard**, **Financial
  Model** and **Site Decision / TOPSIS** pages.
- Added **scenario presets** (Base Report Case, Conservative, Optimistic, Air-Bridge
  Emergency, Phase B Growth, Phase C Expansion, No GAFTA Benefit, High Warranty Risk);
  the Base Report Case reproduces the report exactly, and the growth/expansion presets
  also advance evidence so the recommendation visibly changes.
- Added **input validation** (negative volume, air share > 100%, OEE/FPY > 100%,
  negative scrap/rework, GAFTA enabled below 40%, Phase B without SMT readiness,
  Phase C without Phase B stability).
- Added **export** to CSV and Excel (PDF when `reportlab` is present).

## Quality, theming, security
- Navy/industrial theme via `assets/style.css` and `.streamlit/config.toml`; metric
  cards, status pills, decision banners; British spelling ("Analyse").
- Optional password protection controlled **only** by Streamlit secrets; the app
  remains usable with no secret set.
- Cleaned `requirements.txt` (streamlit, plotly, pandas, openpyxl). Modular code,
  no dead pages or duplicated functions.
- Added `tests/test_acceptance.py`; all 27 acceptance checks pass, all 11 pages
  render without exceptions, and the app boots cleanly under `streamlit run app.py`.
