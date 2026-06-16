# Acacus MNVR Manufacturing Relocation Simulator

A decision-support simulator for the Acacus Technologies MNVR manufacturing
relocation feasibility study. It is **not** a static dashboard: the user changes
assumptions and evidence, the engine recalculates the financial, operational,
logistics, local-content and KPI results, and **automatically recommends the
relocation phase (A / B / C)** under the report's DMADV phase-gate logic.

The simulator reproduces the consolidated report's numbers, CTQ targets, phase
conditions and workbook data, and follows the same conclusion: the Jordan
relocation is **conditionally positive**. Phase A is the practical entry point;
Phase B requires committed volume, SMT/PCBA evidence and a written customs
ruling; Phase C is justified only after broader integration and demand maturity.

---

## 1. Run locally

Requires Python 3.9+.

```bash
cd acacus_mnvr_simulator
python -m venv .venv && source .venv/bin/activate    # optional but recommended
pip install -r requirements.txt
streamlit run app.py
```

The app opens at `http://localhost:8501`. The controlled data file
`data/Approved_data.xlsx` is read on startup; all cost, KPI and trade numbers
flow from it (with the report constants in `core/config.py` as the documented
fallback).

Run the acceptance tests at any time:

```bash
python -m tests.test_acceptance
```

## 2. Deploy to Streamlit Community Cloud

1. Push this folder to a GitHub repository (keep `data/Approved_data.xlsx` in the
   repo so the deployed app can read it).
2. On https://share.streamlit.io, create a new app pointing at `app.py` on your
   branch.
3. Streamlit Cloud installs `requirements.txt` automatically. No extra build
   steps are needed.

## 3. Optional password protection

The app is fully usable **without** a password. Protection turns on **only** if
you set a secret - nothing is hardcoded.

Locally, create `.streamlit/secrets.toml`:

```toml
app_password = "your-password-here"
```

On Streamlit Cloud, add the same key under **App settings -> Secrets**. When the
secret is present the app shows a password prompt; when it is absent the app
loads straight to the Executive Decision page.

## 4. Pages

| Page | What it does |
|------|--------------|
| **Executive Decision** | One-screen management readout: recommended phase, Phase B/C status, cost vs China, OEE, local content, NPV, KPI counts, evidence confidence, blockers and next actions. Built for a CEO or examiner. |
| **Scenario Inputs** | Every editable assumption (cost build-up, logistics & trade, KPIs/CTQs, financials, evidence flags). Changing anything recalculates the whole model; a live mini-readout shows the effect. |
| **Cost & Volume Model** | Layered landed-cost build-up, the China-to-Jordan cost bridge, the volume-sensitivity curve and table (the report's central cost finding), and the warranty-provision sensitivity. |
| **KPI / CTQ Dashboard** | Every CTQ with current value, target, Pass/Warning/Fail/Missing status, DMADV phase, source and gate impact - all computed live from inputs, with corrective actions. |
| **Phase-Gate Engine** | The evidence-based Phase A/B/C conditions, each computed live, with the conjunctive GO/CONDITIONAL/HOLD decision and the full decision output (blockers, warnings, corrective actions). |
| **Local Content & Trade** | Phase-specific local value added against the 30% Development-Zone and 40% GAFTA thresholds, the phase bridge, and evidence-controlled benefit claims. |
| **Financial Model** | Revenue, gross margin, EBITDA, NPV, IRR, simple payback, break-even volume, cash-flow profile, and one-variable sensitivity. |
| **Site Decision / TOPSIS** | Closeness coefficients under entropy, CTQ-priority and equal weights; the robust short-list; framed as an input to Design/Verify. |
| **Risk & FMEA** | Process FMEA (S x O x D = RPN) with bands; high-RPN open risks feed the phase recommendation. |
| **Validation Register** | Mark each evidence item (Confirmed / Provisional / Benchmark / Pending / Missing / Blocked). Status feeds the gates directly. |
| **Export Summary** | Download the current scenario as CSV / Excel (PDF if `reportlab` is installed): inputs, KPI table, phase-gate result, financial summary, blockers and corrective actions. |

## 5. Phase-gate logic

Gates are **evidence-based conditions, not calendar phases**, evaluated with
**conjunctive** logic: a single failed *critical* condition forces **HOLD**,
regardless of how many other conditions pass.

- **Phase A (Jordan assembly)** - justified on lead time and continuity, not unit
  cost. Conditions: Jordan/Saudi lead-time CTQs, UAE transition stock-out = 0, OEE
  planning target >= 75% (or corrective action), OTIF, assembly/test/burn-in/QA
  resources, UAE continuity plan, and no open critical risk. If local content is
  below the GAFTA threshold the app states clearly that Phase A must not overclaim
  the GAFTA benefit.
- **Phase B (in-house PCBA + custom items)** - triggered by a confirmed large
  contract or accumulating medium-contract volume. Conditions: volume supports
  overhead absorption, SMT/PCBA equipment readiness, SMT FPY (>=98% target / >=95%
  acceptable), BGA voiding <=25%, OEE >=75%, OTIF >=95%, burn-in/rework/scrap within
  thresholds, a customs/rule-of-origin ruling, a credible local-content pathway,
  supplier qualification and validated costs, the financial hurdle, and no open
  critical FMEA risk.
- **Phase C (deeper local integration)** - only after stable Phase B performance,
  broader-MENA demand, an active product-variant roadmap, local content clearing
  the 40% GAFTA threshold, confirmed local-supplier integration, complete
  certification, and all red-band FMEA actions closed.

The **recommendation engine** walks A -> B -> C and recommends the highest phase
whose gate is GO or CONDITIONAL, stopping at the first HOLD. It names the next
phase's blockers, failing critical KPIs, evidence gaps and corrective actions. The
user never picks the outcome - they set assumptions and evidence; the engine
computes the phase.

## 6. Project structure

```
acacus_mnvr_simulator/
  app.py                  # entry point, navigation, routing
  requirements.txt
  README.md
  CHANGELOG.md
  VALIDATION_NOTE.md
  PRESENTATION_SCRIPT.md
  .streamlit/config.toml  # navy theme
  assets/style.css        # navy / industrial theme
  data/Approved_data.xlsx # controlled data source
  core/                   # UI-agnostic calculation engine
    config.py             # single source of truth for all constants
    data_loader.py        # reads the workbook, validates against report anchors
    costing.py            # landed cost, cost bridge, volume & warranty sensitivity
    local_content.py      # phase-specific rule-of-origin, evidence-controlled claims
    kpis.py               # live CTQ evaluation (Pass/Warning/Fail/Missing)
    financials.py         # NPV / IRR / payback / break-even / sensitivity
    fmea.py               # process FMEA / risk register
    evidence.py           # evidence & validation register
    gates.py              # phase-gate engine + recommendation engine
    model.py              # ScenarioInputs, presets, validation, evaluate()
    export.py             # CSV / Excel / optional PDF
    auth.py               # optional secret-only password gate
  ui/
    state.py              # shared scenario state + sidebar controls
    components.py         # cards, pills, banners, headers
    charts.py             # Plotly charts
    pages.py              # all 11 pages
  tests/
    test_acceptance.py    # acceptance-criteria checks
```

All constants live once in `core/config.py`; pages never hardcode KPI values or
recompute cost layers. Every page calls `ui.state.evaluate()` for the single
shared result.
