from __future__ import annotations

import streamlit as st


CSS = """
<style>
:root { --ink:#172b4d; --muted:#667085; --line:#e7ebf1; --accent:#176b5b; --canvas:#f6f8fb; }
.main .block-container { padding-top: 1.65rem; padding-bottom: 3rem; max-width: 1440px; }
[data-testid="stAppViewContainer"] { background: #f7f9fc; }
[data-testid="stSidebar"] { background: #ffffff; border-right: 1px solid #e8edf3; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #40516a; }
h1,h2,h3 { color:#172b4d; letter-spacing:-0.025em; }
h1 { font-weight:750 !important; }
[data-testid="stMetric"] { background:#ffffff; border:1px solid #e8edf3; border-radius:14px; padding:16px 18px; box-shadow:0 2px 10px rgba(20,35,60,.025); }
[data-testid="stMetricLabel"] { color:#667085 !important; font-size:.82rem !important; }
[data-testid="stMetricValue"] { color:#172b4d !important; font-weight:750 !important; }
.stButton > button, .stDownloadButton > button { border-radius:9px; min-height:2.55rem; font-weight:600; }
.stButton > button[kind="primary"] { background:#176b5b; border-color:#176b5b; }
.stButton > button[kind="primary"]:hover { background:#125747; border-color:#125747; }
[data-testid="stForm"] { background:#fff; border:1px solid #e8edf3; border-radius:14px; padding:18px; }
[data-testid="stDataFrame"] { border:1px solid #e8edf3; border-radius:12px; overflow:hidden; }
[data-testid="stAlert"] { border-radius:10px; }
section[data-testid="stSidebar"] .stRadio label { padding: .22rem 0; }
.small-muted { color:#667085; font-size:.86rem; }
.eyebrow { color:#176b5b; font-size:.72rem; font-weight:750; letter-spacing:.11em; text-transform:uppercase; }
.panel { background:#fff; border:1px solid #e8edf3; border-radius:14px; padding:16px 18px; }
.demo-note { background:#eff7f4; border:1px solid #d7ebe4; color:#285b4f; padding:10px 13px; border-radius:10px; font-size:.85rem; }
</style>
"""


def apply_styles() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(title: str, subtitle: str, eyebrow: str = "API SENTINEL") -> None:
    st.markdown(f'<div class="eyebrow">{eyebrow}</div>', unsafe_allow_html=True)
    st.title(title)
    st.caption(subtitle)


def format_inr(value: float | int | None) -> str:
    value = float(value or 0)
    if abs(value) >= 10_000_000:
        return f"₹{value / 10_000_000:.2f} Cr"
    if abs(value) >= 100_000:
        return f"₹{value / 100_000:.2f} L"
    return f"₹{value:,.0f}"


def show_demo_note() -> None:
    st.markdown('<div class="demo-note">Demo workspace: preloaded procurement and import records are simulated examples. Replace them with authorised company records or sourced government trade data before drawing business conclusions.</div>', unsafe_allow_html=True)
