from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from src.db import log_activity, query_df, transaction
from src.logic import ValidationError, create_purchase_order_multi, receive_purchase_order_item
from src.ui import format_inr, page_button, page_header

page_header("Purchase orders", "Create orders, monitor expected delivery and post receipts into inventory.")
suppliers = query_df("SELECT id,supplier_code,name,qualification_status FROM suppliers ORDER BY name")
apis = query_df("SELECT id,material_code,name,unit FROM apis ORDER BY name")

if suppliers.empty or apis.empty:
    st.info("Complete the missing setup step before creating a purchase order.")
    setup_cols = st.columns(2)
    if apis.empty:
        with setup_cols[0]:
            page_button("＋ Add a material", "pages/api_intelligence.py", "po_add_material", primary=True)
    if suppliers.empty:
        with setup_cols[1 if apis.empty else 0]:
            page_button("＋ Register a supplier", "pages/suppliers.py", "po_add_supplier", primary=True)
else:
    approved_suppliers=suppliers[suppliers.qualification_status=="Approved"]
    if approved_suppliers.empty:
        st.warning("No supplier is marked Approved. Complete qualification through the authorised quality process before procurement.")
        page_button("Review suppliers","pages/suppliers.py","po_review_suppliers",primary=True)
    else:
        supplier_labels={f"{r.supplier_code} · {r.name}":int(r.id) for r in approved_suppliers.itertuples()}
        api_labels={f"{r.material_code} · {r.name}":int(r.id) for r in apis.itertuples()}
        existing_po_count=int(query_df("SELECT COUNT(*) AS count FROM purchase_orders").iloc[0]["count"])
        with st.expander("＋ Create purchase order",expanded=existing_po_count==0):
            line_count=st.selectbox("Number of material lines",[1,2,3,4,5],key="po_material_line_count")
            with st.form("create_po_form",clear_on_submit=True):
                a,b=st.columns(2);po_number=a.text_input("PO number *",placeholder="PO-2027-0001");supplier_label=b.selectbox("Approved supplier",list(supplier_labels))
                c,d=st.columns(2);order_date=c.date_input("Order date",value=date.today());expected_date=d.date_input("Expected delivery",value=date.today()+timedelta(days=21))
                items=[]
                for idx in range(line_count):
                    st.markdown(f"**Material line {idx+1}**")
                    x,y,z=st.columns(3);api_label=x.selectbox("Material",list(api_labels),key=f"po_api_{idx}")
                    qty=y.number_input("Quantity",min_value=0.0,value=0.0,step=10.0,key=f"po_qty_{idx}")
                    price=z.number_input("Unit price (₹)",min_value=0.0,value=0.0,step=10.0,key=f"po_price_{idx}")
                    items.append({"api_id":api_labels[api_label],"quantity":qty,"unit_price":price})
                notes=st.text_area("Notes")
                if st.form_submit_button("Create multi-line purchase order",type="primary"):
                    try:
                        create_purchase_order_multi(po_number,supplier_labels[supplier_label],order_date.isoformat(),expected_date.isoformat(),items,notes)
                        st.success(f"Purchase order created with {len(items)} material line(s).");st.rerun()
                    except ValidationError as exc:st.error(str(exc))
                    except Exception as exc:st.error(f"Could not create purchase order: {exc}")

po_df = query_df("""SELECT p.id,p.po_number,p.order_date,p.expected_delivery_date,p.status,p.notes,
    s.name AS supplier,s.qualification_status AS supplier_status,
    i.id AS item_id,a.material_code,a.name AS material,a.unit,i.ordered_qty,i.received_qty,i.unit_price,
    (i.ordered_qty-i.received_qty) AS open_qty
    FROM purchase_orders p JOIN suppliers s ON s.id=p.supplier_id
    JOIN purchase_order_items i ON i.purchase_order_id=p.id JOIN apis a ON a.id=i.api_id
    ORDER BY p.id DESC""")

st.markdown("### Purchase order register")
if po_df.empty:
    st.info("No purchase orders yet.")
else:
    filters = st.multiselect("Filter by status", ["Pending","Confirmed","Partially Received","Completed","Cancelled"])
    visible = po_df[po_df.status.isin(filters)] if filters else po_df
    st.dataframe(visible[["po_number","supplier","supplier_status","material","ordered_qty","received_qty","open_qty","unit","order_date","expected_delivery_date","status"]], use_container_width=True, hide_index=True)
    st.download_button("Export purchase orders", visible.to_csv(index=False).encode("utf-8"), "api_sentinel_purchase_orders.csv", "text/csv")
    active = po_df[~po_df.status.isin(["Completed","Cancelled"])]
    if not active.empty:
        st.markdown("### Update an order")
        action_labels = {f"{r.po_number} · {r.material} · {r.status}": r for r in active.itertuples()}
        chosen = st.selectbox("Select order", list(action_labels))
        order = action_labels[chosen]
        if order.status == "Pending":
            if st.button("Confirm selected order", type="primary"):
                with transaction() as conn:
                    conn.execute("UPDATE purchase_orders SET status='Confirmed',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='Pending'", (int(order.id),))
                    log_activity(conn,"Confirmed","Purchase order",int(order.id),f"Confirmed {order.po_number}.")
                st.success("Purchase order confirmed.")
                st.rerun()
        if order.status in ["Confirmed","Partially Received"]:
            with st.form("receive_po_form"):
                st.caption(f"Open quantity: {float(order.open_qty):,.2f} {order.unit}")
                received = st.number_input("Quantity received now", min_value=0.0, max_value=float(order.open_qty), value=0.0, step=1.0)
                grn = st.text_input("Goods receipt reference", placeholder="GRN-0001")
                receive_submit = st.form_submit_button("Record receipt", type="primary")
                if receive_submit:
                    try:
                        receive_purchase_order_item(int(order.item_id), received, grn)
                        st.success("Receipt posted and inventory updated in one database transaction.")
                        st.rerun()
                    except ValidationError as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        st.error(f"Could not post receipt: {exc}")
        elif order.status == "Pending":
            st.info("Confirm this purchase order before posting a goods receipt.")
        if order.status not in ["Cancelled","Completed"]:
            confirm_cancel = st.checkbox(f"Confirm cancellation of {order.po_number}", key=f"cancel_{order.id}")
            if st.button("Cancel purchase order", disabled=not confirm_cancel):
                with transaction() as conn:
                    conn.execute("UPDATE purchase_orders SET status='Cancelled',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status NOT IN ('Completed','Cancelled')", (int(order.id),))
                    log_activity(conn,"Cancelled","Purchase order",int(order.id),f"Cancelled {order.po_number}.")
                st.warning("Purchase order cancelled. Existing receipts remain in inventory history.")
                st.rerun()
