"""Investigation Detail Workbench View for FleetSpend Intelligence."""

from datetime import datetime
from typing import Optional
import pandas as pd
import streamlit as st

from components.charts import plot_tank_level_timeline
from components.styling import render_metric_card
from engine.investigation import InvestigationOrchestrator


def render_investigation(
    orchestrator: InvestigationOrchestrator,
    audit_df: pd.DataFrame,
    default_txn_id: str = "TXN-8821",
) -> None:
    """Render the deep-dive evidence investigation workbench."""
    st.markdown("## 🔍 Evidence Investigation Workbench")
    st.caption(
        "Corroborate fuel card billing against high-frequency vehicle telematics, "
        "fuel probe telemetry, and policy rules with full audit trail reproducibility."
    )

    # Transaction Selector
    all_txn_ids = audit_df["transaction_id"].tolist()
    initial_id = st.session_state.get("selected_txn_id", default_txn_id)
    if initial_id not in all_txn_ids and all_txn_ids:
        initial_id = all_txn_ids[0]

    current_idx = all_txn_ids.index(initial_id) if initial_id in all_txn_ids else 0

    sel_col1, sel_col2 = st.columns([3.0, 1.2])
    with sel_col1:
        selected_txn_id = st.selectbox(
            "Active Transaction for Investigation:",
            options=all_txn_ids,
            index=current_idx,
            format_func=lambda x: f"{x} | {audit_df.loc[audit_df['transaction_id'] == x, 'vehicle_id'].iloc[0]} @ {audit_df.loc[audit_df['transaction_id'] == x, 'station_name'].iloc[0]} (Risk: {audit_df.loc[audit_df['transaction_id'] == x, 'risk_score'].iloc[0]} - {audit_df.loc[audit_df['transaction_id'] == x, 'primary_anomaly'].iloc[0]})",
            key="investigation_txn_selector",
        )
        st.session_state["selected_txn_id"] = selected_txn_id

    with sel_col2:
        st.write("")
        st.write("")
        if st.button("🚨 Load Hero Anomaly (TXN-8821)", use_container_width=True):
            st.session_state["selected_txn_id"] = "TXN-8821"
            st.rerun()

    # Run Investigation Pipeline
    session = orchestrator.run_investigation(selected_txn_id)
    if not session:
        st.error(f"Could not load transaction data for {selected_txn_id}")
        return

    audit = session.audit_result
    ev = session.evidence

    # Header Case Banner
    badge_class = {
        "Critical": "badge-critical",
        "High": "badge-high",
        "Medium": "badge-medium",
        "Low": "badge-low",
    }.get(audit.risk_category, "badge-low")

    st.markdown(
        f"""
        <div style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 1.2rem 1.5rem; margin-bottom: 1.5rem;">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <span class="{badge_class}">{audit.risk_category.upper()} RISK ({audit.risk_score} PTS)</span>
                    <h2 style="margin: 0.35rem 0 0.2rem 0; font-size: 1.4rem;">Transaction {audit.transaction_id} — {ev.vehicle_id} ({ev.vehicle_reg})</h2>
                    <span style="color: #64748b; font-size: 0.875rem;">
                        Billed at <strong>{ev.station_name}</strong> &bull; {audit.timestamp.strftime('%d %b %Y %H:%M:%S UTC')}
                    </span>
                </div>
                <div style="text-align: right;">
                    <div style="font-size: 0.8125rem; font-weight: 600; color: #64748b;">QUESTIONABLE EXPOSURE</div>
                    <div style="font-size: 1.6rem; font-weight: 700; color: #b91c1c;">£{audit.estimated_exposure:.2f}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Core Metric Cards
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_metric_card(
            "Billed Volume",
            f"{ev.litres_purchased:.1f}L",
            f"Tank Capacity: {ev.tank_capacity_litres:.1f}L ({'⚠️ Over Capacity' if ev.litres_purchased > ev.tank_capacity_litres else 'Normal'})",
            delta_color="#ef4444" if ev.litres_purchased > ev.tank_capacity_litres else "#10b981",
        )
    with c2:
        render_metric_card("Total Invoice Billed", f"£{ev.total_amount:.2f}", f"Fuel Grade: {ev.fuel_type_purchased}")
    with c3:
        dist_str = f"{ev.distance_to_station_km:.2f} km" if ev.distance_to_station_km is not None else "Missing"
        dist_color = "#ef4444" if (ev.distance_to_station_km or 0.0) > 2.0 else "#10b981"
        render_metric_card(
            "GPS Distance from Station",
            dist_str,
            f"Threshold: <= 2.0 km ({'⚠️ Mismatch' if (ev.distance_to_station_km or 0.0) > 2.0 else 'Matched'})",
            delta_color=dist_color,
        )
    with c4:
        delta_str = f"+{ev.observed_tank_delta_litres:.1f}L" if ev.observed_tank_delta_litres is not None else "N/A"
        delta_color = (
            "#ef4444"
            if (ev.observed_tank_delta_litres is not None and (ev.litres_purchased - ev.observed_tank_delta_litres) > 12.0)
            else "#10b981"
        )
        render_metric_card(
            "Observed Tank Increase",
            delta_str,
            f"Expected: ~{ev.litres_purchased:.1f}L",
            delta_color=delta_color,
        )

    st.markdown("---")

    # Spatial GPS Map & Fuel Probe Timeline
    col_map, col_chart = st.columns([1.1, 1.4])

    with col_map:
        st.markdown("#### 🗺️ Geographic Co-location Verification")
        stn_lat = ev.nearest_telematics.get("latitude") if ev.nearest_telematics else 51.5074
        stn_lon = ev.nearest_telematics.get("longitude") if ev.nearest_telematics else -0.1278

        # Create Map Points: Station Location vs Vehicle GPS Location
        map_points = []
        if ev.nearest_telematics:
            # Vehicle GPS point
            map_points.append(
                {
                    "lat": float(ev.nearest_telematics["latitude"]),
                    "lon": float(ev.nearest_telematics["longitude"]),
                    "name": f"Vehicle {ev.vehicle_id} ({ev.vehicle_reg})",
                    "type": "Vehicle GPS",
                }
            )

        # Retrieve station coordinates from transactions table
        txn_matches = orchestrator.transactions_df[orchestrator.transactions_df["transaction_id"] == selected_txn_id]
        if not txn_matches.empty:
            stn_row = txn_matches.iloc[0]
            map_points.append(
                {
                    "lat": float(stn_row["latitude"]),
                    "lon": float(stn_row["longitude"]),
                    "name": f"Station: {ev.station_name}",
                    "type": "Fuel Station",
                }
            )

        if map_points:
            map_df = pd.DataFrame(map_points)
            st.map(map_df, latitude="lat", longitude="lon", size=40, zoom=10)
            if ev.distance_to_station_km is not None:
                if ev.distance_to_station_km > 2.0:
                    st.error(f"⚠️ Spatial Separation: Vehicle GPS observation is **{ev.distance_to_station_km:.2f} km** away from station!")
                else:
                    st.success(f"✅ Spatial Verification: Vehicle confirmed within **{ev.distance_to_station_km:.2f} km** of station.")

    with col_chart:
        st.markdown("#### ⛽ Ultrasonic Fuel Tank Sensor Reconciliation")
        st.plotly_chart(
            plot_tank_level_timeline(ev.telemetry_window_observations, ev.timestamp, ev.litres_purchased),
            use_container_width=True,
        )

    st.markdown("---")

    # Policy Exceptions & Rule Violations
    st.markdown("### ⚖️ Rule Engine Findings & Score Contributions")
    rules_data = []
    for r in audit.rule_results:
        rules_data.append(
            {
                "Rule Name": r.rule_name,
                "Triggered": "🚨 TRIGGERED" if r.triggered else "✅ PASSED",
                "Severity": r.severity,
                "Score Added": f"+{r.score_contribution} pts" if r.triggered else "0 pts",
                "Observed Value": r.observed_value,
                "Expected Value": r.expected_value,
                "Evidence Explanation": r.explanation,
            }
        )

    rules_table_df = pd.DataFrame(rules_data)
    st.dataframe(rules_table_df, use_container_width=True, hide_index=True)

    st.markdown("---")

    # Structured Tool Execution Trace
    st.markdown("### 🛠️ Deterministic Tool Execution Trace")
    st.caption("Inspectable, step-by-step audit trace demonstrating evidence retrieval and rule evaluation.")

    with st.expander("Show Diagnostic Tool Execution Trace (8 Steps)", expanded=False):
        for step in session.trace_steps:
            status_color = "#10b981" if step.execution_status == "SUCCESS" else "#f59e0b"
            st.markdown(
                f"""
                <div class="trace-card">
                    <div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
                        <strong>Step {step.step_id}: {step.tool_name}()</strong>
                        <span style="color: {status_color}; font-weight: 600;">[{step.execution_status}] {step.duration_ms:.2f} ms</span>
                    </div>
                    <div style="color: #475569; margin-bottom: 2px;"><strong>Input:</strong> {step.input_summary}</div>
                    <div style="color: #0f172a;"><strong>Output:</strong> {step.output_summary}</div>
                    <div style="color: #94a3b8; font-size: 0.75rem; margin-top: 4px;">Citations: {', '.join(step.evidence_references)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Full Investigation Report
    st.markdown("### 📄 Generated Audit Investigation Packet")
    with st.expander("View Full Evidence-Grounded Markdown Report", expanded=True):
        st.markdown(session.investigation_report)

    st.download_button(
        label="📥 Export Investigation Packet (.md)",
        data=session.investigation_report,
        file_name=f"audit_packet_{selected_txn_id}.md",
        mime="text/markdown",
    )

    st.markdown("---")

    # Human Reviewer Action State
    st.markdown("### ✍️ Reviewer Action & Resolution")
    st.caption("Human-in-the-loop audit decisioning. Review decisions are preserved in session state.")

    # Initialize review state dict in session state
    if "review_records" not in st.session_state:
        st.session_state["review_records"] = {}

    current_record = st.session_state["review_records"].get(
        selected_txn_id,
        {"status": "Pending Review", "notes": ""},
    )

    rev_col1, rev_col2 = st.columns([1.5, 2.5])

    with rev_col1:
        new_status = st.selectbox(
            "Audit Decision:",
            options=["Pending Review", "Under Investigation", "Resolved - Acceptable", "Escalated for Action"],
            index=["Pending Review", "Under Investigation", "Resolved - Acceptable", "Escalated for Action"].index(
                current_record["status"]
            ),
        )

    with rev_col2:
        new_notes = st.text_input(
            "Internal Reviewer Notes:",
            value=current_record["notes"],
            placeholder="e.g. Billed fuel volume inconsistent with CAN bus; driver interview requested.",
        )

    if st.button("💾 Save Review Status", type="primary"):
        st.session_state["review_records"][selected_txn_id] = {
            "status": new_status,
            "notes": new_notes,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        st.success(f"Review decision saved for {selected_txn_id}: **{new_status}**")
