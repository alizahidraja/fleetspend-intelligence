"""FleetSpend Intelligence - Evidence-Driven Fleet Fuel Audit & Investigation Workbench.

An independent engineering portfolio prototype by Ali Zahid Raja for Fleevo (https://www.fleevo.io).
Demonstrates fleet telematics correlation, explainable anomaly detection, diagnostic tool traces,
and ground-truth model evaluation.
"""

import os
from typing import Tuple
import pandas as pd
import streamlit as st

from components.styling import apply_custom_styling
from config.settings import DEFAULT_POLICY, PolicySettings
from data.generator import FleetDataGenerator
from engine.evaluation import EvaluationEngine
from engine.investigation import InvestigationOrchestrator
from engine.matching import TelematicsMatchingEngine
from engine.rules import DetectionRuleEngine
from engine.scoring import RiskScoringEngine
from views import (
    render_audit_queue,
    render_evaluation_lab,
    render_investigation,
    render_overview,
    render_policy_lab,
)

# Streamlit Application Configuration
st.set_page_config(
    page_title="FleetSpend Intelligence | Fleevo Prototype",
    page_icon="⛽",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Apply Custom Enterprise Styling
apply_custom_styling()


@st.cache_data(show_spinner=False)
def load_or_generate_data(seed: int = 42) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load or deterministically generate synthetic UK commercial fleet datasets."""
    gen = FleetDataGenerator(seed=seed)
    return gen.generate_all(num_vehicles=60, num_transactions=1200, days_back=30)


def run_batch_audit(
    vehicles_df: pd.DataFrame,
    stations_df: pd.DataFrame,
    transactions_df: pd.DataFrame,
    telematics_df: pd.DataFrame,
    policy: PolicySettings,
) -> pd.DataFrame:
    """Run correlation, rule evaluation, and risk scoring across all transactions."""
    matching_engine = TelematicsMatchingEngine(vehicles_df, stations_df, telematics_df, policy)
    rule_engine = DetectionRuleEngine(policy)
    scoring_engine = RiskScoringEngine(policy)

    evidence_list = matching_engine.correlate_all(transactions_df)
    audit_results = [
        scoring_engine.score_transaction(ev, rule_engine.evaluate(ev))
        for ev in evidence_list
    ]
    df = pd.DataFrame([a.model_dump() for a in audit_results])
    df["requires_investigation"] = df["requires_investigation"].astype(bool)
    df["risk_score"] = pd.to_numeric(df["risk_score"], errors="coerce").fillna(0).astype(int)
    df["total_amount"] = pd.to_numeric(df["total_amount"], errors="coerce").fillna(0.0).astype(float)
    df["litres"] = pd.to_numeric(df["litres"], errors="coerce").fillna(0.0).astype(float)
    df["estimated_exposure"] = pd.to_numeric(df["estimated_exposure"], errors="coerce").fillna(0.0).astype(float)
    return df


def main():
    # Session State Initialization
    if "seed" not in st.session_state:
        st.session_state["seed"] = 42
    if "policy" not in st.session_state:
        st.session_state["policy"] = DEFAULT_POLICY
    if "active_nav" not in st.session_state:
        st.session_state["active_nav"] = "Operations Overview"
    if "selected_txn_id" not in st.session_state:
        st.session_state["selected_txn_id"] = "TXN-8821"

    # Load Data
    v_df, s_df, t_df, tel_df, gt_df = load_or_generate_data(seed=st.session_state["seed"])

    # Run / Cache Audit Results for Active Policy
    policy_cache_key = f"audit_df_{st.session_state['seed']}_{hash(str(st.session_state['policy'].model_dump()))}"
    if policy_cache_key not in st.session_state:
        with st.spinner("Executing indexed telematics correlation & rule engine..."):
            st.session_state[policy_cache_key] = run_batch_audit(
                v_df, s_df, t_df, tel_df, st.session_state["policy"]
            )

    audit_df = st.session_state[policy_cache_key]

    # Persistent Sidebar Navigation & Controls
    with st.sidebar:
        st.markdown(
            """
            <div style="padding-bottom: 0.5rem;">
                <h2 style="margin: 0; color: #0f172a; font-size: 1.35rem; font-weight: 700;">⛽ FleetSpend</h2>
                <div style="color: #0ea5e9; font-size: 0.8125rem; font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase;">
                    Intelligence &bull; UK Fleet Audit
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.caption("Evidence-driven fleet spend auditing & telematics reconciliation prototype for Fleevo.")

        st.markdown("---")

        # Navigation Menu
        nav_options = [
            "Operations Overview",
            "Fuel Audit Queue",
            "Investigation Detail",
            "Policy Lab",
            "Evaluation Lab",
        ]

        current_nav_idx = nav_options.index(st.session_state["active_nav"]) if st.session_state["active_nav"] in nav_options else 0

        selected_nav = st.radio(
            "WORKSPACE NAVIGATION",
            options=nav_options,
            index=current_nav_idx,
            key="sidebar_nav_radio",
        )
        st.session_state["active_nav"] = selected_nav

        st.markdown("---")

        # Operating Fleet Depot Filter
        st.markdown("##### 🏢 Fleet Operating Depot")
        fleets = ["All Depots"] + sorted(list(v_df["fleet_id"].unique()))
        selected_fleet = st.selectbox("Active Depot View", options=fleets, index=0)

        # Apply fleet filter if selected
        active_audit_df = audit_df.copy()
        if selected_fleet != "All Depots":
            fleet_v_ids = set(v_df[v_df["fleet_id"] == selected_fleet]["vehicle_id"])
            active_audit_df = active_audit_df[active_audit_df["vehicle_id"].isin(fleet_v_ids)]

        st.markdown("---")

        # Synthetic Dataset Controls
        st.markdown("##### 🎲 Synthetic Data Controls")
        new_seed = st.number_input("Generator Random Seed", min_value=1, max_value=99999, value=st.session_state["seed"], step=1)
        if st.button("Regenerate Synthetic Fleet", use_container_width=True):
            st.session_state["seed"] = int(new_seed)
            # Clear cached audits
            for k in list(st.session_state.keys()):
                if k.startswith("audit_df_"):
                    del st.session_state[k]
            st.cache_data.clear()
            st.rerun()

        # Download raw synthetic data
        with st.expander("📥 Download Raw Synthetic CSVs"):
            st.download_button(
                "vehicles.csv",
                v_df.to_csv(index=False).encode("utf-8"),
                "vehicles.csv",
                "text/csv",
                use_container_width=True,
            )
            st.download_button(
                "transactions.csv",
                t_df.to_csv(index=False).encode("utf-8"),
                "transactions.csv",
                "text/csv",
                use_container_width=True,
            )
            st.download_button(
                "stations.csv",
                s_df.to_csv(index=False).encode("utf-8"),
                "stations.csv",
                "text/csv",
                use_container_width=True,
            )

        # Footer Disclaimer
        st.markdown(
            """
            <div class="sidebar-footer">
                <strong>FleetSpend Intelligence</strong><br>
                Independent engineering prototype by <strong>Ali Zahid Raja</strong>.<br><br>
                <em>Synthetic data only. Not affiliated with Fleevo or its customers.</em>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Initialize Investigation Orchestrator
    orchestrator = InvestigationOrchestrator(
        vehicles_df=v_df,
        stations_df=s_df,
        transactions_df=t_df,
        telematics_df=tel_df,
        policy=st.session_state["policy"],
    )

    # Helper for updating policy in Policy Lab
    def handle_policy_update(updated_policy: PolicySettings):
        st.session_state["policy"] = updated_policy
        for k in list(st.session_state.keys()):
            if k.startswith("audit_df_"):
                del st.session_state[k]

    # Main Canvas Routing
    if st.session_state["active_nav"] == "Operations Overview":
        render_overview(active_audit_df, v_df)
    elif st.session_state["active_nav"] == "Fuel Audit Queue":
        render_audit_queue(active_audit_df)
    elif st.session_state["active_nav"] == "Investigation Detail":
        render_investigation(
            orchestrator=orchestrator,
            audit_df=active_audit_df,
            default_txn_id=st.session_state["selected_txn_id"],
        )
    elif st.session_state["active_nav"] == "Policy Lab":
        render_policy_lab(
            current_policy=st.session_state["policy"],
            on_update_policy=handle_policy_update,
        )
    elif st.session_state["active_nav"] == "Evaluation Lab":
        render_evaluation_lab(active_audit_df, gt_df)


if __name__ == "__main__":
    main()
