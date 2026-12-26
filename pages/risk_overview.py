from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from src.db import query_df
from src.logic import import_concentration, stock_risk
from src.ui import page_header, show_demo_note

page_header("Risk overview", "Understand operational exposure through transparent, rule-based indicators.")
show_demo_note()

alerts: list[dict[str, str]] = []
stock = query_df("""SELECT a.id,a.material_code,a.name,a.unit,a.criticality,a.minimum_stock,
    COALESCE(i.on_hand,0) AS on_hand,COALESCE(i.reserved,0) AS reserved,COALESCE(i.quarantined,0) AS quarantined
    FROM apis a LEFT JOIN inventory i ON i.api_id=a.id""")
po = query_df("""SELECT p.po_number,p.expected_delivery_date,p.status,s.name AS supplier,s.qualification_status,
    a.name AS material,i.ordered_qty,i.received_qty
    FROM purchase_orders p JOIN suppliers s ON s.id=p.supplier_id
    JOIN purchase_order_items i ON i.purchase_order_id=p.id JOIN apis a ON a.id=i.api_id""")
suppliers = query_df("SELECT supplier_code,name,country,qualification_status FROM suppliers")
imports = query_df("SELECT * FROM import_statistics")

for row in stock.itertuples():
    available = float(row.on_hand-row.reserved-row.quarantined)
    risk = stock_risk(None, float(row.minimum_stock), available)
    if risk in ["Critical","High"]:
        alerts.append({"Severity":risk,"Area":"Inventory","Item":f"{row.material_code} · {row.name}","Reason":f"Available stock {available:g} {row.unit}; minimum configured stock {row.minimum_stock:g} {row.unit}.","Suggested review":"Review near-term demand, open purchase orders and approved replenishment options."})

for row in po.itertuples():
    if row.status not in ["Completed","Cancelled"] and str(row.expected_delivery_date) < date.today().isoformat():
        alerts.append({"Severity":"High","Area":"Procurement","Item":row.po_number,"Reason":f"Expected delivery date {row.expected_delivery_date} has passed; {row.supplier} · {row.material}.","Suggested review":"Confirm latest supplier status and revise the expected receipt date."})

for row in suppliers.itertuples():
    if row.qualification_status in ["Suspended","Not Qualified"]:
        alerts.append({"Severity":"High","Area":"Supplier","Item":f"{row.supplier_code} · {row.name}","Reason":f"Supplier qualification status is {row.qualification_status}.","Suggested review":"Do not treat this supplier as approved. Refer to the company's quality-unit decision."})
    elif row.qualification_status == "Under Evaluation":
        alerts.append({"Severity":"Medium","Area":"Supplier","Item":f"{row.supplier_code} · {row.name}","Reason":"Supplier qualification is still under evaluation.","Suggested review":"Check qualification progress before procurement."})

if not imports.empty:
    for hs_code, group in imports.groupby("hs_code"):
        period = group.period.max()
        latest = group[group.period == period]
        concentrated = import_concentration(latest)
        hhi = float(concentrated.hhi.iloc[0]) if not concentrated.empty else 0
        if hhi >= 2500:
            alerts.append({"Severity":"High" if hhi >= 5000 else "Medium","Area":"Import exposure","Item":f"HS {hs_code}","Reason":f"Latest period {period} has HHI {hhi:,.0f} on a 0–10,000 scale.","Suggested review":"Review the HS-code mapping and evaluate company-level approved alternate sources."})

alerts_df = pd.DataFrame(alerts, columns=["Severity","Area","Item","Reason","Suggested review"])
critical = int((alerts_df.Severity == "Critical").sum()) if not alerts_df.empty else 0
high = int((alerts_df.Severity == "High").sum()) if not alerts_df.empty else 0
medium = int((alerts_df.Severity == "Medium").sum()) if not alerts_df.empty else 0
c1,c2,c3 = st.columns(3)
c1.metric("Critical alerts",critical)
c2.metric("High alerts",high)
c3.metric("Medium alerts",medium)
st.caption("Alert levels are transparent prototype rules, not validated regulatory or enterprise risk ratings.")

st.markdown("### Current risk signals")
if alerts_df.empty:
    st.success("No risk alerts generated from the current records and configured rules.")
else:
    order = {"Critical":0,"High":1,"Medium":2,"Low":3}
    alerts_df["_sort"] = alerts_df.Severity.map(order)
    alerts_df = alerts_df.sort_values(["_sort","Area","Item"]).drop(columns="_sort")
    st.dataframe(alerts_df,use_container_width=True,hide_index=True)
    st.download_button("Export risk register",alerts_df.to_csv(index=False).encode("utf-8"),"api_sentinel_risk_register.csv","text/csv")

with st.expander("How these prototype alerts are calculated"):
    st.markdown("- Inventory: compares available stock (on-hand less reserved and quarantined quantities) with the material's configured minimum stock.\n- Procurement: flags open purchase orders whose expected delivery date is earlier than today.\n- Supplier: flags suppliers that are suspended, not qualified or still under evaluation.\n- Import exposure: calculates source-country HHI for the latest loaded period per HS code.\n\nThese rules do not predict future disruption. ML forecasting and probability estimates are intentionally not included in this MVP.")
