"""Overview Dashboard View for FleetSpend Intelligence."""

from datetime import datetime
import pandas as pd
import streamlit as st
from components.charts import (
    plot_anomaly_distribution,
    plot_fleet_risk_breakdown,
    plot_spend_and_exposure_trend,
)
from components.styling import render_metric_card


def render_overview(audit_df: pd.DataFrame, vehicles_df: pd.DataFrame) -> None:
    """Render the executive operations overview dashboard."""
    st.markdown("## 📊 Fleet Operations & Fuel Audit Overview")
    st.caption(
        "Continuous automated reconciliation of fuel-card transactions against vehicle telematics, "
        "fuel tank sensor telemetry, and fleet operating policies."
    )

    # Hero Demo Callout Banner
    st.markdown(
        """
        <div class="hero-callout">
            <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                <div>
                    <span style="background-color: #ef4444; color: white; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 0.75rem; text-transform: uppercase;">
                        Featured Anomaly Case
                    </span>
                    <h3 style="margin-top: 0.5rem; margin-bottom: 0.3rem;">🚨 Critical Case Study: TXN-8821 (£122.10 Billed at BP Wandsworth)</h3>
                    <p style="max-width: 900px; margin-bottom: 0.2rem;">
                        <strong>Asset VH-101 (Ford Transit 350, 70L tank)</strong> was billed for <strong>82.0 Litres Diesel</strong>.
                        Telematics confirms vehicle was physically operating in Dagenham (<strong>24.2 km away</strong>) at the exact timestamp,
                        while ultrasonic fuel tank sensors recorded <strong>0.0L volume increase</strong>.
                    </p>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("🔍 Open Investigation Workbench for TXN-8821", type="primary", key="btn_hero_open"):
        st.session_state["selected_txn_id"] = "TXN-8821"
        st.session_state["active_nav"] = "Investigation Detail"
        st.rerun()

    # KPI Metrics Row
    col1, col2, col3, col4, col5 = st.columns(5)

    total_spend = audit_df["total_amount"].sum()
    total_txns = len(audit_df)
    flagged_txns = audit_df.loc[audit_df["requires_investigation"].astype(bool)]
    flagged_count = len(flagged_txns)
    questionable_exposure = audit_df["estimated_exposure"].sum()
    critical_count = len(audit_df[audit_df["risk_category"] == "Critical"])
    high_count = len(audit_df[audit_df["risk_category"] == "High"])

    with col1:
        render_metric_card("Total Fuel Spend", f"£{total_spend:,.2f}", f"{total_txns:,} Transactions")
    with col2:
        render_metric_card(
            "Exceptions Under Review",
            f"{flagged_count:,}",
            f"{flagged_count / max(1, total_txns) * 100:.1f}% Exception Rate",
            delta_color="#ef4444",
        )
    with col3:
        render_metric_card(
            "Questionable Exposure",
            f"£{questionable_exposure:,.2f}",
            f"{questionable_exposure / max(1.0, total_spend) * 100:.1f}% of Total Spend",
            delta_color="#b45309",
        )
    with col4:
        render_metric_card(
            "Critical Anomalies",
            f"{critical_count:,}",
            "Score >= 80 (Immediate Escalation)",
            delta_color="#b91c1c",
        )
    with col5:
        render_metric_card(
            "High Priority Exceptions",
            f"{high_count:,}",
            "Score 60 - 79 (Supervisor Review)",
            delta_color="#b45309",
        )

    st.markdown("---")

    # Visual Analytics Charts
    st.markdown("### 📈 Spend Velocity & Anomaly Intelligence")
    chart_col1, chart_col2 = st.columns([1.6, 1.0])

    with chart_col1:
        st.plotly_chart(plot_spend_and_exposure_trend(audit_df), use_container_width=True)

    with chart_col2:
        st.plotly_chart(plot_anomaly_distribution(audit_df), use_container_width=True)

    # Depot Risk Breakdown & Recent Flagged Queue Preview
    depot_col, preview_col = st.columns([1.1, 1.4])

    with depot_col:
        st.plotly_chart(plot_fleet_risk_breakdown(audit_df, vehicles_df), use_container_width=True)

    with preview_col:
        st.markdown("#### Top Priority Exceptions Requiring Investigation")
        flagged_mask = audit_df["requires_investigation"].astype(bool)
        high_risk_subset = audit_df.loc[flagged_mask]
        if not high_risk_subset.empty:
            high_risk_preview = high_risk_subset.sort_values(by="risk_score", ascending=False).head(5)
        else:
            high_risk_preview = audit_df.sort_values(by="risk_score", ascending=False).head(5)

        display_df = high_risk_preview[
            ["transaction_id", "vehicle_id", "station_name", "litres", "total_amount", "risk_score", "primary_anomaly"]
        ].copy()
        display_df.columns = ["Txn ID", "Vehicle", "Station", "Litres", "Spend (£)", "Risk Score", "Primary Signal"]

        st.dataframe(
            display_df.style.format({"Spend (£)": "£{:.2f}", "Litres": "{:.1f}L", "Risk Score": "{:.0f}"}),
            use_container_width=True,
            hide_index=True,
        )

        st.caption("Select 'Fuel Audit Queue' in sidebar or click below to audit all transactions.")
