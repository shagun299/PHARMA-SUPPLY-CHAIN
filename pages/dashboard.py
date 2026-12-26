from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.db import query_df, query_one
from src.ui import format_inr, page_header, show_demo_note

page_header("Supply chain overview", "A live view of materials, suppliers, inventory and procurement activity.")
show_demo_note()

api_count = int(query_one("SELECT COUNT(*) AS n FROM apis")["n"])
supplier_count = int(query_one("SELECT COUNT(*) AS n FROM suppliers")["n"])
po_pending = int(query_one("SELECT COUNT(*) AS n FROM purchase_orders WHERE status IN ('Pending','Confirmed','Partially Received')")["n"])
stock_value = float(query_one("""SELECT COALESCE(SUM(i.on_hand * COALESCE(p.avg_price,0)),0) AS v
    FROM inventory i LEFT JOIN (SELECT api_id, AVG(unit_price) AS avg_price FROM purchase_order_items GROUP BY api_id) p ON p.api_id=i.api_id""")["v"])
low_stock = int(query_one("""SELECT COUNT(*) AS n FROM inventory i JOIN apis a ON a.id=i.api_id
    WHERE (i.on_hand-i.reserved-i.quarantined) <= a.minimum_stock""")["n"])

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Materials tracked", f"{api_count:,}")
m2.metric("Registered suppliers", f"{supplier_count:,}")
m3.metric("Inventory value", format_inr(stock_value), help="Estimated using average recorded purchase-order unit price. Excludes materials without price history.")
m4.metric("Low-stock materials", f"{low_stock:,}")
m5.metric("Open purchase orders", f"{po_pending:,}")

st.markdown("### Inventory and procurement")
left, right = st.columns([1.35, 1])
with left:
    stock = query_df("""SELECT a.name AS material, a.unit, a.minimum_stock,
        ROUND(i.on_hand-i.reserved-i.quarantined,2) AS available_stock
        FROM apis a LEFT JOIN inventory i ON i.api_id=a.id ORDER BY available_stock ASC""")
    if not stock.empty:
        fig = px.bar(stock, x="material", y="available_stock", color="available_stock", color_continuous_scale=["#e7a34b", "#2c8a74"], title="Available inventory by material", hover_data=["unit", "minimum_stock"])
        fig.update_layout(height=340, margin=dict(l=10,r=10,t=50,b=10), coloraxis_showscale=False, plot_bgcolor="white", paper_bgcolor="white", xaxis_title=None, yaxis_title="Available stock")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Add API/material records and inventory to see the chart.")
with right:
    statuses = query_df("SELECT qualification_status AS status, COUNT(*) AS suppliers FROM suppliers GROUP BY qualification_status")
    if not statuses.empty:
        fig = px.pie(statuses, names="status", values="suppliers", hole=.62, title="Supplier qualification")
        fig.update_layout(height=340, margin=dict(l=10,r=10,t=50,b=10), paper_bgcolor="white", legend_title=None)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Supplier qualification distribution will appear here.")

st.markdown("### Needs attention")
alerts = query_df("""SELECT a.material_code, a.name AS material, a.criticality, a.unit,
    ROUND(i.on_hand-i.reserved-i.quarantined,2) AS available_stock, a.minimum_stock
    FROM apis a JOIN inventory i ON a.id=i.api_id
    WHERE (i.on_hand-i.reserved-i.quarantined) <= a.minimum_stock
    ORDER BY CASE a.criticality WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END""")
if alerts.empty:
    st.success("No materials are currently below their configured minimum stock level.")
else:
    st.dataframe(alerts, use_container_width=True, hide_index=True)

c1, c2 = st.columns([1, 1])
with c1:
    delayed = query_df("""SELECT p.po_number, s.name AS supplier, p.expected_delivery_date, p.status
        FROM purchase_orders p JOIN suppliers s ON s.id=p.supplier_id
        WHERE p.status IN ('Pending','Confirmed','Partially Received') AND p.expected_delivery_date < date('now')
        ORDER BY p.expected_delivery_date""")
    st.markdown("#### Overdue purchase orders")
    if delayed.empty:
        st.caption("No overdue open purchase orders.")
    else:
        st.dataframe(delayed, use_container_width=True, hide_index=True)
with c2:
    activity = query_df("SELECT created_at, action, entity_type, description FROM activity_logs ORDER BY id DESC LIMIT 7")
    st.markdown("#### Recent activity")
    if activity.empty:
        st.caption("Activity will appear as you use the workspace.")
    else:
        st.dataframe(activity, use_container_width=True, hide_index=True)
