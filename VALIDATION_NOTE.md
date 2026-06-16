# Validation Note - Base Scenario vs. Report

This note records that the **Base Report Case** reproduces the consolidated
feasibility report's load-bearing numbers, and that the simulator behaves as the
report's phase-gate logic requires. All figures below are produced live by the
calculation engine (`core/`) reading the controlled workbook
`data/Approved_data.xlsx`; reproduce them with `python -m tests.test_acceptance`.

## 1. Cost numbers (acceptance criterion)

| Quantity | Report / workbook | Simulator (Base Report Case) | Match |
|----------|-------------------|------------------------------|:-----:|
| China CM landed COGS | USD 467.14 | USD 467.14 | yes |
| Jordan in-house landed COGS | USD 475.04 | USD 475.04 | yes |
| Jordan premium vs China | USD 7.90 | USD 7.90 | yes |
| Premium percentage | ~1.7% | 1.69% | yes |
| BOM material total | USD 442.78 | USD 442.78 | yes |
| Annual fixed overhead | USD 750,000 | USD 750,000 | yes |

Sea replenishment is the default base mode; the default air share is 0%, so the
base case is **not** blended with air and lands at exactly USD 475.04.

## 2. Volume sensitivity (Table 2.4b / 3.4)

| Annual volume | Report Jordan total/unit | Simulator | Match |
|---------------|--------------------------|-----------|:-----:|
| 1,000 | USD 1,215.44 | USD 1,215.44 | yes |
| 10,000 | USD 540.44 | USD 540.44 | yes |
| 30,000 | USD 490.44 | USD 490.44 | yes |

Computed from the report's variable cost of USD 465.44 per unit plus the USD
750,000 fixed overhead spread across volume. At start-up volumes the fully loaded
Jordan cost is above the China baseline; the crossover lies well beyond the volume
the early phases plan for, consistent with the report.

## 3. Phase recommendation (Base Report Case)

- **Recommended phase:** Proceed with Phase A (conditional).
- **Phase B status:** Hold.
- **Phase C status:** Not justified.

This matches the report's conclusion in Chapter 6: Phase A is the practical entry
point; Phase B is deferred pending committed volume, SMT/PCBA evidence and a
written customs ruling; Phase C is a future option.

## 4. Recommendation responds to inputs (acceptance criterion)

Loading the **Phase B Growth Case** (large-tier volume, SMT equipment ready,
customs ruling confirmed, supplier qualification confirmed, red-band risks
mitigated) moves the recommendation to **Phase B**. Loading the **Phase C
Expansion Case** (stable Phase B, broader-MENA volume, local content >=40%,
certification complete) moves it to **Phase C**. The recommendation is computed by
the gate engine, not selected by the user.

## 5. Local content is phase-specific and evidence-controlled

- Phase A local value added is ~7% (assembly only) - below both the 30%
  Development-Zone and 40% GAFTA thresholds. Fixed overhead does **not** inflate it,
  even at very low volume.
- Phase B reaches ~35% (clears 30% Dev-Zone, below 40% GAFTA).
- Phase C reaches ~49% (clears both).
- Enabling a GAFTA / Development-Zone benefit without clearing the threshold is
  flagged as a **blocked / invalid** claim; clearing the threshold without a
  confirmed customs ruling is flagged **provisional**.

## 6. Test result

`python -m tests.test_acceptance` -> **27/27 checks passed.** All 11 pages render
without exceptions and the app boots cleanly with `streamlit run app.py`.
