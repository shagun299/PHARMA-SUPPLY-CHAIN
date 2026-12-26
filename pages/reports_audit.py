from __future__ import annotations
from datetime import date
from io import BytesIO
from zipfile import ZIP_DEFLATED,ZipFile
import streamlit as st
from src.db import query_df
from src.ui import page_header
page_header("Reports & audit trail","Export operational registers and review application activity.")
activity=query_df("SELECT created_at,action,entity_type,entity_id,description FROM activity_logs ORDER BY id DESC LIMIT 2000")
inventory=query_df("""SELECT a.material_code,a.name AS material,a.unit,COALESCE(i.on_hand,0) AS on_hand,COALESCE(i.reserved,0) AS reserved,COALESCE(i.quarantined,0) AS quarantined,
 COALESCE(i.on_hand,0)-COALESCE(i.reserved,0)-COALESCE(i.quarantined,0) AS available FROM apis a LEFT JOIN inventory i ON i.api_id=a.id ORDER BY a.name""")
orders=query_df("""SELECT p.po_number,p.order_date,p.expected_delivery_date,p.completed_at,p.status,s.supplier_code,s.name AS supplier,
 a.material_code,a.name AS material,i.ordered_qty,i.received_qty,i.unit_price,i.unit FROM purchase_orders p JOIN suppliers s ON s.id=p.supplier_id
 JOIN purchase_order_items i ON i.purchase_order_id=p.id JOIN apis a ON a.id=i.api_id ORDER BY p.id DESC""")
batches=query_df("""SELECT b.batch_number,a.material_code,a.name AS material,s.supplier_code,s.name AS supplier,w.code AS warehouse,
 b.received_qty,b.current_qty,a.unit,b.manufacture_date,b.expiry_date,b.retest_date,b.quality_status,b.coa_reference
 FROM material_batches b JOIN apis a ON a.id=b.api_id JOIN suppliers s ON s.id=b.supplier_id JOIN warehouses w ON w.id=b.warehouse_id ORDER BY b.id DESC""")
docs=query_df("""SELECT d.document_type,d.document_number,d.issued_on,d.expires_on,d.filename,s.supplier_code,s.name AS supplier,b.batch_number
 FROM supplier_documents d JOIN suppliers s ON s.id=d.supplier_id LEFT JOIN material_batches b ON b.id=d.batch_id ORDER BY d.id DESC""")
c1,c2,c3,c4=st.columns(4);c1.metric("Audit events",len(activity));c2.metric("Inventory lines",len(inventory));c3.metric("Batch records",len(batches));c4.metric("PO lines",len(orders))
st.markdown("### Audit trail")
if activity.empty:st.info("No activity recorded yet.")
else:
 entities=st.multiselect("Filter entity type",sorted(activity.entity_type.dropna().unique().tolist()));view=activity[activity.entity_type.isin(entities)] if entities else activity
 st.dataframe(view,use_container_width=True,hide_index=True)
 st.download_button("Export audit CSV",view.to_csv(index=False).encode("utf-8"),"api_sentinel_audit.csv","text/csv")
reports={"inventory.csv":inventory,"purchase_orders.csv":orders,"batch_register.csv":batches,"supplier_documents.csv":docs}
st.markdown("### Operational exports")
for filename,frame in reports.items():st.download_button(f"Download {filename}",frame.to_csv(index=False).encode("utf-8"),filename,"text/csv",key=f"download_{filename}")
bundle=BytesIO()
with ZipFile(bundle,"w",compression=ZIP_DEFLATED) as archive:
 archive.writestr("audit_trail.csv",activity.to_csv(index=False))
 for filename,frame in reports.items():archive.writestr(filename,frame.to_csv(index=False))
st.download_button("Download complete report bundle (.zip)",bundle.getvalue(),f"api_sentinel_reports_{date.today().isoformat()}.zip","application/zip",type="primary")
st.markdown("### Compliance and access readiness")
st.info("This MVP records activity, but authenticated identities, digital signatures, tamper-evident logs and validated electronic records are not enabled. Configure authentication, persistence, backups and quality-system validation before regulated company records.")
