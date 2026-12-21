"""Unit tests for Explainable Risk Scoring Engine."""

from datetime import datetime
import pytest

from config.settings import DEFAULT_POLICY
from data.schemas import RuleResult
from engine.matching import MatchedEvidence
from engine.scoring import RiskScoringEngine


def _make_sample_evidence(**kwargs) -> MatchedEvidence:
    defaults = {
        "transaction_id": "TXN-TEST-SCORE",
        "vehicle_id": "VH-101",
        "fuel_card_id": "CARD-8001",
        "station_id": "STN-01",
        "station_name": "BP Connect Wandsworth",
        "timestamp": datetime(2026, 3, 15, 10, 0, 0),
        "litres_purchased": 50.0,
        "fuel_type_purchased": "Diesel",
        "total_amount": 75.00,
        "vehicle_reg": "LO22 XPR",
        "vehicle_type": "Van - Ford Transit 350",
        "vehicle_fuel_type": "Diesel",
        "tank_capacity_litres": 70.0,
        "assigned_card_id": "CARD-8001",
        "nearest_telematics": None,
        "distance_to_station_km": 0.0,
        "time_delta_minutes": 0.0,
        "pre_fuel_litres": 15.0,
        "post_fuel_litres": 65.0,
        "observed_tank_delta_litres": 50.0,
        "is_assigned_card": True,
        "previous_card_txn": None,
        "time_since_prev_card_txn_min": None,
        "dist_from_prev_station_km": None,
        "implied_speed_kmh": None,
        "telemetry_window_observations": [],
        "data_quality_flags": [],
    }
    defaults.update(kwargs)
    return MatchedEvidence(**defaults)


def test_clean_transaction_scores_zero():
    """Transaction with no triggered rules must score 0 and classify as Low risk."""
    scorer = RiskScoringEngine(DEFAULT_POLICY)
    ev = _make_sample_evidence()
    rule_results = [
        RuleResult(
            rule_id="RULE_LOCATION_MISMATCH",
            rule_name="GPS Location Mismatch",
            triggered=False,
            severity="NONE",
            score_contribution=0,
            observed_value="0.1 km",
            expected_value="<= 2.0 km",
            explanation="Normal",
        )
    ]
    audit = scorer.score_transaction(ev, rule_results)
    assert audit.risk_score == 0
    assert audit.risk_category == "Low"
    assert audit.requires_investigation is False
    assert audit.estimated_exposure == 0.0
    assert audit.primary_anomaly == "Clean"


def test_score_capped_at_100():
    """Multiple critical rule violations must cap total score at 100."""
    scorer = RiskScoringEngine(DEFAULT_POLICY)
    ev = _make_sample_evidence(total_amount=120.00)
    rule_results = [
        RuleResult(
            rule_id="RULE_LOCATION_MISMATCH",
            rule_name="GPS Location Mismatch",
            triggered=True,
            severity="CRITICAL",
            score_contribution=30,
            observed_value="25 km",
            expected_value="<= 2.0 km",
            explanation="Vehicle far away",
        ),
        RuleResult(
            rule_id="RULE_TANK_DISCREPANCY",
            rule_name="Tank-Level Sensor Discrepancy",
            triggered=True,
            severity="CRITICAL",
            score_contribution=30,
            observed_value="Sensor +0L",
            expected_value="+80L",
            explanation="Tank flat",
        ),
        RuleResult(
            rule_id="RULE_CARD_SHARING",
            rule_name="Card-Sharing & Impossible Velocity",
            triggered=True,
            severity="CRITICAL",
            score_contribution=35,
            observed_value="Speed: 180 km/h",
            expected_value="<= 120 km/h",
            explanation="Impossible speed",
        ),
        RuleResult(
            rule_id="RULE_CAPACITY_VIOLATION",
            rule_name="Tank Capacity Exceeded",
            triggered=True,
            severity="HIGH",
            score_contribution=30,
            observed_value="90L",
            expected_value="<= 70L",
            explanation="Overfilled",
        ),
    ]
    # Raw sum = 30 + 30 + 35 + 30 = 125, capped at 100
    audit = scorer.score_transaction(ev, rule_results)
    assert audit.risk_score == 100
    assert audit.risk_category == "Critical"
    assert audit.requires_investigation is True
    assert audit.estimated_exposure == 120.00
