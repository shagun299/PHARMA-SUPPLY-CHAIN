from __future__ import annotations
from datetime import date,timedelta
import pandas as pd
import streamlit as st
from src.db import query_df,transaction,log_activity
from src.logic import ValidationError,allocate_material_batch,issue_from_batch,read_supplier_document,save_supplier_document,set_batch_quality_status
from src.ui import page_header
page_header("Batch & quality traceability","Manage lots, quality disposition, expiry, retest, CoA documents and recall history.")
materials=query_df("SELECT id,material_code,name,unit FROM apis ORDER BY name")
suppliers=query_df("SELECT id,supplier_code,name FROM suppliers ORDER BY name")
warehouses=query_df("SELECT id,code,name FROM warehouses WHERE is_active=1 ORDER BY is_default DESC,name")
po_lines=query_df("""SELECT i.id AS item_id,p.po_number,p.supplier_id,i.api_id,a.material_code,i.received_qty,
 COALESCE((SELECT SUM(b.received_qty) FROM material_batches b WHERE b.po_item_id=i.id),0) AS allocated
 FROM purchase_order_items i JOIN purchase_orders p ON p.id=i.purchase_order_id JOIN apis a ON a.id=i.api_id WHERE i.received_qty>0""")
batches=query_df("""SELECT b.*,a.material_code,a.name AS material,a.unit,s.name AS supplier,w.name AS warehouse,p.po_number
 FROM material_batches b JOIN apis a ON a.id=b.api_id JOIN suppliers s ON s.id=b.supplier_id JOIN warehouses w ON w.id=b.warehouse_id
 LEFT JOIN purchase_order_items i ON i.id=b.po_item_id LEFT JOIN purchase_orders p ON p.id=i.purchase_order_id ORDER BY b.expiry_date""")
c1,c2,c3,c4=st.columns(4);c1.metric("Tracked batches",len(batches));c2.metric("Quarantined / held",int(batches.quality_status.isin(["Quarantined","On Hold","Rejected"]).sum()) if not batches.empty else 0)
if not batches.empty:
 ex=pd.to_datetime(batches.expiry_date,errors="coerce").dt.date;rt=pd.to_datetime(batches.retest_date,errors="coerce").dt.date
 c3.metric("Expiring in 90 days",int(((ex>=date.today())&(ex<=date.today()+timedelta(days=90))).sum()));c4.metric("Retest due in 30 days",int((rt<=date.today()+timedelta(days=30)).sum()))
else:c3.metric("Expiring in 90 days",0);c4.metric("Retest due in 30 days",0)
with st.expander("＋ Add warehouse / storage location"):
 with st.form("warehouse_form",clear_on_submit=True):
  a,b,c=st.columns(3);code=a.text_input("Location code *");name=b.text_input("Location name *");city=c.text_input("City")
  if st.form_submit_button("Save warehouse"):
   if not code.strip() or not name.strip():st.error("Location code and name are required.")
   else:
    try:
     with transaction() as conn:
      cur=conn.execute("INSERT INTO warehouses(code,name,city) VALUES(?,?,?)",(code.strip().upper(),name.strip(),city.strip()))
      log_activity(conn,"Created","Warehouse",int(cur.lastrowid),f"Created warehouse {name.strip()}.")
     st.success("Warehouse created.");st.rerun()
    except Exception as exc:st.error(f"Could not create warehouse: {exc}")
