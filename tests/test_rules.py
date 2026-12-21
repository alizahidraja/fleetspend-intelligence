"""Unit tests for Detection Rules Engine."""

from datetime import datetime
import pytest

from config.settings import DEFAULT_POLICY
from engine.matching import MatchedEvidence
from engine.rules import (
    CapacityViolationRule,
    CardSharingRule,
    DetectionRuleEngine,
    DuplicateTransactionRule,
    FuelTypeMismatchRule,
    LocationMismatchRule,
    TankDiscrepancyRule,
)


def _make_sample_evidence(**kwargs) -> MatchedEvidence:
    """Helper to create a default MatchedEvidence with overridable fields."""
    defaults = {
        "transaction_id": "TXN-TEST",
        "vehicle_id": "VH-101",
        "fuel_card_id": "CARD-8001",
        "station_id": "STN-01",
        "station_name": "BP Connect Wandsworth",
        "timestamp": datetime(2026, 3, 15, 10, 0, 0),
        "litres_purchased": 50.0,
        "fuel_type_purchased": "Diesel",
        "total_amount": 74.45,
        "vehicle_reg": "LO22 XPR",
        "vehicle_type": "Van - Ford Transit 350",
        "vehicle_fuel_type": "Diesel",
        "tank_capacity_litres": 70.0,
        "assigned_card_id": "CARD-8001",
        "nearest_telematics": {"latitude": 51.4582, "longitude": -0.1915},
        "distance_to_station_km": 0.05,
        "time_delta_minutes": 1.2,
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


def test_location_mismatch_rule_passes_when_close():
    """Vehicle within 2.0 km of station passes location check."""
    rule = LocationMismatchRule()
    ev = _make_sample_evidence(distance_to_station_km=0.15)
    res = rule.evaluate(ev, DEFAULT_POLICY)
    assert res.triggered is False
    assert res.score_contribution == 0


def test_location_mismatch_rule_triggers_when_far():
    """Vehicle > 2.0 km triggers location mismatch."""
    rule = LocationMismatchRule()
    ev = _make_sample_evidence(distance_to_station_km=18.4)
    res = rule.evaluate(ev, DEFAULT_POLICY)
    assert res.triggered is True
    assert res.severity == "CRITICAL"
    assert res.score_contribution == DEFAULT_POLICY.weight_location_mismatch


def test_tank_discrepancy_rule_passes_normal_fill():
    """Billed 50L with observed sensor rise of 48L is within 12L tolerance."""
    rule = TankDiscrepancyRule()
    ev = _make_sample_evidence(litres_purchased=50.0, observed_tank_delta_litres=48.0)
    res = rule.evaluate(ev, DEFAULT_POLICY)
    assert res.triggered is False


def test_tank_discrepancy_rule_triggers_when_tank_flat():
    """Billed 80L but tank rose by 0L triggers critical discrepancy."""
    rule = TankDiscrepancyRule()
    ev = _make_sample_evidence(litres_purchased=80.0, observed_tank_delta_litres=0.0)
    res = rule.evaluate(ev, DEFAULT_POLICY)
    assert res.triggered is True
    assert res.severity == "CRITICAL"


def test_fuel_type_mismatch_triggers_on_incompatible_fuel():
    """Petrol charged for Diesel commercial vehicle triggers critical exception."""
    rule = FuelTypeMismatchRule()
    ev = _make_sample_evidence(fuel_type_purchased="Petrol", vehicle_fuel_type="Diesel")
    res = rule.evaluate(ev, DEFAULT_POLICY)
    assert res.triggered is True
    assert res.severity == "CRITICAL"


def test_fuel_type_mismatch_passes_compatible_hvo():
    """HVO charged for Diesel commercial vehicle is compatible and passes."""
    rule = FuelTypeMismatchRule()
    ev = _make_sample_evidence(fuel_type_purchased="HVO", vehicle_fuel_type="Diesel")
    res = rule.evaluate(ev, DEFAULT_POLICY)
    assert res.triggered is False


def test_capacity_violation_triggers():
    """Billed 85L into a 70L tank (+21%) triggers capacity violation."""
    rule = CapacityViolationRule()
    ev = _make_sample_evidence(litres_purchased=85.0, tank_capacity_litres=70.0)
    res = rule.evaluate(ev, DEFAULT_POLICY)
    assert res.triggered is True
    assert res.severity == "CRITICAL"


def test_duplicate_transaction_triggers_in_window():
    """Card swipe within 18 minutes triggers duplicate rule."""
    rule = DuplicateTransactionRule()
    ev = _make_sample_evidence(
        previous_card_txn={"transaction_id": "TXN-PRIOR"},
        time_since_prev_card_txn_min=18.0,
    )
    res = rule.evaluate(ev, DEFAULT_POLICY)
    assert res.triggered is True


def test_card_sharing_triggers_on_impossible_speed():
    """Transit velocity of 185 km/h triggers card sharing violation."""
    rule = CardSharingRule()
    ev = _make_sample_evidence(
        implied_speed_kmh=185.0,
        dist_from_prev_station_km=37.0,
        time_since_prev_card_txn_min=12.0,
    )
    res = rule.evaluate(ev, DEFAULT_POLICY)
    assert res.triggered is True
    assert res.severity == "CRITICAL"
