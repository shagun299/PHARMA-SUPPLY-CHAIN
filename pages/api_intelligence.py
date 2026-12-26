from __future__ import annotations

import pandas as pd
import streamlit as st

from src.db import log_activity, query_df, transaction
from src.ui import page_header

page_header("API intelligence", "Maintain the material master used across supplier, inventory and procurement workflows.")

materials = query_df("SELECT * FROM apis ORDER BY name")
with st.expander("＋ Add API / material", expanded=materials.empty):
    with st.form("add_api_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        code = c1.text_input("Material code *", placeholder="API-MET-001")
        name = c2.text_input("Material name *", placeholder="Metformin Hydrochloride")
        category = c3.selectbox("Category", ["API", "Intermediate", "Excipient", "Packaging", "Other"])
        c4, c5, c6 = st.columns(3)
        hs = c4.text_input("HS code", placeholder="29252990")
        unit = c5.selectbox("Unit", ["kg", "g", "mg", "L", "ml", "packs", "units"])
        criticality = c6.selectbox("Criticality", ["Low", "Medium", "High", "Critical"], index=1)
        storage = st.text_input("Storage requirements", placeholder="As per approved material specification")
        minimum = st.number_input("Minimum stock", min_value=0.0, step=10.0)
        submitted = st.form_submit_button("Save material", type="primary")
        if submitted:
            if not code.strip() or not name.strip():
                st.error("Material code and name are required.")
            else:
                try:
                    with transaction() as conn:
                        cur = conn.execute("""INSERT INTO apis(material_code,name,category,hs_code,unit,storage_requirements,criticality,minimum_stock)
                            VALUES(?,?,?,?,?,?,?,?)""", (code.strip().upper(), name.strip(), category, hs.strip(), unit, storage.strip(), criticality, minimum))
                        log_activity(conn, "Created", "API/material", int(cur.lastrowid), f"Added material {name.strip()}.")
                    st.success("Material added successfully.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not save material: {exc}")

st.markdown("### Material register")
def clear_material_search() -> None:
    st.session_state["api_material_search"] = ""

search = st.text_input("Search materials", placeholder="Search by name, code or HS code", key="api_material_search")
if search:
    materials = query_df("SELECT * FROM apis WHERE name LIKE ? OR material_code LIKE ? OR hs_code LIKE ? ORDER BY name", (f"%{search}%", f"%{search}%", f"%{search}%"))
if materials.empty:
    if search:
        st.info("No materials match this search.")
        st.button("Clear search", key="clear_api_material_search", on_click=clear_material_search)
    else:
        st.info("No materials yet. The Add API / material form above is ready for your first entry.")
else:
    st.dataframe(materials[["material_code","name","category","hs_code","unit","criticality","minimum_stock"]], use_container_width=True, hide_index=True)
    st.markdown("### Edit or remove a material")
    options = {f"{row.material_code} · {row.name}": int(row.id) for row in materials.itertuples()}
    selected_label = st.selectbox("Select material", list(options))
    selected_id = options[selected_label]
    current = materials.loc[materials.id == selected_id].iloc[0]
    with st.form("edit_api_form"):
        a,b,c = st.columns(3)
        edit_name = a.text_input("Name", value=str(current.name))
        edit_category = b.selectbox("Category", ["API", "Intermediate", "Excipient", "Packaging", "Other"], index=["API", "Intermediate", "Excipient", "Packaging", "Other"].index(str(current.category)))
        edit_hs = c.text_input("HS code", value=str(current.hs_code or ""))
        d,e,f = st.columns(3)
        edit_unit = d.selectbox("Unit", ["kg", "g", "mg", "L", "ml", "packs", "units"], index=["kg", "g", "mg", "L", "ml", "packs", "units"].index(str(current.unit)))
        edit_criticality = e.selectbox("Criticality", ["Low", "Medium", "High", "Critical"], index=["Low", "Medium", "High", "Critical"].index(str(current.criticality)))
        edit_minimum = f.number_input("Minimum stock", min_value=0.0, value=float(current.minimum_stock), step=10.0)
        edit_storage = st.text_input("Storage requirements", value=str(current.storage_requirements or ""))
        save = st.form_submit_button("Save changes", type="primary")
        if save:
            if not edit_name.strip():
                st.error("Material name is required.")
            else:
                with transaction() as conn:
                    conn.execute("""UPDATE apis SET name=?,category=?,hs_code=?,unit=?,criticality=?,minimum_stock=?,storage_requirements=?,updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                        (edit_name.strip(),edit_category,edit_hs.strip(),edit_unit,edit_criticality,edit_minimum,edit_storage.strip(),selected_id))
                    log_activity(conn, "Updated", "API/material", selected_id, f"Updated material {edit_name.strip()}.")
                st.success("Material updated.")
                st.rerun()
    with st.expander("Remove selected material"):
        st.warning("Materials referenced by inventory transactions or purchase orders cannot be deleted. Preserve records where possible.")
        confirm = st.checkbox(f"I understand and want to remove {current.material_code}", key=f"del_api_{selected_id}")
        if st.button("Delete material", disabled=not confirm):
            try:
                with transaction() as conn:
                    conn.execute("DELETE FROM apis WHERE id=?", (selected_id,))
                    log_activity(conn, "Deleted", "API/material", selected_id, f"Deleted material {current.material_code}.")
                st.success("Material deleted.")
                st.rerun()
            except Exception as exc:
                st.error(f"Material cannot be deleted because it is used by other records. Details: {exc}")
