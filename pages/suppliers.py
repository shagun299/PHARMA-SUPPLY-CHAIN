from __future__ import annotations

import streamlit as st

from src.db import log_activity, query_df, transaction
from src.ui import page_header

page_header("Supplier management", "Maintain supplier profiles, material relationships and qualification visibility.")
api_df = query_df("SELECT id, material_code, name FROM apis ORDER BY name")
api_options = {f"{r.material_code} · {r.name}": int(r.id) for r in api_df.itertuples()}
supplier_setup = query_df("SELECT id FROM suppliers")

with st.expander("＋ Register supplier", expanded=supplier_setup.empty):
    with st.form("add_supplier_form", clear_on_submit=True):
        a,b,c = st.columns(3)
        code = a.text_input("Supplier code *", placeholder="SUP-IN-005")
        name = b.text_input("Supplier name *")
        country = c.text_input("Country *", value="India")
        d,e,f = st.columns(3)
        supplier_type = d.selectbox("Supplier type", ["Manufacturer", "Trader", "Distributor"])
        status = e.selectbox("Qualification status", ["Under Evaluation", "Approved", "Suspended", "Not Qualified"])
        lead = f.number_input("Typical lead time (days)", min_value=0, value=30)
        g,h = st.columns(2)
        contact = g.text_input("Contact person")
        email = h.text_input("Email")
        phone = st.text_input("Phone")
        supplied = st.multiselect("Associated materials", list(api_options))
        notes = st.text_area("Notes")
        submitted = st.form_submit_button("Save supplier", type="primary")
        if submitted:
            if not code.strip() or not name.strip() or not country.strip():
                st.error("Supplier code, name and country are required.")
            else:
                try:
                    with transaction() as conn:
                        cur = conn.execute("""INSERT INTO suppliers(supplier_code,name,supplier_type,country,contact_person,email,phone,qualification_status,typical_lead_time_days,notes)
                            VALUES(?,?,?,?,?,?,?,?,?,?)""", (code.strip().upper(),name.strip(),supplier_type,country.strip(),contact.strip(),email.strip(),phone.strip(),status,int(lead),notes.strip()))
                        sid = int(cur.lastrowid)
                        conn.executemany("INSERT INTO supplier_apis(supplier_id,api_id) VALUES(?,?)", [(sid,api_options[x]) for x in supplied])
                        log_activity(conn,"Created","Supplier",sid,f"Registered supplier {name.strip()}.")
                    st.success("Supplier registered. Qualification status was saved as selected and is not inferred by the system.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not register supplier: {exc}")

suppliers = query_df("""SELECT s.*, GROUP_CONCAT(a.name, ', ') AS materials
    FROM suppliers s LEFT JOIN supplier_apis sa ON sa.supplier_id=s.id LEFT JOIN apis a ON a.id=sa.api_id
    GROUP BY s.id ORDER BY s.name""")
def clear_supplier_filters() -> None:
    st.session_state["supplier_search"] = ""
    st.session_state["supplier_status_filter"] = []

search = st.text_input("Search suppliers", placeholder="Name, code or country", key="supplier_search")
status_filter = st.multiselect("Qualification status", ["Approved", "Under Evaluation", "Suspended", "Not Qualified"], key="supplier_status_filter")
if search:
    suppliers = suppliers[suppliers.apply(lambda r: search.lower() in " ".join(str(x) for x in [r.supplier_code,r.name,r.country]).lower(), axis=1)]
if status_filter:
    suppliers = suppliers[suppliers.qualification_status.isin(status_filter)]
st.markdown("### Supplier register")
if suppliers.empty:
    st.info("No suppliers match the selected filters.")
    st.button("Clear filters", key="clear_supplier_filters", on_click=clear_supplier_filters)
else:
    st.dataframe(suppliers[["supplier_code","name","supplier_type","country","qualification_status","typical_lead_time_days","materials"]], use_container_width=True, hide_index=True)
    labels = {f"{r.supplier_code} · {r.name}": int(r.id) for r in suppliers.itertuples()}
    selected = st.selectbox("Manage supplier", list(labels))
    sid = labels[selected]
    current = suppliers.loc[suppliers.id == sid].iloc[0]
    associated_ids = query_df("SELECT api_id FROM supplier_apis WHERE supplier_id=?", (sid,))["api_id"].astype(int).tolist()
    associated_labels = [label for label, aid in api_options.items() if aid in associated_ids]
    with st.form("edit_supplier_form"):
        a,b,c = st.columns(3)
        edit_name = a.text_input("Supplier name", value=str(current.name))
        edit_country = b.text_input("Country", value=str(current.country))
        edit_type = c.selectbox("Supplier type", ["Manufacturer", "Trader", "Distributor"], index=["Manufacturer", "Trader", "Distributor"].index(str(current.supplier_type)))
        d,e,f = st.columns(3)
        edit_status = d.selectbox("Qualification status", ["Approved", "Under Evaluation", "Suspended", "Not Qualified"], index=["Approved", "Under Evaluation", "Suspended", "Not Qualified"].index(str(current.qualification_status)))
        edit_lead = e.number_input("Typical lead time (days)", min_value=0, value=int(current.typical_lead_time_days))
        edit_contact = f.text_input("Contact person", value=str(current.contact_person or ""))
        g,h = st.columns(2)
        edit_email = g.text_input("Email", value=str(current.email or ""))
        edit_phone = h.text_input("Phone", value=str(current.phone or ""))
        edit_materials = st.multiselect("Associated materials", list(api_options), default=associated_labels)
        edit_notes = st.text_area("Notes", value=str(current.notes or ""))
        save = st.form_submit_button("Save supplier changes", type="primary")
        if save:
            if not edit_name.strip() or not edit_country.strip():
                st.error("Supplier name and country are required.")
            else:
                with transaction() as conn:
                    conn.execute("""UPDATE suppliers SET name=?,country=?,supplier_type=?,qualification_status=?,typical_lead_time_days=?,contact_person=?,email=?,phone=?,notes=?,updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                        (edit_name.strip(),edit_country.strip(),edit_type,edit_status,int(edit_lead),edit_contact.strip(),edit_email.strip(),edit_phone.strip(),edit_notes.strip(),sid))
                    conn.execute("DELETE FROM supplier_apis WHERE supplier_id=?", (sid,))
                    conn.executemany("INSERT INTO supplier_apis(supplier_id,api_id) VALUES(?,?)", [(sid,api_options[x]) for x in edit_materials])
                    log_activity(conn,"Updated","Supplier",sid,f"Updated supplier {edit_name.strip()}.")
                st.success("Supplier updated.")
                st.rerun()
    with st.expander("Remove supplier"):
        st.warning("Suppliers linked to purchase orders cannot be deleted. Consider changing their qualification status instead.")
        confirm = st.checkbox(f"Confirm removal of {current.supplier_code}", key=f"del_supplier_{sid}")
        if st.button("Delete supplier", disabled=not confirm):
            try:
                with transaction() as conn:
                    conn.execute("DELETE FROM suppliers WHERE id=?", (sid,))
                    log_activity(conn,"Deleted","Supplier",sid,f"Deleted supplier {current.supplier_code}.")
                st.success("Supplier deleted.")
                st.rerun()
            except Exception as exc:
                st.error(f"Supplier cannot be deleted because it is referenced by procurement records. Details: {exc}")
