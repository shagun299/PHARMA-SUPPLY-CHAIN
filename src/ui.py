from __future__ import annotations

from html import escape
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');

:root{
  --ink:#13283a;--muted:#718397;--line:#e3eaf0;--accent:#167966;
  --accent-dark:#0e6354;--accent-soft:#e8f5f0;--canvas:#f3f6f8;
  --card:#ffffff;--navy:#0d2234;--navy-2:#132f43;
  --shadow:0 10px 28px rgba(17,39,59,.055);
}
html,body,[class*="css"]{
  font-family:"DM Sans",ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
}
[data-testid="stAppViewContainer"]{
  background:
    radial-gradient(ellipse at 88% 0%,rgba(35,133,111,.055),transparent 28rem),
    var(--canvas);
}
[data-testid="stHeader"]{background:rgba(243,246,248,.86);backdrop-filter:blur(14px)}
[data-testid="stToolbar"]{right:1.25rem}
.main .block-container{padding:1.8rem 2.25rem 3.4rem;max-width:1600px}
h1,h2,h3,h4{
  color:var(--ink);font-family:"Manrope","DM Sans",sans-serif;
  letter-spacing:-.04em;
}
h1{font-size:2.12rem!important;font-weight:800!important;line-height:1.12!important;margin-bottom:.25rem!important}
h2{font-size:1.28rem!important;font-weight:750!important}
h3{font-size:1.04rem!important;font-weight:750!important}
p,label,[data-testid="stMarkdownContainer"]{color:#344a5d}
[data-testid="stCaptionContainer"]{color:#8291a0}
a{color:var(--accent)}
hr{border-color:var(--line)!important}

/* Sidebar: darker, calmer, and organised */
[data-testid="stSidebar"],[data-testid="stSidebar"]>div:first-child{
  background:
    radial-gradient(circle at 0% 0%,rgba(37,111,105,.24),transparent 18rem),
    linear-gradient(180deg,#0d2234 0%,#10293d 100%);
  border-right:1px solid #1b384d;
}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] label,[data-testid="stSidebar"] small{color:#c1cfda!important}
[data-testid="stSidebar"] hr{border-color:#294357!important;margin:.75rem 0}
[data-testid="stSidebarNav"]{padding-top:.4rem}
[data-testid="stSidebarNav"] a{
  border-radius:11px;margin:3px 7px;padding:.63rem .78rem;
  color:#c9d6e0!important;font-size:.9rem;font-weight:550;
  transition:background .16s ease,color .16s ease,transform .16s ease;
}
[data-testid="stSidebarNav"] a:hover{
  background:rgba(255,255,255,.075);color:#fff!important;transform:translateX(2px)
}
[data-testid="stSidebarNav"] a[aria-current="page"]{
  color:#fff!important;background:linear-gradient(100deg,rgba(31,128,108,.44),rgba(31,128,108,.18));
  box-shadow:inset 3px 0 #69d2b3,0 4px 14px rgba(0,0,0,.1);
}
[data-testid="stSidebarNav"] [data-testid="stNavSectionHeader"]{
  color:#7792a5!important;font-size:.65rem!important;font-weight:800!important;
  letter-spacing:.14em;text-transform:uppercase;padding:1rem .85rem .28rem;
}
.sidebar-brand{padding:10px 6px 17px}
.brand-mark{
  display:inline-flex;width:39px;height:39px;border-radius:13px;align-items:center;
  justify-content:center;background:linear-gradient(145deg,#36a58b,#176354);
  color:#fff;font-weight:850;font-size:1.04rem;box-shadow:0 7px 19px rgba(0,0,0,.22);
  vertical-align:middle;margin-right:10px;border:1px solid rgba(255,255,255,.15)
}
.brand-name{
  display:inline-block;color:#f3f8fb;font-family:"Manrope",sans-serif;
  font-weight:850;font-size:1.02rem;letter-spacing:.075em;vertical-align:middle
}
.brand-caption{color:#8faabd;font-size:.65rem;margin:8px 0 0 49px;letter-spacing:.095em;font-weight:700}
.sidebar-foot{
  border:1px solid #29485b;border-radius:13px;padding:12px 13px;
  background:linear-gradient(145deg,rgba(31,65,84,.72),rgba(18,45,64,.8));margin-top:1rem
}
.sidebar-foot strong{color:#edf5f8;font-size:.75rem}
.sidebar-foot span{display:block;color:#9fb5c4;font-size:.68rem;margin-top:4px;line-height:1.45}

/* Metrics and interactive controls */
[data-testid="stMetric"]{
  position:relative;overflow:hidden;background:linear-gradient(145deg,#fff 0%,#fbfdfd 100%);
  border:1px solid var(--line);border-radius:17px;padding:17px 18px;
  box-shadow:var(--shadow);min-height:121px;
}
[data-testid="stMetric"]:before{
  content:"";position:absolute;left:0;top:0;width:100%;height:3px;
  background:linear-gradient(90deg,#167966,#73c6ab 72%,transparent);
}
[data-testid="stMetricLabel"]{color:#718397!important;font-size:.76rem!important;font-weight:700!important;letter-spacing:.025em}
[data-testid="stMetricValue"]{
  color:var(--ink)!important;font-family:"Manrope",sans-serif;
  font-weight:800!important;letter-spacing:-.055em;font-size:1.85rem!important
}
[data-testid="stMetricDelta"]{font-size:.75rem!important;font-weight:650}
.stButton>button,.stDownloadButton>button,[data-testid="stFormSubmitButton"]>button{
  border-radius:11px;min-height:2.62rem;font-weight:700;font-size:.86rem;
  border:1px solid #d7e1e8;background:#fff;color:#264257;
  box-shadow:0 2px 6px rgba(17,39,59,.025);
  transition:all .16s ease;
}
.stButton>button:hover,.stDownloadButton>button:hover{
  border-color:#9fcabd;color:var(--accent-dark);background:#f8fcfa;
  box-shadow:0 5px 14px rgba(18,91,75,.08);transform:translateY(-1px)
}
.stButton>button[kind="primary"],[data-testid="stFormSubmitButton"]>button[kind="primary"]{
  background:linear-gradient(135deg,#19836e,#126653);border-color:#167260;color:#fff;
  box-shadow:0 5px 13px rgba(19,113,93,.18)
}
.stButton>button[kind="primary"]:hover,[data-testid="stFormSubmitButton"]>button[kind="primary"]:hover{
  background:linear-gradient(135deg,#146f5e,#0d5949);border-color:#105c4c;color:#fff;
  box-shadow:0 7px 18px rgba(19,113,93,.23)
}
[data-testid="stForm"]{
  background:linear-gradient(145deg,#fff,#fbfdfd);border:1px solid var(--line);
  border-radius:16px;padding:20px 21px;box-shadow:0 5px 18px rgba(17,39,59,.035)
}
[data-testid="stExpander"]{background:#fff;border:1px solid var(--line);border-radius:14px;overflow:hidden}
[data-testid="stDataFrame"],[data-testid="stTable"]{
  border:1px solid var(--line);border-radius:13px;overflow:hidden;background:#fff;
  box-shadow:0 3px 12px rgba(17,39,59,.025)
}
[data-testid="stAlert"]{border-radius:12px;border:1px solid rgba(20,60,70,.08)}
[data-baseweb="input"]>div,[data-baseweb="select"]>div,
[data-testid="stDateInput"] input,[data-testid="stTextArea"] textarea{
  border-radius:10px!important;background:#fff
}
[data-baseweb="input"]>div:focus-within,[data-baseweb="select"]>div:focus-within{
  border-color:#68ad9a!important;box-shadow:0 0 0 3px rgba(22,121,102,.1)!important
}
[data-testid="stTabs"] button{font-weight:700}
[data-testid="stTabs"] button[aria-selected="true"]{color:var(--accent)!important}
[data-testid="stPlotlyChart"]{
  background:#fff;border:1px solid var(--line);border-radius:16px;
  padding:8px 9px 0;box-shadow:0 5px 18px rgba(17,39,59,.035)
}

/* Reusable page hierarchy */
.eyebrow{
  color:var(--accent);font-size:.67rem;font-weight:850;letter-spacing:.16em;
  text-transform:uppercase;margin-bottom:.48rem
}
.page-subtitle{color:#78899a;font-size:.93rem;margin-top:.26rem;margin-bottom:1.2rem}
.page-header{
  padding:0 0 1.2rem;margin-bottom:1.35rem;
  border-bottom:1px solid #e1e8ed
}
.section-head{
  display:flex;align-items:baseline;justify-content:space-between;gap:1rem;
  margin:1.55rem 0 .78rem;padding-bottom:.5rem;border-bottom:1px solid #e5ebef
}
.section-head strong{
  color:var(--ink);font-family:"Manrope",sans-serif;
  font-size:1rem;font-weight:800;letter-spacing:-.035em
}
.section-head span{color:#8998a7;font-size:.74rem;text-align:right}

/* Dashboard hero */
.hero-panel{
  position:relative;isolation:isolate;overflow:hidden;display:flex;
  align-items:center;justify-content:space-between;gap:2rem;
  background:
    radial-gradient(circle at 78% 20%,rgba(94,202,170,.24),transparent 17rem),
    linear-gradient(112deg,#102a40 0%,#164354 52%,#176b60 100%);
  border:1px solid rgba(255,255,255,.08);border-radius:23px;
  padding:29px 31px;color:#fff;margin:.15rem 0 1.25rem;
  box-shadow:0 16px 34px rgba(13,48,63,.16)
}
.hero-panel:after{
  content:"";position:absolute;inset:0;z-index:-1;opacity:.12;
  background-image:radial-gradient(rgba(255,255,255,.8) .7px,transparent .7px);
  background-size:18px 18px;mask-image:linear-gradient(90deg,transparent 22%,#000 100%)
}
.hero-content{min-width:0;max-width:740px}
.hero-panel h2{
  color:#fff!important;font-size:1.72rem!important;line-height:1.18!important;
  margin:.38rem 0 .55rem!important;letter-spacing:-.055em
}
.hero-panel p{color:#d1e2e7!important;margin:0;max-width:720px;font-size:.9rem;line-height:1.65}
.hero-kicker{
  color:#8ce0c4;text-transform:uppercase;font-size:.66rem;
  font-weight:850;letter-spacing:.17em
}
.hero-side{
  flex:0 0 245px;border:1px solid rgba(224,255,245,.2);
  background:rgba(7,34,48,.24);backdrop-filter:blur(10px);
  border-radius:17px;padding:17px 18px
}
.hero-side-label{color:#a4d8cb;font-size:.63rem;font-weight:850;letter-spacing:.14em}
.hero-side strong{display:block;color:#fff;font-family:"Manrope",sans-serif;font-size:1.02rem;margin:.5rem 0 .22rem}
.hero-side span{display:block;color:#c3d9de;font-size:.72rem;line-height:1.5}
.hero-status{display:inline-flex;align-items:center;gap:7px;color:#b5f0d8;font-size:.68rem;font-weight:750;margin-top:12px}
.hero-status:before{content:"";width:7px;height:7px;border-radius:50%;background:#6de0ae;box-shadow:0 0 0 4px rgba(109,224,174,.13)}
.demo-note{
  display:flex;gap:10px;align-items:flex-start;background:#fff9ed;
  border:1px solid #efe0be;color:#7b5b20;padding:11px 14px;
  border-radius:12px;font-size:.79rem;margin:.35rem 0 1rem
}
.demo-note strong{color:#6b4d13}

/* Quick actions and module cards */
.action-card{
  position:relative;overflow:hidden;background:linear-gradient(145deg,#fff,#fbfdfd);
  border:1px solid var(--line);border-radius:15px;padding:15px 15px 13px;
  min-height:106px;margin-bottom:8px;transition:transform .16s ease,box-shadow .16s ease,border-color .16s ease
}
.action-card:hover{transform:translateY(-2px);border-color:#b8d8cd;box-shadow:0 9px 22px rgba(17,70,61,.07)}
.action-icon{
  display:inline-flex;align-items:center;justify-content:center;width:31px;height:31px;
  border-radius:10px;background:var(--accent-soft);color:var(--accent-dark);
  font-size:1rem;font-weight:800;margin-bottom:10px
}
.action-card strong{color:var(--ink);font-family:"Manrope",sans-serif;font-size:.85rem;display:block;margin-bottom:4px;font-weight:800}
.action-card span{color:#7a8a9a;font-size:.73rem;line-height:1.45;display:block}
.tool-card{
  background:#fff;border:1px solid var(--line);border-radius:14px;
  padding:13px 14px 11px;min-height:96px;margin-bottom:8px;
  box-shadow:0 3px 12px rgba(17,39,59,.025)
}
.tool-card strong{display:block;color:var(--ink);font-family:"Manrope",sans-serif;font-weight:800;font-size:.81rem;margin-bottom:4px}
.tool-card span{display:block;color:#8292a1;font-size:.72rem;line-height:1.42}
.tool-kicker{color:var(--accent)!important;font-size:.61rem!important;font-weight:850!important;letter-spacing:.13em;text-transform:uppercase;margin-bottom:5px}
@media(max-width:1050px){
  .main .block-container{padding:1.35rem 1.25rem 2.4rem}
  .hero-panel{padding:23px 24px}
  .hero-side{flex-basis:210px}
}
@media(max-width:700px){
  .main .block-container{padding:1rem .85rem 2rem}
  h1{font-size:1.68rem!important}
  .hero-panel{display:block;padding:21px 19px;border-radius:18px}
  .hero-panel h2{font-size:1.42rem!important}
  .hero-side{margin-top:17px}
  .section-head{align-items:flex-start;flex-direction:column;gap:.2rem}
  .section-head span{text-align:left}
  [data-testid="stMetric"]{min-height:105px;padding:14px}
  [data-testid="stMetricValue"]{font-size:1.55rem!important}
}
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
    st.markdown(
        f'<div class="section-head"><strong>{escape(title)}</strong>{right}</div>',
        unsafe_allow_html=True,
    )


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
