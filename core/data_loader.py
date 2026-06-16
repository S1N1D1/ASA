"""
data_loader.py - Reads the controlled workbook (Approved_data.xlsx) and exposes
typed, validated data structures to the rest of the app.

The workbook is the source of truth for numbers. Where a value is not present in
the workbook, the loader falls back to core.config (which itself records the
report origin of every constant). Nothing downstream reads the workbook directly
or hardcodes a number - everything flows through here or through config.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import openpyxl

from core import config

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
WORKBOOK_PATH = DATA_DIR / "Approved_data.xlsx"


# --------------------------------------------------------------------------
# Typed structures
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class BOMLine:
    item: str
    make_buy: str
    qty: float
    unit_cost: float
    line_cost: float
    status: str
    comment: str = ""


@dataclass(frozen=True)
class CostLayer:
    layer: str
    component: str
    china: float
    jordan: float
    acacus: float
    status: str


@dataclass(frozen=True)
class WorkbookKPI:
    characteristic: str
    metric: str
    method: str
    target_text: str
    status: str
    source: str
    comment: str = ""


@dataclass
class ProjectData:
    bom_lines: list[BOMLine]
    cost_layers: list[CostLayer]
    workbook_kpis: list[WorkbookKPI]
    # headline financial values (validated against config anchors)
    bom_total: float
    china_landed: float
    jordan_landed: float
    acacus_reference: float
    fixed_overhead_year: float
    jordan_premium_usd: float
    jordan_premium_pct: float
    references: list[tuple]
    source_ok: bool          # True if workbook values matched the report anchors


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def _num(v) -> Optional[float]:
    """Best-effort numeric parse from a workbook cell."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(",", "").replace("$", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _rows(ws):
    return list(ws.iter_rows(values_only=True))


# --------------------------------------------------------------------------
# Sheet parsers
# --------------------------------------------------------------------------
def _parse_cogs(ws) -> tuple[list[BOMLine], list[CostLayer]]:
    bom: list[BOMLine] = []
    layers: list[CostLayer] = []
    mode = None  # 'bom' or 'layer'
    for row in _rows(ws):
        cells = [c for c in row]
        first = (str(cells[0]).strip() if cells and cells[0] is not None else "")
        if first == "Item":
            mode = "bom"
            continue
        if first == "Cost layer":
            mode = "layer"
            continue
        if not first or first.startswith("MNVR COGS Detail"):
            continue

        if mode == "bom":
            if first.upper().startswith("TOTAL"):
                mode = None
                continue
            uc = _num(cells[3]); lc = _num(cells[4])
            if uc is None and lc is None:
                continue
            bom.append(BOMLine(
                item=first,
                make_buy=str(cells[1]) if cells[1] else "",
                qty=_num(cells[2]) or 1.0,
                unit_cost=uc or 0.0,
                line_cost=lc or (uc or 0.0),
                status=str(cells[5]) if len(cells) > 5 and cells[5] else "",
                comment=str(cells[8]) if len(cells) > 8 and cells[8] else "",
            ))
        elif mode == "layer":
            china = _num(cells[2]); jordan = _num(cells[3]); acacus = _num(cells[4])
            if china is None and jordan is None:
                continue
            layers.append(CostLayer(
                layer=first,
                component=str(cells[1]) if cells[1] else "",
                china=china or 0.0,
                jordan=jordan if jordan is not None else 0.0,
                acacus=acacus if acacus is not None else 0.0,
                status=str(cells[5]) if len(cells) > 5 and cells[5] else "",
            ))
    return bom, layers


def _parse_kpis(ws) -> list[WorkbookKPI]:
    out: list[WorkbookKPI] = []
    started = False
    for row in _rows(ws):
        cells = [c for c in row]
        first = (str(cells[0]).strip() if cells and cells[0] is not None else "")
        if first == "CTQ characteristic":
            started = True
            continue
        if not started or not first:
            continue
        out.append(WorkbookKPI(
            characteristic=first,
            metric=str(cells[1]) if cells[1] else "",
            method=str(cells[2]) if cells[2] else "",
            target_text=str(cells[3]) if cells[3] else "",
            status=str(cells[4]) if len(cells) > 4 and cells[4] else "",
            source=str(cells[6]) if len(cells) > 6 and cells[6] else "",
            comment=str(cells[7]) if len(cells) > 7 and cells[7] else "",
        ))
    return out


def _parse_references(ws) -> list[tuple]:
    out = []
    for row in _rows(ws):
        cells = [str(c) if c is not None else "" for c in row]
        if any(cells) and not cells[0].startswith("References"):
            out.append(tuple(cells))
    return out


def _layer_val(layers: list[CostLayer], key_substr: str, attr: str) -> Optional[float]:
    for c in layers:
        if key_substr.lower() in c.layer.lower():
            return getattr(c, attr)
    return None


# --------------------------------------------------------------------------
# Public loader
# --------------------------------------------------------------------------
def load_project_data(path: Path = WORKBOOK_PATH) -> ProjectData:
    if not path.exists():
        raise FileNotFoundError(f"Controlled workbook not found at {path}")

    wb = openpyxl.load_workbook(path, data_only=True)

    bom, layers = ([], [])
    if "MNVR_COGS_Detail" in wb.sheetnames:
        bom, layers = _parse_cogs(wb["MNVR_COGS_Detail"])

    kpis = _parse_kpis(wb["CTQ_KPI_Matrix"]) if "CTQ_KPI_Matrix" in wb.sheetnames else []
    refs = _parse_references(wb["References"]) if "References" in wb.sheetnames else []

    # Headline values: prefer the LANDED COGS row of the layer block, else config.
    china = _layer_val(layers, "LANDED COGS", "china") or config.REPORT_ANCHORS["china_landed"]
    jordan = _layer_val(layers, "LANDED COGS", "jordan") or config.REPORT_ANCHORS["jordan_landed"]
    acacus = _layer_val(layers, "LANDED COGS", "acacus") or config.REPORT_ANCHORS["acacus_reference"]
    bom_total = (
        _layer_val(layers, "Material", "china")
        or config.REPORT_ANCHORS["bom_total"]
    )
    premium = round(jordan - china, 2)
    premium_pct = round(premium / china, 4) if china else 0.0

    # Validate against the report anchors (acceptance-criterion check).
    a = config.REPORT_ANCHORS
    source_ok = (
        abs(china - a["china_landed"]) < 0.01
        and abs(jordan - a["jordan_landed"]) < 0.01
        and abs(premium - a["jordan_premium_usd"]) < 0.01
    )

    return ProjectData(
        bom_lines=bom,
        cost_layers=layers,
        workbook_kpis=kpis,
        bom_total=round(bom_total, 2),
        china_landed=round(china, 2),
        jordan_landed=round(jordan, 2),
        acacus_reference=round(acacus, 2),
        fixed_overhead_year=a["fixed_overhead_year"],
        jordan_premium_usd=premium,
        jordan_premium_pct=premium_pct,
        references=refs,
        source_ok=source_ok,
    )


if __name__ == "__main__":
    d = load_project_data()
    print(f"BOM total      : {d.bom_total}")
    print(f"China landed   : {d.china_landed}")
    print(f"Jordan landed  : {d.jordan_landed}")
    print(f"Premium        : {d.jordan_premium_usd}  ({d.jordan_premium_pct*100:.2f}%)")
    print(f"Fixed overhead : {d.fixed_overhead_year}")
    print(f"Cost layers    : {len(d.cost_layers)} | BOM lines: {len(d.bom_lines)} | KPIs: {len(d.workbook_kpis)}")
    print(f"Source matches report anchors: {d.source_ok}")
