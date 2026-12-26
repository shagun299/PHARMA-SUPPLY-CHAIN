from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.db import log_activity, query_df, transaction
from src.logic import ValidationError, import_concentration
from src.ui import format_inr, page_header, show_demo_note

page_header("Import intelligence", "Explore API-related trade records, source-country concentration and import trends.")
show_demo_note()
all_data = query_df("SELECT * FROM import_statistics ORDER BY period DESC,country")

TEMPLATE = "period,hs_code,product_description,country,import_value_inr,import_quantity,quantity_unit,data_source,is_simulated\n2025-01,29419090,Example classification,India,1000000,1000,kg,User uploaded,0\n"
st.download_button("Download CSV template", TEMPLATE.encode("utf-8"), "api_import_template.csv", "text/csv")

with st.expander("Upload trade statistics CSV", expanded=all_data.empty):
    st.markdown("Required columns: period, hs_code, product_description, country, import_value_inr, import_quantity, quantity_unit. Optional: data_source, is_simulated.")
    file = st.file_uploader("Choose CSV file", type=["csv"], key="trade_csv")
    if file is not None:
        try:
            uploaded = pd.read_csv(file, dtype={"hs_code": "string"})
            required = ["period","hs_code","product_description","country","import_value_inr","import_quantity","quantity_unit"]
            missing = [c for c in required if c not in uploaded.columns]
            if missing:
                st.error("Missing required columns: " + ", ".join(missing))
            else:
                uploaded = uploaded.copy()
                uploaded["period"] = uploaded["period"].astype(str).str.strip()
                valid_period = uploaded["period"].str.match(r"^\d{4}-(0[1-9]|1[0-2])$")
                uploaded["import_value_inr"] = pd.to_numeric(uploaded["import_value_inr"], errors="coerce")
                uploaded["import_quantity"] = pd.to_numeric(uploaded["import_quantity"], errors="coerce")
                if not valid_period.all() or uploaded[["import_value_inr","import_quantity"]].isna().any().any():
                    st.error("Check that periods use YYYY-MM and value/quantity columns contain numeric values.")
                elif not uploaded[["import_value_inr","import_quantity"]].apply(lambda col: col.map(lambda value: pd.notna(value) and float(value) >= 0 and float(value) < float('inf'))).all().all():
                    st.error("Import value and quantity must be finite, non-negative numbers.")
                elif uploaded[["hs_code","product_description","country","quantity_unit"]].fillna("").astype(str).apply(lambda col: col.str.strip().eq("")).any().any():
                    st.error("HS code, description, country and quantity unit cannot be blank.")
                else:
                    uploaded["data_source"] = uploaded.get("data_source", pd.Series(["User uploaded"]*len(uploaded))).fillna("User uploaded").astype(str)
                    uploaded["is_simulated"] = pd.to_numeric(uploaded.get("is_simulated", pd.Series([0]*len(uploaded))), errors="coerce").fillna(0)
                    if not uploaded["is_simulated"].isin([0,1]).all():
                        st.error("is_simulated must contain only 0 or 1.")
                        st.stop()
                    uploaded["is_simulated"] = uploaded["is_simulated"].astype(int)
                    st.dataframe(uploaded.head(10), use_container_width=True, hide_index=True)
                    if st.button("Import validated rows", type="primary"):
                        records = uploaded[required + ["data_source","is_simulated"]].fillna("").to_dict("records")
                        with transaction() as conn:
                            for row in records:
                                conn.execute("""INSERT INTO import_statistics(period,hs_code,product_description,country,import_value_inr,import_quantity,quantity_unit,data_source,is_simulated)
                                    VALUES(?,?,?,?,?,?,?,?,?)
                                    ON CONFLICT(period,hs_code,country,data_source) DO UPDATE SET
                                    product_description=excluded.product_description,import_value_inr=excluded.import_value_inr,
                                    import_quantity=excluded.import_quantity,quantity_unit=excluded.quantity_unit,is_simulated=excluded.is_simulated""",
                                    (row["period"],str(row["hs_code"]),str(row["product_description"]),str(row["country"]),float(row["import_value_inr"]),float(row["import_quantity"]),str(row["quantity_unit"]),str(row["data_source"]),int(row["is_simulated"])))
                            log_activity(conn,"Imported","Trade statistics",None,f"Imported or updated {len(records)} trade-statistic rows.")
                        st.success(f"Imported {len(records)} rows.")
                        st.rerun()
        except Exception as exc:
            st.error(f"Could not read the CSV: {exc}")

if all_data.empty:
    st.info("No trade data available yet. The CSV upload panel above is open and ready for your file.")
else:
    hs_list = sorted(all_data.hs_code.astype(str).unique().tolist())
    selected_hs = st.selectbox("HS code", hs_list)
    filtered = all_data[all_data.hs_code.astype(str) == selected_hs].copy()
    periods = sorted(filtered.period.astype(str).unique().tolist())
    selected_period = st.selectbox("Reporting period", periods, index=len(periods)-1)
    period_df = filtered[filtered.period.astype(str) == selected_period]
    concentration = import_concentration(period_df)
    total_value = float(period_df.import_value_inr.sum())
    hhi = float(concentration.hhi.iloc[0]) if not concentration.empty else 0
    c1,c2,c3 = st.columns(3)
    c1.metric("Import value", format_inr(total_value))
    c2.metric("Source countries", int(period_df.country.nunique()))
    c3.metric("HHI concentration", f"{hhi:,.0f}", help="HHI uses a 0–10,000 scale calculated from the selected period's import-value shares.")
    left,right = st.columns([1.1,1])
    with left:
        fig = px.bar(concentration, x="country", y="share_pct", color="share_pct", color_continuous_scale=["#a9d8cc","#176b5b"], title=f"Country share · {selected_period}")
        fig.update_layout(height=340,margin=dict(l=10,r=10,t=50,b=10),paper_bgcolor="white",plot_bgcolor="white",coloraxis_showscale=False,xaxis_title=None,yaxis_title="Share (%)")
        st.plotly_chart(fig,use_container_width=True)
    with right:
        trend = filtered.groupby("period",as_index=False)["import_value_inr"].sum().sort_values("period")
        fig = px.line(trend,x="period",y="import_value_inr",markers=True,title="Import value trend")
        fig.update_traces(line_color="#176b5b")
        fig.update_layout(height=340,margin=dict(l=10,r=10,t=50,b=10),paper_bgcolor="white",plot_bgcolor="white",xaxis_title=None,yaxis_title="Import value (₹)")
        st.plotly_chart(fig,use_container_width=True)
    st.markdown("### Country-level records")
    st.dataframe(concentration[["country","import_value_inr","share_pct","hhi"]],use_container_width=True,hide_index=True)
    sources = ", ".join(sorted(filtered.data_source.astype(str).unique()))
    demo_flag = bool(filtered.is_simulated.astype(int).any())
    st.caption(f"Sources: {sources}. Simulated records present in selection: {'Yes' if demo_flag else 'No'}.")
    st.download_button("Export filtered trade data", filtered.to_csv(index=False).encode("utf-8"), "api_sentinel_import_data.csv", "text/csv")
