from __future__ import annotations

import pandas as pd
import streamlit as st

from src.db import log_activity, query_df, transaction
from src.logic import ValidationError, record_inventory_transaction
from src.ui import page_button, page_header

page_header("Inventory management", "Track physical, reserved and quarantined quantities with a traceable transaction history.")
stock = query_df("""SELECT a.id AS api_id,a.material_code,a.name,a.unit,a.minimum_stock,
    COALESCE(i.on_hand,0) AS on_hand,COALESCE(i.reserved,0) AS reserved,
    COALESCE(i.quarantined,0) AS quarantined,
    COALESCE(i.on_hand,0)-COALESCE(i.reserved,0)-COALESCE(i.quarantined,0) AS available,
    i.updated_at
    FROM apis a LEFT JOIN inventory i ON i.api_id=a.id ORDER BY a.name""")
if not stock.empty:
    total_available = float(stock.available.sum())
    low_count = int((stock.available <= stock.minimum_stock).sum())
    a,b,c = st.columns(3)
    a.metric("Materials with stock", int((stock.on_hand > 0).sum()))
    b.metric("Total available quantity", f"{total_available:,.1f}")
    c.metric("Below minimum", low_count)
st.markdown("### Current stock position")
if stock.empty:
    st.info("Your material register is empty. Add a material first, then return here to record its stock.")
    page_button("＋ Add a material", "pages/api_intelligence.py", "inventory_add_material", primary=True)
else:
    st.dataframe(stock[["material_code","name","unit","on_hand","reserved","quarantined","available","minimum_stock","updated_at"]], use_container_width=True, hide_index=True)
    csv = stock.to_csv(index=False).encode("utf-8")
    st.download_button("Export inventory CSV", csv, "api_sentinel_inventory.csv", "text/csv")

if not stock.empty:
    st.markdown("### Record stock movement")
    labels = {f"{r.material_code} · {r.name}": int(r.api_id) for r in stock.itertuples()}
    with st.form("inventory_transaction_form"):
        c1,c2,c3 = st.columns(3)
        material = c1.selectbox("Material", list(labels))
        movement = c2.selectbox("Transaction type", ["Receipt", "Issue", "Adjustment"])
        quantity = c3.number_input("Quantity", min_value=0.0, value=0.0, step=1.0)
        reference = st.text_input("Reference", placeholder="GRN / issue slip / adjustment reference")
        notes = st.text_input("Notes")
        submit = st.form_submit_button("Record transaction", type="primary")
        if submit:
            if quantity <= 0:
                st.error("Enter a quantity greater than zero.")
            else:
                direction = -1 if movement == "Issue" else 1
                try:
                    record_inventory_transaction(labels[material], movement, quantity, direction, reference, notes)
                    st.success("Inventory transaction recorded successfully.")
                    st.rerun()
                except ValidationError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Could not record transaction: {exc}")

    st.markdown("### Reserved and quarantined quantities")
    selected_label = st.selectbox("Select material to update stock allocation", list(labels), key="allocation_api")
    selected_id = labels[selected_label]
    row = stock.loc[stock.api_id == selected_id].iloc[0]
    with st.form("allocation_form"):
        a,b = st.columns(2)
        reserved = a.number_input("Reserved quantity", min_value=0.0, value=float(row.reserved), step=1.0)
        quarantined = b.number_input("Quarantined quantity", min_value=0.0, value=float(row.quarantined), step=1.0)
        allocation_submit = st.form_submit_button("Save allocation")
        if allocation_submit:
            if reserved + quarantined > float(row.on_hand):
                st.error("Reserved plus quarantined quantity cannot exceed physical stock.")
            else:
                with transaction() as conn:
                    conn.execute("INSERT OR IGNORE INTO inventory(api_id,on_hand,reserved,quarantined) VALUES(?,?,0,0)", (selected_id,0))
                    conn.execute("UPDATE inventory SET reserved=?,quarantined=?,updated_at=CURRENT_TIMESTAMP WHERE api_id=?", (reserved,quarantined,selected_id))
                    log_activity(conn,"Updated","Inventory allocation",selected_id,f"Updated reserved and quarantined quantities for {selected_label}.")
                st.success("Stock allocation updated.")
                st.rerun()

st.markdown("### Transaction history")
history = query_df("""SELECT t.created_at,t.transaction_ref,a.material_code,a.name AS material,
    t.transaction_type,t.quantity,t.direction,t.reference,t.notes
    FROM inventory_transactions t JOIN apis a ON a.id=t.api_id ORDER BY t.id DESC LIMIT 100""")
if history.empty:
    st.caption("No inventory transactions recorded yet.")
else:
    history["signed_quantity"] = history.apply(lambda r: r.quantity * r.direction, axis=1)
    st.dataframe(history[["created_at","transaction_ref","material","transaction_type","signed_quantity","reference","notes"]], use_container_width=True, hide_index=True)
