"""Fuel Audit Queue View for FleetSpend Intelligence."""

from datetime import datetime
import pandas as pd
import streamlit as st


def render_audit_queue(audit_df: pd.DataFrame) -> None:
    """Render the interactive transaction auditing queue with multi-filter controls."""
    st.markdown("## 📋 Fuel Audit Exception Queue")
    st.caption(
        "Interactive transaction workbench. Filter by risk tier, primary anomaly signal, "
        "or review status, and select any transaction for evidence inspection."
    )

    # Filter Controls Bar
    f_col1, f_col2, f_col3, f_col4 = st.columns([1.5, 1.2, 1.2, 1.1])

    with f_col1:
        search_query = st.text_input("Search (Txn ID, Vehicle, Station)", placeholder="e.g. TXN-8821, VH-101, Wandsworth")

    with f_col2:
        risk_filter = st.selectbox(
            "Risk Category",
            options=["All Categories", "Critical (80-100)", "High (60-79)", "Medium (30-59)", "Low (0-29)"],
            index=0,
        )

    with f_col3:
        all_anomalies = ["All Anomaly Signals"] + sorted(list(audit_df["primary_anomaly"].unique()))
        anomaly_filter = st.selectbox("Anomaly Signal", options=all_anomalies, index=0)

    with f_col4:
        min_score = st.slider("Min Risk Score", min_value=0, max_value=100, value=0, step=5)

    # Apply Filters
    filtered_df = audit_df.copy()

    if search_query:
        q = search_query.lower()
        filtered_df = filtered_df[
            filtered_df["transaction_id"].str.lower().str.contains(q)
            | filtered_df["vehicle_id"].str.lower().str.contains(q)
            | filtered_df["station_name"].str.lower().str.contains(q)
        ]

    if risk_filter != "All Categories":
        category_prefix = risk_filter.split(" ")[0]
        filtered_df = filtered_df[filtered_df["risk_category"] == category_prefix]

    if anomaly_filter != "All Anomaly Signals":
        filtered_df = filtered_df[filtered_df["primary_anomaly"] == anomaly_filter]

    if min_score > 0:
        filtered_df = filtered_df[filtered_df["risk_score"] >= min_score]

    # Queue Summary Bar
    q_col1, q_col2, q_col3 = st.columns([1.5, 2.5, 1.0])
    with q_col1:
        st.write(f"**Showing {len(filtered_df):,} of {len(audit_df):,} transactions**")
    with q_col2:
        st.write(f"Total Filtered Exposure: **£{filtered_df['estimated_exposure'].sum():,.2f}**")
    with q_col3:
        csv_data = filtered_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Export CSV",
            data=csv_data,
            file_name=f"fleetspend_audit_queue_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True,
        )

    # Prepare Display Table
    table_df = filtered_df[
        [
            "transaction_id",
            "timestamp",
            "vehicle_id",
            "station_name",
            "litres",
            "total_amount",
            "risk_score",
            "risk_category",
            "primary_anomaly",
            "estimated_exposure",
        ]
    ].copy()

    table_df.columns = [
        "Transaction ID",
        "Timestamp",
        "Vehicle ID",
        "Fuel Station",
        "Volume (L)",
        "Amount (£)",
        "Risk Score",
        "Tier",
        "Primary Anomaly",
        "Questionable Exposure (£)",
    ]

    st.dataframe(
        table_df.style.format(
            {
                "Amount (£)": "£{:.2f}",
                "Volume (L)": "{:.1f}L",
                "Risk Score": "{:.0f}",
                "Questionable Exposure (£)": "£{:.2f}",
            }
        ),
        use_container_width=True,
        hide_index=True,
        height=450,
    )

    st.markdown("---")

    # Quick Select & Open in Investigation Workbench
    st.markdown("### 🔎 Quick Investigation Action")
    sel_col1, sel_col2 = st.columns([2.5, 1.0])

    with sel_col1:
        candidate_options = filtered_df["transaction_id"].tolist()
        if not candidate_options:
            st.info("No transactions match current filters.")
            return

        default_idx = 0
        if "TXN-8821" in candidate_options:
            default_idx = candidate_options.index("TXN-8821")

        selected_candidate = st.selectbox(
            "Select a transaction to inspect in detail:",
            options=candidate_options,
            index=default_idx,
            format_func=lambda x: f"{x} - {audit_df.loc[audit_df['transaction_id'] == x, 'vehicle_id'].iloc[0]} @ {audit_df.loc[audit_df['transaction_id'] == x, 'station_name'].iloc[0]} (Risk: {audit_df.loc[audit_df['transaction_id'] == x, 'risk_score'].iloc[0]} pts)",
        )

    with sel_col2:
        st.write("")
        st.write("")
        if st.button("🚀 Investigate Selected Transaction", type="primary", use_container_width=True):
            st.session_state["selected_txn_id"] = selected_candidate
            st.session_state["active_nav"] = "Investigation Detail"
            st.rerun()
