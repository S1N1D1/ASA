"""
components.py - Reusable Streamlit UI fragments (cards, pills, banners, headers).

Pure presentation: these take already-computed values and render them. No
calculations live here.
"""
from __future__ import annotations

from typing import Optional

import streamlit as st

from core import config
from core.gates import GateStatus

_PILL_CLASS = {
    "Pass": "pill-pass", "Warning": "pill-warn", "Fail": "pill-fail", "Missing": "pill-missing",
    "GO": "pill-pass", "PARTIAL": "pill-warn", "HOLD": "pill-fail",
    "Unlocked": "pill-pass", "Hold": "pill-fail", "Conditional": "pill-warn",
    "Justified": "pill-pass", "Not justified": "pill-fail",
    "Confirmed": "pill-pass", "Benchmark": "pill-warn", "Provisional": "pill-warn",
    "Pending": "pill-missing", "Missing": "pill-missing", "Blocked": "pill-fail",
}


def page_header(eyebrow: str, title: str, subtitle: str = ""):
    st.markdown(
        f"<div class='page-eyebrow'>{eyebrow}</div>"
        f"<div class='page-title'>{title}</div>"
        + (f"<div class='page-sub'>{subtitle}</div>" if subtitle else ""),
        unsafe_allow_html=True,
    )


def pill(text: str) -> str:
    cls = _PILL_CLASS.get(text, "pill-missing")
    return f"<span class='pill {cls}'>{text}</span>"


def metric_card(label: str, value: str, delta: str = "", sub: str = "",
                delta_color: Optional[str] = None):
    delta_html = ""
    if delta:
        col = delta_color or config.THEME["muted"]
        delta_html = f"<div class='delta' style='color:{col}'>{delta}</div>"
    sub_html = f"<div class='sub'>{sub}</div>" if sub else ""
    st.markdown(
        f"<div class='metric-card'><div class='label'>{label}</div>"
        f"<div class='value'>{value}</div>{delta_html}{sub_html}</div>",
        unsafe_allow_html=True,
    )


def decision_banner(headline: str, why: str, status: GateStatus):
    cls = {"GO": "decision-go", "PARTIAL": "decision-partial",
           "HOLD": "decision-hold"}.get(status.value, "decision-partial")
    st.markdown(
        f"<div class='decision-banner {cls}'>"
        f"<div class='headline'>{headline}</div>"
        f"<div class='why'>{why}</div></div>",
        unsafe_allow_html=True,
    )


def phase_chip(phase: str, status_word: str):
    cls = _PILL_CLASS.get(status_word, "pill-missing")
    color = {"pill-pass": config.THEME["pass"], "pill-warn": config.THEME["warn"],
             "pill-fail": config.THEME["fail"], "pill-missing": config.THEME["missing"]}[cls]
    st.markdown(
        f"<div class='phase-chip'><div class='ph'>{phase}</div>"
        f"<div class='st' style='color:{color}'>{status_word}</div></div>",
        unsafe_allow_html=True,
    )


def note(text: str, kind: str = "note"):
    cls = {"note": "note-box", "warn": "warn-box", "fail": "fail-box"}.get(kind, "note-box")
    st.markdown(f"<div class='{cls}'>{text}</div>", unsafe_allow_html=True)


def section_caption(text: str):
    st.markdown(f"<div class='page-sub' style='margin-top:-4px'>{text}</div>",
                unsafe_allow_html=True)
