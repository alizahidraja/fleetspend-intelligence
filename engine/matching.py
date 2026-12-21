"""Core Transaction-to-Telematics Matching Engine.

Implements high-performance, indexed temporal and spatial correlation:
- O(log N) binary search matching via sorted vehicle time-series
- Haversine great-circle spatial distance calculation
- Fuel tank level delta analysis (pre-fill vs post-fill)
- Cross-station fuel card velocity analysis (card sharing detection)
- Explicit data quality and missing telemetry handling
"""

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from config.settings import PolicySettings, DEFAULT_POLICY


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great-circle distance between two GPS coordinates in kilometers.

    Uses spherical law of haversines with Earth radius R = 6371.0088 km.
    """
    R = 6371.0088  # Mean Earth radius in km

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))

    return round(R * c, 4)


@dataclass
class MatchedEvidence:
    """Complete correlated evidence packet for a single transaction."""
    transaction_id: str
    vehicle_id: str
    fuel_card_id: str
    station_id: str
    station_name: str
    timestamp: datetime
    litres_purchased: float
    fuel_type_purchased: str
    total_amount: float
    vehicle_reg: str
    vehicle_type: str
    vehicle_fuel_type: str
    tank_capacity_litres: float
    assigned_card_id: str

    # Nearest telemetry correlation
    nearest_telematics: Optional[Dict[str, Any]] = None
    distance_to_station_km: Optional[float] = None
    time_delta_minutes: Optional[float] = None

    # Fuel level observations
    pre_fuel_litres: Optional[float] = None
    post_fuel_litres: Optional[float] = None
    observed_tank_delta_litres: Optional[float] = None

    # Fuel card assignment & history
    is_assigned_card: bool = True
    previous_card_txn: Optional[Dict[str, Any]] = None
    time_since_prev_card_txn_min: Optional[float] = None
    dist_from_prev_station_km: Optional[float] = None
    implied_speed_kmh: Optional[float] = None

    # Telemetry observations in window for charting
    telemetry_window_observations: List[Dict[str, Any]] = field(default_factory=list)

    # Data Quality
    data_quality_flags: List[str] = field(default_factory=list)


class TelematicsMatchingEngine:
    """High-performance correlation engine with indexed binary search matching."""

    def __init__(
        self,
        vehicles_df: pd.DataFrame,
        stations_df: pd.DataFrame,
        telematics_df: pd.DataFrame,
        policy: PolicySettings = DEFAULT_POLICY,
    ):
        self.policy = policy
        self.vehicles_df = vehicles_df.copy()
        self.stations_df = stations_df.copy()
        self.telematics_df = telematics_df.copy()

        # Ensure datetime formats
        if not pd.api.types.is_datetime64_any_dtype(self.telematics_df["timestamp"]):
            self.telematics_df["timestamp"] = pd.to_datetime(self.telematics_df["timestamp"])

        # Pre-build lookup dictionaries
        self.vehicle_map: Dict[str, Dict[str, Any]] = (
            self.vehicles_df.set_index("vehicle_id").to_dict(orient="index")
        )
        self.station_map: Dict[str, Dict[str, Any]] = (
            self.stations_df.set_index("station_id").to_dict(orient="index")
        )

        # Pre-index telematics by vehicle_id and pre-sort by timestamp
        self._telematics_index: Dict[str, Tuple[np.ndarray, List[Dict[str, Any]]]] = {}
        self._build_telematics_index()

    def _build_telematics_index(self) -> None:
        """Partition and sort telematics records per vehicle for O(log N) binary search."""
        grouped = self.telematics_df.sort_values("timestamp").groupby("vehicle_id")

        for v_id, group in grouped:
            timestamps = group["timestamp"].to_numpy(dtype="datetime64[s]")
            records = group.to_dict(orient="records")
            self._telematics_index[v_id] = (timestamps, records)

    def correlate_transaction(
        self,
        txn: Dict[str, Any],
        all_transactions_df: Optional[pd.DataFrame] = None,
    ) -> MatchedEvidence:
        """Correlate a single fuel transaction against telematics, vehicle specs, and card history."""
        txn_id = str(txn["transaction_id"])
        v_id = str(txn["vehicle_id"])
        card_id = str(txn["fuel_card_id"])
        stn_id = str(txn["station_id"])
        stn_name = str(txn["station_name"])
        txn_lat = float(txn["latitude"])
        txn_lon = float(txn["longitude"])
        fuel_bought = str(txn["fuel_type"])
        litres = float(txn["litres"])
        total_amount = float(txn["total_amount"])

        txn_time = txn["timestamp"]
        if isinstance(txn_time, str):
            txn_time = pd.to_datetime(txn_time)

        # Retrieve vehicle and station specs
        v_meta = self.vehicle_map.get(v_id, {})
        vehicle_reg = v_meta.get("registration_number", "UNKNOWN")
        vehicle_type = v_meta.get("vehicle_type", "Commercial Vehicle")
        vehicle_fuel = v_meta.get("fuel_type", "Diesel")
        tank_capacity = float(v_meta.get("tank_capacity_litres", 70.0))
        assigned_card = str(v_meta.get("assigned_fuel_card", card_id))
        is_assigned_card = assigned_card == card_id

        data_quality_flags: List[str] = []
        if not v_meta:
            data_quality_flags.append("VEHICLE_METADATA_MISSING")

        # 1. Temporal Matching for Telematics
        nearest_record: Optional[Dict[str, Any]] = None
        min_dist_km: Optional[float] = None
        min_time_delta_min: Optional[float] = None
        pre_fuel: Optional[float] = None
        post_fuel: Optional[float] = None
        tank_delta: Optional[float] = None
        window_obs: List[Dict[str, Any]] = []

        v_index = self._telematics_index.get(v_id)

        if not v_index:
            data_quality_flags.append("NO_TELEMETRY_FOR_VEHICLE")
        else:
            timestamps, records = v_index
            target_time = np.datetime64(txn_time, "s")
            window_seconds = self.policy.telemetry_window_minutes * 60

            # Binary search for closest timestamp index
            idx = int(np.searchsorted(timestamps, target_time))

            # Candidates: idx - 1, idx, idx + 1
            best_idx = None
            best_delta_sec = float("inf")

            for cand_idx in [idx - 1, idx, idx + 1]:
                if 0 <= cand_idx < len(timestamps):
                    delta_sec = abs((timestamps[cand_idx] - target_time).astype("int64"))
                    if delta_sec < best_delta_sec:
                        best_delta_sec = delta_sec
                        best_idx = cand_idx

            if best_idx is not None and best_delta_sec <= window_seconds:
                nearest_record = records[best_idx]
                min_time_delta_min = round(best_delta_sec / 60.0, 2)
                min_dist_km = haversine_distance_km(
                    txn_lat,
                    txn_lon,
                    float(nearest_record["latitude"]),
                    float(nearest_record["longitude"]),
                )
            else:
                data_quality_flags.append("NO_TELEMETRY_IN_SEARCH_WINDOW")

            # Extract window of observations for trend & tank delta calculation
            t_min = target_time - np.timedelta64(window_seconds, "s")
            t_max = target_time + np.timedelta64(window_seconds, "s")
            start_idx = int(np.searchsorted(timestamps, t_min))
            end_idx = int(np.searchsorted(timestamps, t_max))

            window_records = records[start_idx:end_idx]
            window_obs = window_records

            # Compute tank level delta: compare level before vs after transaction
            pre_records = [
                r for r in window_records
                if np.datetime64(pd.to_datetime(r["timestamp"]), "s") <= target_time
            ]
            post_records = [
                r for r in window_records
                if np.datetime64(pd.to_datetime(r["timestamp"]), "s") >= target_time
            ]

            if pre_records:
                pre_fuel = float(pre_records[0]["fuel_level_litres"])
            if post_records:
                post_fuel = float(post_records[-1]["fuel_level_litres"])

            if pre_fuel is not None and post_fuel is not None:
                tank_delta = round(post_fuel - pre_fuel, 2)

        # 2. Card Sharing & Velocity History Analysis
        prev_card_txn: Optional[Dict[str, Any]] = None
        time_since_prev_min: Optional[float] = None
        dist_prev_km: Optional[float] = None
        implied_speed: Optional[float] = None

        if all_transactions_df is not None and not all_transactions_df.empty:
            card_txns = all_transactions_df[
                (all_transactions_df["fuel_card_id"] == card_id)
                & (all_transactions_df["transaction_id"] != txn_id)
            ]
            if not card_txns.empty:
                # Find previous transaction on this card
                card_txns_copy = card_txns.copy()
                if not pd.api.types.is_datetime64_any_dtype(card_txns_copy["timestamp"]):
                    card_txns_copy["timestamp"] = pd.to_datetime(card_txns_copy["timestamp"])

                prior_txns = card_txns_copy[card_txns_copy["timestamp"] < txn_time].sort_values("timestamp")
                if not prior_txns.empty:
                    last_txn = prior_txns.iloc[-1]
                    prev_card_txn = last_txn.to_dict()
                    prev_time = pd.to_datetime(last_txn["timestamp"])
                    time_diff_sec = (txn_time - prev_time).total_seconds()
                    time_since_prev_min = round(time_diff_sec / 60.0, 1)

                    dist_prev_km = haversine_distance_km(
                        txn_lat,
                        txn_lon,
                        float(last_txn["latitude"]),
                        float(last_txn["longitude"]),
                    )

                    if time_since_prev_min > 0:
                        implied_speed = round((dist_prev_km / (time_since_prev_min / 60.0)), 1)

        return MatchedEvidence(
            transaction_id=txn_id,
            vehicle_id=v_id,
            fuel_card_id=card_id,
            station_id=stn_id,
            station_name=stn_name,
            timestamp=txn_time if isinstance(txn_time, datetime) else pd.to_datetime(txn_time).to_pydatetime(),
            litres_purchased=litres,
            fuel_type_purchased=fuel_bought,
            total_amount=total_amount,
            vehicle_reg=vehicle_reg,
            vehicle_type=vehicle_type,
            vehicle_fuel_type=vehicle_fuel,
            tank_capacity_litres=tank_capacity,
            assigned_card_id=assigned_card,
            nearest_telematics=nearest_record,
            distance_to_station_km=min_dist_km,
            time_delta_minutes=min_time_delta_min,
            pre_fuel_litres=pre_fuel,
            post_fuel_litres=post_fuel,
            observed_tank_delta_litres=tank_delta,
            is_assigned_card=is_assigned_card,
            previous_card_txn=prev_card_txn,
            time_since_prev_card_txn_min=time_since_prev_min,
            dist_from_prev_station_km=dist_prev_km,
            implied_speed_kmh=implied_speed,
            telemetry_window_observations=window_obs,
            data_quality_flags=data_quality_flags,
        )

    def correlate_all(self, transactions_df: pd.DataFrame) -> List[MatchedEvidence]:
        """Batch correlate all transactions efficiently."""
        evidence_list: List[MatchedEvidence] = []
        for _, row in transactions_df.iterrows():
            evidence = self.correlate_transaction(row.to_dict(), all_transactions_df=transactions_df)
            evidence_list.append(evidence)
        return evidence_list