with st.expander("＋ Allocate received stock to a batch",expanded=batches.empty):
 st.info("This allocates stock already posted in inventory or a PO receipt. It does not add stock a second time. New batches start in Quarantined status.")
 if materials.empty or suppliers.empty or warehouses.empty:st.warning("Add a material, supplier and warehouse first.")
 else:
  mo={f"{r.material_code} · {r.name}":int(r.id) for r in materials.itertuples()};so={f"{r.supplier_code} · {r.name}":int(r.id) for r in suppliers.itertuples()};wo={f"{r.code} · {r.name}":int(r.id) for r in warehouses.itertuples()}
  po={"No PO link":None}
  for r in po_lines.itertuples():
   if float(r.received_qty)>float(r.allocated):po[f"{r.po_number} · {r.material_code} · unallocated {float(r.received_qty-r.allocated):g}"]=int(r.item_id)
  with st.form("batch_create_form",clear_on_submit=True):
   a,b,c=st.columns(3);ml=a.selectbox("Material",list(mo));sl=b.selectbox("Supplier",list(so));wl=c.selectbox("Warehouse",list(wo));pol=st.selectbox("Link to received PO line (optional)",list(po))
   d,e,f=st.columns(3);batchno=d.text_input("Batch / lot number *");qty=e.number_input("Quantity allocated",min_value=0.0,value=0.0);coa=f.text_input("CoA reference")
   g,h,i=st.columns(3);mfg=g.date_input("Manufacture date",value=date.today());expiry=h.date_input("Expiry date",value=date.today()+timedelta(days=365));has_retest=i.checkbox("Retest date applies")
   retest=st.date_input("Retest date",value=date.today()+timedelta(days=180),disabled=not has_retest);notes=st.text_area("Batch notes")
   if st.form_submit_button("Create quarantined batch",type="primary"):
    try:
     bid=allocate_material_batch(mo[ml],so[sl],wo[wl],batchno,qty,mfg.isoformat(),expiry.isoformat(),retest.isoformat() if has_retest else None,po[pol],coa,notes)
     st.success(f"Batch created in quarantine. ID: {bid}");st.rerun()
    except ValidationError as exc:st.error(str(exc))
    except Exception as exc:st.error(f"Could not create batch: {exc}")
st.markdown("### Batch register")
if batches.empty:st.info("No batch records yet. Post a receipt, then allocate received stock to a batch.")
else:
 statuses=st.multiselect("Quality status",["Quarantined","Released","Rejected","On Hold"],default=["Quarantined","Released","On Hold"]);view=batches[batches.quality_status.isin(statuses)] if statuses else batches
 st.dataframe(view[["batch_number","material_code","material","supplier","warehouse","received_qty","current_qty","unit","manufacture_date","expiry_date","retest_date","quality_status","po_number"]],use_container_width=True,hide_index=True)
 st.download_button("Export batch register",view.to_csv(index=False).encode("utf-8"),"api_sentinel_batch_register.csv","text/csv")
labels={f"{r.batch_number} · {r.material_code} · {r.quality_status} · {float(r.current_qty):g}":int(r.id) for r in batches.itertuples()} if not batches.empty else {}
if labels:
 st.markdown("### Quality disposition");chosen=st.selectbox("Select batch",list(labels),key="qa_batch");bid=labels[chosen];current=batches.loc[batches.id==bid].iloc[0]
 if current.quality_status=="Rejected":st.warning("Rejected batches are locked. Follow an authorised disposition process.")
 else:
  with st.form("qa_form"):
   q1,q2=st.columns(2);status=q1.selectbox("New status",["Quarantined","Released","Rejected","On Hold"],index=["Quarantined","Released","Rejected","On Hold"].index(str(current.quality_status)));ref=q2.text_input("QA reference");reason=st.text_area("Disposition reason")
   if st.form_submit_button("Save disposition",type="primary"):
    try:set_batch_quality_status(bid,status,reason,ref);st.success("Status saved and inventory quarantine synchronised.");st.rerun()
    except ValidationError as exc:st.error(str(exc))
    except Exception as exc:st.error(f"Could not save status: {exc}")
 released=batches[(batches.quality_status=="Released")&(batches.current_qty.astype(float)>0)]
 if not released.empty:
  rl={f"{r.batch_number} · {r.material_code} · {float(r.current_qty):g} {r.unit}":int(r.id) for r in released.itertuples()}
  with st.form("batch_issue_form"):
   batch=st.selectbox("Released batch",list(rl));q=st.number_input("Issue quantity",min_value=0.0,value=0.0);ref=st.text_input("Issue reference");notes=st.text_input("Issue notes")
   if st.form_submit_button("Issue from batch",type="primary"):
    try:issue_from_batch(rl[batch],q,ref,notes);st.success("Batch and aggregate inventory updated.");st.rerun()
    except ValidationError as exc:st.error(str(exc))
    except Exception as exc:st.error(f"Could not issue: {exc}")
 st.markdown("### Batch genealogy and recall")
 trace_label=st.selectbox("Batch to trace",list(labels),key="trace_batch");trace_id=labels[trace_label]
 trace=query_df("""SELECT b.batch_number,b.received_date,b.manufacture_date,b.expiry_date,b.retest_date,b.received_qty,b.current_qty,b.quality_status,b.coa_reference,
 a.material_code,a.name AS material,s.supplier_code,s.name AS supplier,w.code AS warehouse_code,w.name AS warehouse,p.po_number
 FROM material_batches b JOIN apis a ON a.id=b.api_id JOIN suppliers s ON s.id=b.supplier_id JOIN warehouses w ON w.id=b.warehouse_id
 LEFT JOIN purchase_order_items i ON i.id=b.po_item_id LEFT JOIN purchase_orders p ON p.id=i.purchase_order_id WHERE b.id=?""",(trace_id,))
 moves=query_df("SELECT action,quantity,from_status,to_status,reference,notes,created_at FROM batch_movements WHERE batch_id=? ORDER BY id DESC",(trace_id,))
 st.dataframe(trace,use_container_width=True,hide_index=True);st.dataframe(moves,use_container_width=True,hide_index=True)
 if st.button("Place batch on quality hold",key="recall_hold"):
  try:set_batch_quality_status(trace_id,"On Hold","Recall / investigation hold initiated","RECALL-HOLD");st.success("Batch moved to hold and quarantine.");st.rerun()
  except ValidationError as exc:st.error(str(exc))
  except Exception as exc:st.error(f"Could not place hold: {exc}")
 st.download_button("Download batch trace CSV",trace.to_csv(index=False).encode("utf-8"),"api_sentinel_batch_trace.csv","text/csv")
