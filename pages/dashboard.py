from __future__ import annotations

from datetime import date

import plotly.express as px
import streamlit as st

from src.db import query_df, query_one
from src.ui import format_inr, page_button, section_heading, show_demo_note

st.markdown(
    f'<div class="hero-panel">'
    f'<div class="hero-content">'
    f'<div class="hero-kicker">SUPPLY CHAIN CONTROL CENTER · {date.today().strftime("%d %b %Y").upper()}</div>'
    '<h2>See risk earlier. Plan supply smarter.</h2>'
    '<p>One workspace to understand API sourcing exposure, material availability, supplier readiness and procurement activity across your operation.</p>'
    '</div>'
    '<div class="hero-side">'
    '<div class="hero-side-label">API SENTINEL WORKSPACE</div>'
    '<strong>Operations at a glance</strong>'
    '<span>Connect material availability, supplier readiness and batch quality in one control view.</span>'
    '<div class="hero-status">Workspace ready</div>'
    '</div></div>',
    unsafe_allow_html=True,
)
show_demo_note()

api_count = int(query_one("SELECT COUNT(*) AS n FROM apis")["n"])
supplier_count = int(query_one("SELECT COUNT(*) AS n FROM suppliers")["n"])
approved_count = int(query_one("SELECT COUNT(*) AS n FROM suppliers WHERE qualification_status='Approved'")["n"])
po_open = int(query_one("SELECT COUNT(*) AS n FROM purchase_orders WHERE status IN ('Pending','Confirmed','Partially Received')")["n"])
stock_value = float(query_one("""SELECT COALESCE(SUM(i.on_hand * COALESCE(p.avg_price,0)),0) AS v
    FROM inventory i LEFT JOIN (SELECT api_id, AVG(unit_price) AS avg_price FROM purchase_order_items GROUP BY api_id) p ON p.api_id=i.api_id""")["v"])
low_stock = int(query_one("""SELECT COUNT(*) AS n FROM apis a LEFT JOIN inventory i ON i.api_id=a.id
    WHERE (COALESCE(i.on_hand,0)-COALESCE(i.reserved,0)-COALESCE(i.quarantined,0)) <= a.minimum_stock""")["n"])
overdue_pos = int(query_one("""SELECT COUNT(*) AS n FROM purchase_orders
    WHERE status IN ('Pending','Confirmed','Partially Received') AND expected_delivery_date < date('now')""")["n"])

section_heading("Operational snapshot", "Live figures from your workspace database")
m1, m2, m3, m4 = st.columns(4)
m1.metric("API / materials", f"{api_count:,}", help="Registered materials in the material master.")
m2.metric("Approved suppliers", f"{approved_count:,}", help=f"{supplier_count:,} total supplier records.")
m3.metric("Inventory value", format_inr(stock_value), help="Estimate based on average recorded PO unit prices; excludes materials without price history.")
m4.metric(
    "Open purchase orders",
    f"{po_open:,}",
    delta=f"{overdue_pos} overdue" if overdue_pos else "No overdue orders",
    delta_color="inverse" if overdue_pos else "off",
)

section_heading("Quick actions", "Common workflows, one click away")
qa1, qa2, qa3, qa4 = st.columns(4)
with qa1:
    st.markdown('<div class="action-card"><span class="action-icon">＋</span><strong>Add a material</strong><span>Register an API, intermediate or excipient.</span></div>', unsafe_allow_html=True)
    page_button("Add material", "pages/api_intelligence.py", "dashboard_add_material", primary=True)
with qa2:
    st.markdown('<div class="action-card"><span class="action-icon">⌂</span><strong>Register supplier</strong><span>Maintain vendor details and qualification status.</span></div>', unsafe_allow_html=True)
    page_button("Register supplier", "pages/suppliers.py", "dashboard_add_supplier")
with qa3:
    st.markdown('<div class="action-card"><span class="action-icon">▦</span><strong>Record stock</strong><span>Post receipts, issues and stock allocations.</span></div>', unsafe_allow_html=True)
    page_button("Manage inventory", "pages/inventory.py", "dashboard_open_inventory")
with qa4:
    st.markdown('<div class="action-card"><span class="action-icon">↗</span><strong>Create purchase order</strong><span>Plan replenishment from an approved supplier.</span></div>', unsafe_allow_html=True)
    page_button("Create purchase order", "pages/purchase_orders.py", "dashboard_create_po")

section_heading("Operations suite", "Quality, supplier performance and daily action management")
ops1, ops2, ops3, ops4 = st.columns(4)
with ops1:
    st.markdown('<div class="tool-card"><span class="tool-kicker">QUALITY CONTROL</span><strong>Batch & quality</strong><span>Track batch status, expiry, retest dates and supporting documents.</span></div>', unsafe_allow_html=True)
    page_button("Open quality", "pages/batch_quality.py", "dashboard_batch_quality", primary=True)
with ops2:
    st.markdown('<div class="tool-card"><span class="tool-kicker">VENDOR INSIGHTS</span><strong>Supplier intelligence</strong><span>Review supplier performance and qualification signals.</span></div>', unsafe_allow_html=True)
    page_button("View suppliers", "pages/supplier_intelligence.py", "dashboard_supplier_intelligence")
