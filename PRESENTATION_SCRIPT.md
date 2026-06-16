# Presentation & Demo Script — Acacus MNVR Relocation Simulator

A 12–15 minute live walkthrough for the feasibility-study review. The goal is to
show that this is a **decision-support simulator** — inputs change, the engine
recomputes, and the relocation phase recommendation moves on its own — not a
static dashboard.

Run the app first:

```bash
streamlit run app.py
```

Keep the sidebar visible throughout. Every claim below is recomputed live; nothing
is hard-coded into the slides.

---

## 0. Before you start (30 sec)

- Have the app open on the **Executive Summary** page.
- Sidebar preset selector set to **Base Report Case**.
- One sentence of framing: *"This tool reproduces the DMADV report exactly as a
  baseline, then lets us stress every assumption behind the relocation decision."*

---

## 1. Anchor on the report — prove the baseline (2 min)

**Page: Executive Summary**

Talking points:

- China landed cost: **467.14 / unit**. Jordan landed cost: **475.04 / unit**.
- Relocation premium at base volume: **+7.90 / unit (≈1.7%)**.
- Recommendation banner reads **Phase A — proceed; Phase B — hold; Phase C — not
  yet justified.**

Say: *"These are the report's own numbers. The simulator isn't approximating them —
it's deriving them from the same cost layers, so anything we change from here is
measured against a faithful baseline."*

→ Switch to **Cost & Volume** and point at the cost-bridge waterfall: material,
scrap, labour, overhead, inbound, outbound. Note that Jordan trades **higher
inbound freight for lower outbound** and that the gap is overhead + inbound, not
material.

---

## 2. The cost story is about volume, not unit price (2 min)

**Page: Cost & Volume**

- Walk the **volume curve**: 1,000 units → ~1,215 / unit; 10,000 → ~540; 30,000 →
  ~490. Fixed overhead (750,000/yr) is the lever.
- Say: *"At launch volumes Jordan looks expensive. That's fixed-cost absorption, not
  inefficiency. The report's crossover sits beyond ~30,000 units, and the curve
  shows exactly why."*

**Live demo — move a slider:**

- In the sidebar, raise **annual volume** from the base figure to ~30,000.
- Watch the per-unit cost collapse toward the China line and the bridge re-scale.

This is the first "it recomputes" moment — call it out explicitly.

---

## 3. KPIs are live, not decorative (2 min)

**Page: KPI Dashboard**

- 22 CTQs evaluated against the report's targets, each showing
  **Pass / Warning / Fail / Missing**.
- Point at SMT first-pass yield, OEE (Y1 ≥75%, Y3 ≥85%), OTIF, lead times.

**Live demo:**

- In the sidebar, drop **SMT FPY** below 98% (or OEE below 75%).
- The KPI flips to Fail and a corrective action appears.
- Say: *"This is the evidence layer. The gate engine reads these statuses — a failing
  critical KPI is what holds Phase B back, automatically."*

---

## 4. The phase gate — the heart of the tool (3 min)

**Page: Phase Gate**

- Explain the logic in one line: *"Conjunctive gating. Evidence + KPIs + volume +
  open FMEA risks. One unmet critical condition holds the phase — no overrides."*
- On the Base Case: Phase A clears; Phase B is held on volume evidence, SMT proof,
  and the customs ruling; Phase C is not justified.

**Live demo — the headline moment:**

1. Sidebar preset → **Growth scenario** (or manually: raise volume into the large-
   contract tier, mark the SMT yield and demand evidence as confirmed).
2. The recommendation banner moves to **Phase B — proceed**.
3. Switch preset → **Expansion scenario** → recommendation advances to **Phase C**.

Say: *"Nothing here is scripted. Each preset advances the underlying evidence and
retires the blocking risks, and the recommendation follows the inputs. That's the
difference between a simulator and a slide."*

→ Return to **Base Report Case** so the room sees it snap back to Phase A.

---

## 5. Local content & the GAFTA guardrail (2 min)

**Page: Local Content**

- Phase A ~7% (assembly only) — below both thresholds.
- Phase B ~35% — clears the Development-Zone 30% line, sits at the GAFTA margin.
- Phase C ~49% — clears both.
- Point at the local-content bridge.

**Critical point — show the guardrail:**

- Try to assert a GAFTA-qualifying claim at Phase A. The tool **blocks it** and, even
  where a threshold is numerically cleared, **warns that the HS-code 8521.90 customs
  ruling is still required** before the tariff benefit can be claimed.
- Say: *"The simulator won't let us bank a duty saving we haven't earned. The customs
  ruling is a hard gate, not a footnote."*

---

## 6. Financials & risk — close the loop (1.5 min)

**Page: Financial Model**

- NPV / IRR / payback / break-even update with the scenario. Note that the
  Development-Zone tax benefit is only applied **if** the local-content claim is
  valid — consistent with the gate.
- One sensitivity sweep (volume or freight) to show the tornado.

**Page: Risk / FMEA**

- 17 risks, RPN bands (red ≥125). Four red-band risks block Phase B — top is
  plant-sizing (RPN 180).
- Say: *"These red risks are wired into the gate. Retiring them is part of what moves
  Phase B from hold to go."*

---

## 7. Provenance — why the room should trust it (1 min)

**Page: Validation Register** (and mention **Site Decision**)

- The simulator loads the controlled workbook and validates its own constants
  against the report anchors on startup.
- Site Decision shows the TOPSIS short-list (Al-Muwaqqar, KA II–Sahab, KHBTDA–
  Mafraq) under entropy / CTQ / equal weightings.
- Say: *"Every number traces to the report or the approved data. The validation note
  in the package documents the checks."*

---

## 8. Land the conclusion (30 sec)

Return to **Executive Summary**.

Closing line: *"The report's conclusion was conditionally positive, and the
simulator makes those conditions executable. Phase A is a practical entry on lead
time and continuity — not cost. Phase B is reachable once volume, SMT evidence, and
the customs ruling are in hand. Phase C is a future option after the operation
matures. You can now test any of those conditions yourself, live."*

---

## Q&A — quick-reference levers

| If asked… | Do this |
|---|---|
| "What if volume doubles?" | Volume slider up — watch unit cost fall toward China line |
| "What breaks the cost case?" | Drop volume / raise freight on Cost & Volume |
| "Why is Phase B held?" | Phase Gate — point at unmet evidence + red FMEA risks |
| "Can we claim GAFTA now?" | Local Content — show the block + customs-ruling warning |
| "What if SMT yield underperforms?" | KPI Dashboard — drop FPY, show Fail + corrective action |
| "How sensitive is NPV?" | Financial Model — run the sensitivity sweep |
| "Which site?" | Site Decision — TOPSIS short-list across all three weightings |

## Reset between runs

Sidebar preset → **Base Report Case**. This restores every input to the report
baseline (467.14 / 475.04 / +7.90, Phase A) so the next walkthrough starts clean.
