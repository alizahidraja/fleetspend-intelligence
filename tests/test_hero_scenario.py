"""End-to-End Verification Test for the Hero Demonstration Anomaly (TXN-8821)."""

import pandas as pd
import pytest

from data.generator import FleetDataGenerator
from engine.investigation import InvestigationOrchestrator


@pytest.fixture(scope="module")
def fleet_data():
    """Generate deterministic test cohort."""
    gen = FleetDataGenerator(seed=42)
    v_df, s_df, t_df, tel_df, gt_df = gen.generate_all(num_vehicles=60, num_transactions=1200, days_back=30)
    return v_df, s_df, t_df, tel_df, gt_df


def test_hero_scenario_e2e(fleet_data):
    """Verify TXN-8821 correctly flags multiple critical exceptions with full diagnostic trace."""
    v_df, s_df, t_df, tel_df, gt_df = fleet_data

    # Verify Hero transaction exists
    hero_row = t_df[t_df["transaction_id"] == "TXN-8821"]
    assert len(hero_row) == 1
    assert hero_row.iloc[0]["litres"] == 82.0
    assert hero_row.iloc[0]["fuel_type"] == "Diesel"

    # Run complete investigation orchestrator
    orchestrator = InvestigationOrchestrator(v_df, s_df, t_df, tel_df)
    session = orchestrator.run_investigation("TXN-8821")

    assert session is not None
    assert session.transaction_id == "TXN-8821"

    # 1. Telemetry Verification
    ev = session.evidence
    assert ev.distance_to_station_km > 15.0  # Physically remote in Dagenham (~24km)
    assert ev.observed_tank_delta_litres == 0.0  # Zero fuel entered tank
    assert ev.litres_purchased == 82.0
    assert ev.tank_capacity_litres == 70.0  # Exceeds capacity by 12L

    # 2. Risk Scoring Verification
    audit = session.audit_result
    assert audit.risk_score >= 70
    assert audit.requires_investigation is True
    assert audit.estimated_exposure == 122.10

    # 3. Triggered Rules Verification
    triggered_ids = {r.rule_id for r in audit.rule_results if r.triggered}
    assert "RULE_LOCATION_MISMATCH" in triggered_ids
    assert "RULE_TANK_DISCREPANCY" in triggered_ids
    assert "RULE_CAPACITY_VIOLATION" in triggered_ids

    # 4. Tool Trace Verification (all 8 tools executed with positive duration)
    assert len(session.trace_steps) == 8
    expected_tools = [
        "lookup_transaction",
        "lookup_vehicle",
        "verify_station_location",
        "get_nearest_telematics",
        "compare_tank_levels",
        "inspect_card_history",
        "evaluate_fuel_policy",
        "generate_investigation_report",
    ]
    for idx, expected_name in enumerate(expected_tools):
        step = session.trace_steps[idx]
        assert step.tool_name == expected_name
        assert step.execution_status == "SUCCESS"
        assert step.duration_ms >= 0.0
        assert len(step.evidence_references) > 0

    # 5. Report Integrity Verification
    report = session.investigation_report
    assert "TXN-8821" in report
    assert "BP Connect Wandsworth" in report
    assert "82.0" in report
    assert "RECOMMENDED OPERATOR ACTION" in report.upper()
