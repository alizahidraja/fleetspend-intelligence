"""Unit tests for Core Telematics Matching Engine and Haversine Distance."""

from datetime import datetime, timedelta
import pandas as pd
import pytest

from config.settings import DEFAULT_POLICY
from engine.matching import TelematicsMatchingEngine, haversine_distance_km


def test_haversine_distance_zero_for_identical_points():
    """Haversine distance between identical points must be 0.0 km."""
    dist = haversine_distance_km(51.5074, -0.1278, 51.5074, -0.1278)
    assert dist == 0.0


def test_haversine_distance_london_to_heathrow():
    """Haversine distance between Trafalgar Square and Heathrow Airport should be ~23 km."""
    # Trafalgar Square (51.5080, -0.1281) to Heathrow Terminal 2 (51.4696, -0.4503)
    dist = haversine_distance_km(51.5080, -0.1281, 51.4696, -0.4503)
    assert 22.0 < dist < 24.0


def test_matching_engine_correlates_telematics():
    """Matching engine correctly locates closest telematics ping using binary search."""
    t0 = datetime(2026, 3, 15, 10, 0, 0)

    vehicles_df = pd.DataFrame(
        [
            {
                "vehicle_id": "VH-101",
                "registration_number": "LO22 XPR",
                "vehicle_type": "Van - Ford Transit 350",
                "fuel_type": "Diesel",
                "tank_capacity_litres": 70.0,
                "assigned_fuel_card": "CARD-8001",
                "baseline_fuel_consumption": 9.2,
                "fleet_id": "FL-LONDON-DEPOT",
                "status": "Active",
            }
        ]
    )

    stations_df = pd.DataFrame(
        [
            {
                "station_id": "STN-01",
                "station_name": "BP Connect Wandsworth",
                "brand": "BP",
                "latitude": 51.4582,
                "longitude": -0.1915,
                "postcode": "SW18 1TF",
                "supported_fuels": ["Diesel", "Petrol"],
            }
        ]
    )

    telematics_df = pd.DataFrame(
        [
            {
                "vehicle_id": "VH-101",
                "timestamp": t0 - timedelta(minutes=15),
                "latitude": 51.4580,
                "longitude": -0.1910,
                "fuel_level_litres": 15.0,
                "odometer_km": 45000.0,
                "engine_status": "Driving",
            },
            {
                "vehicle_id": "VH-101",
                "timestamp": t0,
                "latitude": 51.4582,
                "longitude": -0.1915,
                "fuel_level_litres": 15.0,
                "odometer_km": 45010.0,
                "engine_status": "Stopped",
            },
            {
                "vehicle_id": "VH-101",
                "timestamp": t0 + timedelta(minutes=15),
                "latitude": 51.4585,
                "longitude": -0.1920,
                "fuel_level_litres": 65.0,
                "odometer_km": 45015.0,
                "engine_status": "Driving",
            },
        ]
    )

    matcher = TelematicsMatchingEngine(vehicles_df, stations_df, telematics_df, DEFAULT_POLICY)

    txn = {
        "transaction_id": "TXN-1001",
        "vehicle_id": "VH-101",
        "fuel_card_id": "CARD-8001",
        "timestamp": t0,
        "station_id": "STN-01",
        "station_name": "BP Connect Wandsworth",
        "latitude": 51.4582,
        "longitude": -0.1915,
        "fuel_type": "Diesel",
        "litres": 50.0,
        "total_amount": 74.45,
        "odometer_reading": 45010.0,
    }

    evidence = matcher.correlate_transaction(txn)

    assert evidence.transaction_id == "TXN-1001"
    assert evidence.vehicle_id == "VH-101"
    assert evidence.distance_to_station_km == 0.0
    assert evidence.time_delta_minutes == 0.0
    assert evidence.observed_tank_delta_litres == 50.0
    assert evidence.is_assigned_card is True
    assert evidence.data_quality_flags == []


def test_missing_telemetry_handling():
    """Missing telemetry records explicit data quality flag without raising exception."""
    vehicles_df = pd.DataFrame(
        [
            {
                "vehicle_id": "VH-102",
                "registration_number": "BN71 VKD",
                "vehicle_type": "Rigid - DAF LF 180",
                "fuel_type": "Diesel",
                "tank_capacity_litres": 150.0,
                "assigned_fuel_card": "CARD-8002",
                "baseline_fuel_consumption": 18.5,
                "fleet_id": "FL-M25-LOGISTICS",
                "status": "Active",
            }
        ]
    )

    stations_df = pd.DataFrame(
        [
            {
                "station_id": "STN-02",
                "station_name": "Shell Cobham M25",
                "brand": "Shell",
                "latitude": 51.3061,
                "longitude": -0.4075,
                "postcode": "KT11 3DB",
                "supported_fuels": ["Diesel"],
            }
        ]
    )

    # Empty telematics
    telematics_df = pd.DataFrame(
        columns=["vehicle_id", "timestamp", "latitude", "longitude", "fuel_level_litres", "odometer_km", "engine_status"]
    )

    matcher = TelematicsMatchingEngine(vehicles_df, stations_df, telematics_df, DEFAULT_POLICY)

    txn = {
        "transaction_id": "TXN-1002",
        "vehicle_id": "VH-102",
        "fuel_card_id": "CARD-8002",
        "timestamp": datetime(2026, 3, 15, 12, 0, 0),
        "station_id": "STN-02",
        "station_name": "Shell Cobham M25",
        "latitude": 51.3061,
        "longitude": -0.4075,
        "fuel_type": "Diesel",
        "litres": 80.0,
        "total_amount": 119.12,
        "odometer_reading": 60000.0,
    }

    evidence = matcher.correlate_transaction(txn)

    assert evidence.distance_to_station_km is None
    assert "NO_TELEMETRY_FOR_VEHICLE" in evidence.data_quality_flags