with ops3:
    st.markdown('<div class="tool-card"><span class="tool-kicker">ACTION CENTER</span><strong>Control tower</strong><span>Bring overdue orders, expiring documents and stock risks together.</span></div>', unsafe_allow_html=True)
    page_button("Open control tower", "pages/control_tower.py", "dashboard_control_tower")
with ops4:
    st.markdown('<div class="tool-card"><span class="tool-kicker">GOVERNANCE</span><strong>Reports & audit</strong><span>Review activity history and export operational records.</span></div>', unsafe_allow_html=True)
    page_button("View reports", "pages/reports_audit.py", "dashboard_reports_audit")

section_heading("Supply position", "Inventory availability and supplier qualification")
left, right = st.columns([1.35, 1])
with left:
    stock = query_df("""SELECT a.name AS material, a.unit, a.minimum_stock,
        ROUND(COALESCE(i.on_hand,0)-COALESCE(i.reserved,0)-COALESCE(i.quarantined,0),2) AS available_stock,
        a.criticality
        FROM apis a LEFT JOIN inventory i ON i.api_id=a.id ORDER BY available_stock ASC""")
    if not stock.empty:
        chart_stock = stock.sort_values("available_stock", ascending=True).head(8)
        fig = px.bar(
            chart_stock,
            x="available_stock",
            y="material",
            orientation="h",
            color="criticality",
            color_discrete_map={
                "Critical": "#c95b58",
                "High": "#d68b45",
                "Medium": "#3c8f91",
                "Low": "#9aa8b8",
            },
            hover_data=["unit", "minimum_stock"],
        )
        fig.update_layout(
            height=330,
            margin=dict(l=8, r=16, t=12, b=12),
            paper_bgcolor="white",
            plot_bgcolor="white",
            xaxis_title="Available stock",
            yaxis_title=None,
            legend_title=None,
            font=dict(family="DM Sans, sans-serif", color="#526176", size=11),
            yaxis=dict(autorange="reversed", showgrid=False),
            xaxis=dict(gridcolor="#edf1f5", zeroline=False),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("Add a material to start tracking stock availability.")
        page_button("＋ Add a material", "pages/api_intelligence.py", "dashboard_stock_add_material")

with right:
    statuses = query_df(
        "SELECT qualification_status AS status, COUNT(*) AS suppliers FROM suppliers GROUP BY qualification_status"
    )
    if not statuses.empty:
        palette = {
            "Approved": "#23836f",
            "Under Evaluation": "#d49a46",
            "Suspended": "#c45e5b",
            "Not Qualified": "#8592a3",
        }
        fig = px.pie(
            statuses,
            names="status",
            values="suppliers",
            hole=.72,
            color="status",
            color_discrete_map=palette,
        )
        fig.update_traces(
            textposition="inside",
            textinfo="percent",
            marker=dict(line=dict(color="#ffffff", width=3)),
        )
        fig.update_layout(
            height=330,
            margin=dict(l=8, r=8, t=12, b=10),
            paper_bgcolor="white",
            legend_title=None,
            font=dict(family="DM Sans, sans-serif", color="#526176", size=10),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("Register suppliers to see qualification distribution.")
        page_button("＋ Register a supplier", "pages/suppliers.py", "dashboard_chart_add_supplier")

section_heading("Needs attention", f"{low_stock} low-stock materials · {overdue_pos} overdue orders")
low = query_df("""SELECT a.material_code AS code,a.name AS material,a.criticality,a.unit,
    ROUND(COALESCE(i.on_hand,0)-COALESCE(i.reserved,0)-COALESCE(i.quarantined,0),2) AS available,
    a.minimum_stock AS minimum
    FROM apis a LEFT JOIN inventory i ON i.api_id=a.id
    WHERE (COALESCE(i.on_hand,0)-COALESCE(i.reserved,0)-COALESCE(i.quarantined,0)) <= a.minimum_stock
    ORDER BY CASE a.criticality WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END, available""")
delayed = query_df("""SELECT p.po_number AS order_no,s.name AS supplier,p.expected_delivery_date AS due_date,
    p.status,a.name AS material
    FROM purchase_orders p JOIN suppliers s ON s.id=p.supplier_id
    JOIN purchase_order_items i ON i.purchase_order_id=p.id JOIN apis a ON a.id=i.api_id
    WHERE p.status IN ('Pending','Confirmed','Partially Received') AND p.expected_delivery_date < date('now')
    ORDER BY p.expected_delivery_date LIMIT 8""")

attention_left, attention_right = st.columns(2)
with attention_left:
    st.markdown("**Low-stock materials**")
    if low.empty:
        st.success("All materials are above their configured minimum stock.")
    else:
        st.dataframe(low, use_container_width=True, hide_index=True, height=250)
with attention_right:
    st.markdown("**Overdue purchase orders**")
    if delayed.empty:
        st.success("No overdue open purchase orders.")
    else:
        st.dataframe(delayed, use_container_width=True, hide_index=True, height=250)

section_heading("Procurement activity", "Recent changes recorded in the activity log")
activity = query_df("SELECT created_at,action,entity_type,description FROM activity_logs ORDER BY id DESC LIMIT 8")
if activity.empty:
    st.caption("Activity will appear here as you start using the workspace.")
else:
    st.dataframe(activity, use_container_width=True, hide_index=True, height=260)

st.caption("API Sentinel MVP · Rule-based alerts only. Forecasting and machine-learning risk estimates are not yet enabled.")
