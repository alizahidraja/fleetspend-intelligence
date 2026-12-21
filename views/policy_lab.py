"""Policy & Rules Configuration Lab View for FleetSpend Intelligence."""

from typing import Callable, Tuple
import pandas as pd
import streamlit as st
from config.settings import PolicySettings


def render_policy_lab(
    current_policy: PolicySettings,
    on_update_policy: Callable[[PolicySettings], Tuple[pd.DataFrame, float]],
) -> None:
    """Render interactive policy threshold and scoring weight tuning laboratory."""
    st.markdown("## ⚙️ Audit Policy & Anomaly Threshold Lab")
    st.caption(
        "Calibrate fleet operational tolerance thresholds and rule scoring weights. "
        "Re-evaluate the full audit pipeline to observe immediate shifts in exception volumes and exposure."
    )

    st.info(
        "💡 **Deterministic Governance:** Fleevo's core thesis relies on auditable, explainable business rules "
        "rather than opaque black-box models for consequential financial decisions. Modify thresholds below to test fleet policy elasticity."
    )

    p_col1, p_col2 = st.columns(2)

    with p_col1:
        st.markdown("### 🎯 Physical Anomaly Thresholds")
        max_dist = st.slider(
            "Max Co-location Distance (km)",
            min_value=0.5,
            max_value=10.0,
            value=float(current_policy.max_station_distance_km),
            step=0.5,
            help="Maximum acceptable radius between nearest vehicle GPS observation and merchant fuel station.",
        )

        time_window = st.slider(
            "Telematics Matching Window (+/- minutes)",
            min_value=10,
            max_value=90,
            value=int(current_policy.telemetry_window_minutes),
            step=5,
            help="Temporal search window around transaction timestamp for valid telemetry.",
        )

        tank_tol = st.slider(
            "Tank Level Delta Tolerance (Litres)",
            min_value=5.0,
            max_value=30.0,
            value=float(current_policy.tank_discrepancy_tolerance_litres),
            step=1.0,
            help="Allowable sensor float and fuel slosh variance between billed pump meter and CAN bus sensor.",
        )

        dup_window = st.slider(
            "Duplicate Transaction Window (Minutes)",
            min_value=15,
            max_value=180,
            value=int(current_policy.duplicate_window_minutes),
            step=15,
            help="Time window to flag repeated or successive swipes on the same fuel card.",
        )

        velocity_threshold = st.slider(
            "Max Implied Inter-Station Velocity (km/h)",
            min_value=80.0,
            max_value=180.0,
            value=float(current_policy.card_sharing_speed_threshold_kmh),
            step=5.0,
            help="Threshold speed above which transit between successive card presentations is deemed physically impossible.",
        )

    with p_col2:
        st.markdown("### ⚖️ Rule Risk Scoring Weights (0 - 100 Scale)")
        st.caption("Adjust relative risk contributions for composite anomaly prioritization.")

        w_loc = st.slider("Location Mismatch Weight", 10, 50, int(current_policy.weight_location_mismatch), 5)
        w_tank = st.slider("Tank Discrepancy Weight", 10, 50, int(current_policy.weight_tank_discrepancy), 5)
        w_fuel = st.slider("Fuel Type Mismatch Weight", 10, 50, int(current_policy.weight_fuel_type_mismatch), 5)
        w_cap = st.slider("Capacity Violation Weight", 10, 50, int(current_policy.weight_capacity_violation), 5)
        w_dup = st.slider("Duplicate Transaction Weight", 10, 50, int(current_policy.weight_duplicate_transaction), 5)
        w_share = st.slider("Card Sharing Weight", 10, 50, int(current_policy.weight_card_sharing), 5)

    st.markdown("---")

    action_col1, action_col2 = st.columns([1.5, 2.5])

    with action_col1:
        if st.button("🔄 Apply Policy & Rerun Audit Engine", type="primary", use_container_width=True):
            updated_policy = PolicySettings(
                max_station_distance_km=max_dist,
                telemetry_window_minutes=time_window,
                tank_discrepancy_tolerance_litres=tank_tol,
                duplicate_window_minutes=dup_window,
                card_sharing_speed_threshold_kmh=velocity_threshold,
                weight_location_mismatch=w_loc,
                weight_tank_discrepancy=w_tank,
                weight_fuel_type_mismatch=w_fuel,
                weight_capacity_violation=w_cap,
                weight_duplicate_transaction=w_dup,
                weight_card_sharing=w_share,
            )
            on_update_policy(updated_policy)
            st.success("Audit re-evaluated across all 1,200 transactions with updated policy parameters.")
            st.rerun()

    with action_col2:
        if st.button("⏪ Reset to Fleevo Standard Defaults", use_container_width=True):
            on_update_policy(PolicySettings())
            st.info("Policy reset to default UK fleet governance baseline.")
            st.rerun()
