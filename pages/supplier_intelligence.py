from __future__ import annotations
from datetime import date,timedelta
import pandas as pd
import streamlit as st
from src.db import query_df
from src.logic import supplier_performance
from src.ui import page_header,page_button
page_header("Supplier intelligence","Compare qualification, delivery performance, material coverage and document expiry.")
suppliers=query_df("SELECT id,supplier_code,name,country,supplier_type,qualification_status,typical_lead_time_days FROM suppliers ORDER BY name")
performance=supplier_performance()
docs=query_df("""SELECT d.id,d.document_type,d.document_number,d.expires_on,d.filename,s.supplier_code,s.name AS supplier FROM supplier_documents d
 JOIN suppliers s ON s.id=d.supplier_id ORDER BY d.expires_on""")
if suppliers.empty:st.info("No supplier records.");page_button("Register supplier","pages/suppliers.py","supplier_register",primary=True)
else:
 today=date.today();expiry=pd.to_datetime(docs.expires_on,errors="coerce").dt.date if not docs.empty else pd.Series(dtype="object")
 c1,c2,c3,c4=st.columns(4);c1.metric("Suppliers",len(suppliers));c2.metric("Approved",int((suppliers.qualification_status=="Approved").sum()))
 c3.metric("Expired documents",int((expiry<today).sum()) if not docs.empty else 0);c4.metric("Due in 30 days",int(((expiry>=today)&(expiry<=today+timedelta(days=30))).sum()) if not docs.empty else 0)
 st.markdown("### Delivery scorecard");st.caption("On-time metrics use only completed POs with actual completion timestamps; missing history is not guessed.")
 st.dataframe(performance,use_container_width=True,hide_index=True)
 st.download_button("Export supplier scorecard",performance.to_csv(index=False).encode("utf-8"),"api_sentinel_supplier_scorecard.csv","text/csv")
 coverage=query_df("""SELECT s.supplier_code,s.name AS supplier,s.country,s.qualification_status,
 GROUP_CONCAT(a.material_code || ' · ' || a.name, ', ') AS associated_materials FROM suppliers s
 LEFT JOIN supplier_apis sa ON sa.supplier_id=s.id LEFT JOIN apis a ON a.id=sa.api_id GROUP BY s.id ORDER BY s.name""")
 st.markdown("### Supplier material coverage");st.dataframe(coverage,use_container_width=True,hide_index=True)
 st.markdown("### Supplier document health")
 if docs.empty:st.info("No documents uploaded yet. Add certificates and batch CoAs in Batch & Quality.")
 else:
  view=docs.copy();view["health"]=["Expired" if x and x<today else ("Due soon" if x and x<=today+timedelta(days=30) else "Current / no expiry") for x in expiry]
  st.dataframe(view.drop(columns=["id"]),use_container_width=True,hide_index=True)
 st.caption("Performance is descriptive; it does not automatically qualify or approve a supplier.")
 page_button("Open batch and document vault","pages/batch_quality.py","supplier_doc_vault")
