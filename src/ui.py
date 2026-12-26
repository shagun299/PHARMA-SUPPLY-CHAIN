from __future__ import annotations

from html import escape
import streamlit as st

CSS = """
<style>
:root{--ink:#15263d;--muted:#718096;--line:#e6ebf1;--accent:#167763;--accent-dark:#105f51;--canvas:#f4f7fa;--card:#fff}
html,body,[class*="css"]{font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
[data-testid="stAppViewContainer"]{background:var(--canvas)}
[data-testid="stHeader"]{background:rgba(244,247,250,.88)}
.main .block-container{padding:1.65rem 2.15rem 3.2rem;max-width:1540px}
h1,h2,h3,h4{color:var(--ink);letter-spacing:-.035em}
h1{font-size:2rem!important;font-weight:760!important;line-height:1.14!important;margin-bottom:.3rem!important}
h2{font-size:1.25rem!important;font-weight:720!important}
h3{font-size:1.03rem!important;font-weight:700!important}
p,label,[data-testid="stMarkdownContainer"]{color:#34445a}
[data-testid="stSidebar"],[data-testid="stSidebar"]>div:first-child{background:#112437;border-right:1px solid #1d354b}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,[data-testid="stSidebar"] label,[data-testid="stSidebar"] small{color:#c5d2df!important}
[data-testid="stSidebar"] hr{border-color:#294155}
[data-testid="stSidebarNav"]{padding-top:.3rem}
[data-testid="stSidebarNav"] a{border-radius:9px;margin:3px 7px;padding:.57rem .7rem;color:#d5e0ea!important}
[data-testid="stSidebarNav"] a:hover{background:#1b354b;color:#fff!important}
[data-testid="stSidebarNav"] a[aria-current="page"]{background:#1d514b;color:#fff!important;border-left:3px solid #58c4a7}
[data-testid="stMetric"]{background:var(--card);border:1px solid var(--line);border-radius:15px;padding:16px 18px;box-shadow:0 3px 14px rgba(25,42,62,.035);min-height:116px}
[data-testid="stMetricLabel"]{color:#738196!important;font-size:.79rem!important;font-weight:650!important}
[data-testid="stMetricValue"]{color:var(--ink)!important;font-weight:780!important;letter-spacing:-.04em}
[data-testid="stMetricDelta"]{font-size:.75rem!important}
.stButton>button,.stDownloadButton>button,[data-testid="stFormSubmitButton"]>button{border-radius:10px;min-height:2.55rem;font-weight:650;border:1px solid #dce4ec;transition:all .15s ease}
.stButton>button[kind="primary"],[data-testid="stFormSubmitButton"]>button[kind="primary"]{background:var(--accent);border-color:var(--accent);color:#fff}
.stButton>button[kind="primary"]:hover,[data-testid="stFormSubmitButton"]>button[kind="primary"]:hover{background:var(--accent-dark);border-color:var(--accent-dark)}
[data-testid="stForm"]{background:#fff;border:1px solid var(--line);border-radius:15px;padding:19px 20px}
[data-testid="stExpander"]{background:#fff;border:1px solid var(--line);border-radius:13px}
[data-testid="stDataFrame"],[data-testid="stTable"]{border:1px solid var(--line);border-radius:12px;overflow:hidden;background:#fff}
[data-testid="stAlert"]{border-radius:11px}
[data-baseweb="input"]>div,[data-baseweb="select"]>div,[data-testid="stDateInput"] input,[data-testid="stTextArea"] textarea{border-radius:9px!important}
[data-testid="stTabs"] button{font-weight:650}
[data-testid="stPlotlyChart"]{background:#fff;border:1px solid var(--line);border-radius:15px;padding:7px 8px 0}
.eyebrow{color:var(--accent);font-size:.69rem;font-weight:800;letter-spacing:.14em;text-transform:uppercase;margin-bottom:.45rem}
.page-subtitle{color:#728196;font-size:.93rem;margin-top:.2rem;margin-bottom:1.15rem}
.page-header{padding-bottom:1.1rem;margin-bottom:1.2rem;border-bottom:1px solid #e4eaf0}
.hero-panel{background:linear-gradient(112deg,#122d42 0%,#174a4b 62%,#1c675c 100%);border-radius:19px;padding:25px 28px;color:#fff;margin:.2rem 0 1.25rem;box-shadow:0 10px 28px rgba(16,57,65,.12)}
.hero-panel h2{color:#fff!important;font-size:1.55rem!important;margin:.28rem 0 .35rem!important}
.hero-panel p{color:#d2e4e6!important;margin:0;max-width:760px;font-size:.91rem}
.hero-kicker{color:#91d9c7;text-transform:uppercase;font-size:.68rem;font-weight:800;letter-spacing:.15em}
.section-head{display:flex;align-items:baseline;justify-content:space-between;gap:1rem;margin:1.35rem 0 .72rem}
.section-head strong{color:var(--ink);font-size:1.02rem;letter-spacing:-.02em}
.section-head span{color:#8390a2;font-size:.77rem}
.demo-note{display:flex;gap:10px;align-items:flex-start;background:#fff9ed;border:1px solid #f1e1bd;color:#7b5a19;padding:11px 14px;border-radius:11px;font-size:.82rem;margin:.35rem 0 1rem}
.demo-note strong{color:#6b4c12}
.sidebar-brand{padding:8px 5px 16px}
.brand-mark{display:inline-flex;width:35px;height:35px;border-radius:11px;align-items:center;justify-content:center;background:linear-gradient(145deg,#2c8877,#19574f);color:#fff;font-weight:850;font-size:1rem;box-shadow:0 5px 15px rgba(0,0,0,.18);vertical-align:middle;margin-right:9px}
.brand-name{display:inline-block;color:#f4f8fb;font-weight:820;font-size:1.03rem;letter-spacing:.07em;vertical-align:middle}
.brand-caption{color:#91a8bb;font-size:.72rem;margin:7px 0 0 45px}
.sidebar-foot{border:1px solid #294356;border-radius:11px;padding:11px 12px;background:#172f43;margin-top:1rem}
.sidebar-foot strong{color:#e8f0f5;font-size:.75rem}
.sidebar-foot span{display:block;color:#9fb1c1;font-size:.68rem;margin-top:3px}
.action-card{background:#fff;border:1px solid var(--line);border-radius:13px;padding:13px 14px;min-height:92px}
.action-card strong{color:var(--ink);font-size:.88rem;display:block;margin-bottom:4px}
.action-card span{color:#7a8799;font-size:.75rem;line-height:1.4}
@media(max-width:900px){.main .block-container{padding:1rem 1rem 2rem}h1{font-size:1.65rem!important}.hero-panel{padding:20px}}
</style>
"""