st.markdown("### Expiry and retest alerts")
if batches.empty:st.caption("Alerts populate once batches are registered.")
else:
 ex=pd.to_datetime(batches.expiry_date,errors="coerce");rt=pd.to_datetime(batches.retest_date,errors="coerce")
 mask=(ex.dt.date<date.today())|((ex.dt.date>=date.today())&(ex.dt.date<=date.today()+timedelta(days=90)))|(rt.notna()&(rt.dt.date<=date.today()+timedelta(days=30)))
 due=batches.loc[mask,["batch_number","material_code","material","current_qty","unit","expiry_date","retest_date","quality_status","supplier"]]
 if due.empty:st.success("No expiry or retest alerts in the configured horizon.")
 else:st.dataframe(due,use_container_width=True,hide_index=True)
st.markdown("### Supplier / batch document vault")
if suppliers.empty:st.info("Register a supplier before uploading documents.")
else:
 so={f"{r.supplier_code} · {r.name}":int(r.id) for r in suppliers.itertuples()};bo={"Supplier-level document":None}
 for r in batches.itertuples():bo[f"{r.batch_number} · {r.material_code}"]=int(r.id)
 with st.expander("＋ Upload CoA, GMP certificate, licence or audit report"):
  with st.form("doc_upload_form",clear_on_submit=True):
   s=st.selectbox("Supplier",list(so));b=st.selectbox("Link batch (optional)",list(bo));typ=st.selectbox("Document type",["Certificate of Analysis (CoA)","GMP Certificate","Manufacturing Licence","GDP Certificate","Audit Report","Other"])
   num=st.text_input("Document number");x,y=st.columns(2);issued=x.date_input("Issue date",value=date.today());expires=y.date_input("Expiry date (optional)",value=date.today()+timedelta(days=365))
   file=st.file_uploader("File (PDF/image/CSV/XLSX/DOCX; max 10 MB)",type=["pdf","png","jpg","jpeg","csv","xlsx","docx"]);notes=st.text_area("Document notes")
   if st.form_submit_button("Save document",type="primary"):
    if file is None:st.error("Choose a document first.")
    else:
     try:did=save_supplier_document(so[s],typ,file.name,file.type or "application/octet-stream",file.getvalue(),num,issued.isoformat(),expires.isoformat(),bo[b],notes);st.success(f"Document saved. ID: {did}");st.rerun()
     except ValidationError as exc:st.error(str(exc))
     except Exception as exc:st.error(f"Could not save document: {exc}")
docs=query_df("""SELECT d.id,d.document_type,d.document_number,d.issued_on,d.expires_on,d.filename,s.supplier_code,s.name AS supplier,b.batch_number
 FROM supplier_documents d JOIN suppliers s ON s.id=d.supplier_id LEFT JOIN material_batches b ON b.id=d.batch_id ORDER BY d.id DESC""")
if docs.empty:st.caption("No documents uploaded yet.")
else:
 st.dataframe(docs.drop(columns=["id"]),use_container_width=True,hide_index=True)
 opts={f"#{int(r.id)} · {r.document_type} · {r.filename}":int(r.id) for r in docs.itertuples()};selected=st.selectbox("Download stored document",list(opts))
 try:
  meta,payload=read_supplier_document(opts[selected]);st.download_button("Download selected document",payload,meta["filename"],meta["content_type"],key="download_doc")
 except ValidationError as exc:st.error(str(exc))
