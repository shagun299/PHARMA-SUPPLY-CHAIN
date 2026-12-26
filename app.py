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

with st.sidebar:
    st.markdown(
        '<div class="sidebar-brand"><span class="brand-mark">A</span>'
        '<span class="brand-name">API SENTINEL</span>'
        '<div class="brand-caption">PHARMACEUTICAL SUPPLY INTELLIGENCE</div></div>',
        unsafe_allow_html=True,
    )
    st.markdown("---")
    api_count = int(query_one("SELECT COUNT(*) AS n FROM apis")["n"])
    if api_count == 0:
        st.caption("WORKSPACE SETUP")
        st.info("Your workspace is ready. Load illustrative records to explore the modules.")
        if st.button("Load demo workspace", type="primary", use_container_width=True):
            seed_demo_data()
            st.rerun()
    else:
        st.caption("WORKSPACE")
        st.markdown(
            f'<div class="sidebar-foot"><strong>{api_count} materials tracked</strong>'
            '<span>Local workspace · Demo or company data</span></div>',
            unsafe_allow_html=True,
        )

navigation = {
    "CONTROL CENTER": [
        st.Page("pages/dashboard.py", title="Overview", icon="📊", default=True),
    ],
    "SUPPLY INTELLIGENCE": [
        st.Page("pages/api_intelligence.py", title="API intelligence", icon="🧬"),
        st.Page("pages/import_intelligence.py", title="Import intelligence", icon="🌐"),
        st.Page("pages/risk_overview.py", title="Risk overview", icon="⚠️"),
    ],
    "OPERATIONS": [
        st.Page("pages/inventory.py", title="Inventory", icon="📦"),
        st.Page("pages/purchase_orders.py", title="Purchase orders", icon="🧾"),
        st.Page("pages/batch_quality.py", title="Batch & quality", icon="🧪"),
        st.Page("pages/control_tower.py", title="Control tower", icon="🎯"),
    ],
    "SUPPLIER NETWORK": [
        st.Page("pages/suppliers.py", title="Suppliers", icon="🏭"),
        st.Page("pages/supplier_intelligence.py", title="Supplier intelligence", icon="📈"),
    ],
    "GOVERNANCE": [
        st.Page("pages/reports_audit.py", title="Reports & audit", icon="📑"),
    ],
}

nav = st.navigation(navigation, position="sidebar")
with st.sidebar:
    st.markdown(
        '<div class="sidebar-foot"><strong>API SENTINEL · MVP</strong>'
        '<span>Decision support workspace. Supplier approvals and procurement decisions remain with authorised personnel.</span></div>',
        unsafe_allow_html=True,
    )

nav.run()