def apply_styles() -> None:
    st.markdown(CSS, unsafe_allow_html=True)

def page_header(title: str, subtitle: str, eyebrow: str = "API SENTINEL") -> None:
    st.markdown(
        f'<div class="page-header"><div class="eyebrow">{escape(eyebrow)}</div>'
        f'<h1>{escape(title)}</h1><div class="page-subtitle">{escape(subtitle)}</div></div>',
        unsafe_allow_html=True,
    )

def section_heading(title: str, helper: str | None = None) -> None:
    right = f'<span>{escape(helper)}</span>' if helper else ""
    st.markdown(f'<div class="section-head"><strong>{escape(title)}</strong>{right}</div>', unsafe_allow_html=True)

def format_inr(value: float | int | None) -> str:
    value = float(value or 0)
    if abs(value) >= 10_000_000:
        return f"₹{value / 10_000_000:.2f} Cr"
    if abs(value) >= 100_000:
        return f"₹{value / 100_000:.2f} L"
    return f"₹{value:,.0f}"

def show_demo_note() -> None:
    st.markdown(
        '<div class="demo-note"><span>ⓘ</span><div><strong>Demo workspace</strong> · '
        'Preloaded supplier, procurement, inventory and trade records are simulated examples. '
        'Use authorised company records or verified government trade data before making business decisions.</div></div>',
        unsafe_allow_html=True,
    )


def page_button(label: str, page: str, key: str, primary: bool = False) -> None:
    """Render a visible button that navigates to another Streamlit page."""
    if st.button(
        label,
        key=key,
        type="primary" if primary else "secondary",
        use_container_width=True,
    ):
        st.switch_page(page)
