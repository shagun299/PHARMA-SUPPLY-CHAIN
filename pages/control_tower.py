from __future__ import annotations
from datetime import date
import pandas as pd
import streamlit as st
from src.db import query_df
from src.logic import reorder_recommendations
from src.ui import page_header,page_button
page_header("Supply chain control tower","Action centre for shortages, overdue orders, quality holds and supplier documents.")
today=date.today()
overdue=query_df("""SELECT p.po_number,p.expected_delivery_date,p.status,s.name AS supplier FROM purchase_orders p JOIN suppliers s ON s.id=p.supplier_id
 WHERE p.status IN ('Pending','Confirmed','Partially Received') AND p.expected_delivery_date<date('now') ORDER BY p.expected_delivery_date""")
docs=query_df("""SELECT d.document_type,d.filename,d.expires_on,s.name AS supplier FROM supplier_documents d JOIN suppliers s ON s.id=d.supplier_id
 WHERE d.expires_on IS NOT NULL AND d.expires_on<=date('now','+30 day') ORDER BY d.expires_on""")
batches=query_df("""SELECT b.batch_number,b.expiry_date,b.retest_date,b.quality_status,b.current_qty,a.material_code,a.name AS material,a.unit,s.name AS supplier
 FROM material_batches b JOIN apis a ON a.id=b.api_id JOIN suppliers s ON s.id=b.supplier_id
 WHERE b.quality_status IN ('Quarantined','On Hold','Released') AND
 (b.expiry_date<=date('now','+90 day') OR (b.retest_date IS NOT NULL AND b.retest_date<=date('now','+30 day'))) ORDER BY b.expiry_date""")
reorders=reorder_recommendations();low=reorders[reorders.suggested_qty>0] if not reorders.empty else reorders
c1,c2,c3,c4=st.columns(4);c1.metric("Overdue POs",len(overdue));c2.metric("Documents due / expired",len(docs));c3.metric("Batch quality alerts",len(batches));c4.metric("Reorder suggestions",len(low))
alerts=[]
for r in overdue.itertuples():alerts.append({"Priority":"High","Area":"Procurement","Item":r.po_number,"Due":r.expected_delivery_date,"Detail":f"{r.supplier} · {r.status}"})
for r in docs.itertuples():alerts.append({"Priority":"High" if str(r.expires_on)<today.isoformat() else "Medium","Area":"Supplier document","Item":r.filename,"Due":r.expires_on,"Detail":f"{r.document_type} · {r.supplier}"})
for r in batches.itertuples():
 due=min([str(x) for x in [r.expiry_date,r.retest_date] if x]);alerts.append({"Priority":"High" if r.quality_status in ["Quarantined","On Hold"] else "Medium","Area":"Batch quality","Item":r.batch_number,"Due":due,"Detail":f"{r.material_code} · {r.quality_status} · {float(r.current_qty):g} {r.unit}"})
for r in low.itertuples():alerts.append({"Priority":"High" if r.days_cover is not None and r.days_cover<=7 else "Medium","Area":"Inventory","Item":r.material_code,"Due":"Review now","Detail":f"Suggested top-up {r.suggested_qty:g} {r.unit}; {r.basis}"})
st.markdown("### Action queue")
if not alerts:st.success("No actions generated from current data and configured rules.")
else:
 adf=pd.DataFrame(alerts).sort_values(["Priority","Area","Due"]);st.dataframe(adf,use_container_width=True,hide_index=True)
 st.download_button("Export action queue",adf.to_csv(index=False).encode("utf-8"),"api_sentinel_action_queue.csv","text/csv")
a,b,c,d=st.columns(4)
with a:page_button("Batch & quality","pages/batch_quality.py","tower_batch",primary=True)
with b:page_button("Supplier intelligence","pages/supplier_intelligence.py","tower_supplier")
with c:page_button("Purchase orders","pages/purchase_orders.py","tower_po")
with d:page_button("Reports & audit","pages/reports_audit.py","tower_reports")
st.markdown("### Reorder recommendations")
st.caption("Estimate uses issues recorded in the last 90 days and inbound POs. Without issue history it falls back to twice the minimum stock. Review before purchasing.")
if low.empty:st.success("No suggested top-up based on current settings.")
else:st.dataframe(low,use_container_width=True,hide_index=True)
st.markdown("### Evidence-based supply insights")
st.info("These are transparent rules and statistical estimates, not an external AI model or claimed disruption probabilities.")
