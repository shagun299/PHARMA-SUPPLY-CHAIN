from __future__ import annotations

import streamlit as st

from src.db import init_db, query_one
from src.seed import seed_demo_data
from src.ui import apply_styles

st.set_page_config(
    page_title="API Sentinel | Supply Intelligence",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()
apply_styles()

st.sidebar.markdown("# 🧭 API SENTINEL")
st.sidebar.caption("Pharmaceutical supply intelligence")
st.sidebar.markdown("---")

if query_one("SELECT COUNT(*) AS n FROM apis")["n"] == 0:
    st.sidebar.info("Your workspace is ready. Load example records to explore the application.")
    if st.sidebar.button("Load demo workspace", type="primary", use_container_width=True):
        seed_demo_data()
        st.rerun()

pages = [
    st.Page("pages/dashboard.py", title="Overview", icon="📊", default=True),
    st.Page("pages/api_intelligence.py", title="API intelligence", icon="🧬"),
    st.Page("pages/suppliers.py", title="Suppliers", icon="🏭"),
    st.Page("pages/inventory.py", title="Inventory", icon="📦"),
    st.Page("pages/purchase_orders.py", title="Purchase orders", icon="🧾"),
    st.Page("pages/import_intelligence.py", title="Import intelligence", icon="🌐"),
    st.Page("pages/risk_overview.py", title="Risk overview", icon="⚠️"),
]

st.sidebar.markdown("---")
st.sidebar.caption("WORKSPACE")
nav = st.navigation(pages)
with st.sidebar:
    st.markdown("---")
    st.caption("API SENTINEL · MVP")
    st.caption("Decision support only. Not a validated procurement or quality-release system.")

nav.run()
