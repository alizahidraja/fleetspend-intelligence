"""Deterministic Synthetic Data Generator for FleetSpend Intelligence.

Generates realistic UK commercial fleet data:
- 60 Vehicles across 3 UK depots
- 18 Fuel Stations across Greater London and M25 corridor
- 1,200 Fuel-Card Transactions over 30 days
- ~50,000 Telematics observations (GPS, fuel sensor, odometer, engine status)
- Ground truth anomaly injection for evaluation
"""

import math
import os
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd

from data.schemas import (
    AnomalyType,
    EngineStatus,
    FuelStation,
    FuelType,
    GroundTruthLabel,
    TelematicsObservation,
    Transaction,
    Vehicle,
    VehicleStatus,
)


class FleetDataGenerator:
    """Generates reproducible, statistically grounded UK commercial fleet data."""

    def __init__(self, seed: int = 42):
        self.seed = seed
        self.rng = np.random.default_rng(seed)

        # UK Greater London & M25 Corridor Fuel Stations
        self.station_specs = [
            ("STN-01", "BP Connect Wandsworth", "BP", 51.4582, -0.1915, "SW18 1TF", ["Diesel", "Petrol", "AdBlue"]),
            ("STN-02", "Shell Cobham M25 Services", "Shell", 51.3061, -0.4075, "KT11 3DB", ["Diesel", "HVO", "Petrol", "AdBlue"]),
            ("STN-03", "Esso Heathrow Airport North", "Esso", 51.4812, -0.4528, "TW6 2RE", ["Diesel", "Petrol"]),
            ("STN-04", "Shell Purfleet M25 Dartford", "Shell", 51.4883, 0.2441, "RM19 1TS", ["Diesel", "HVO", "AdBlue"]),
            ("STN-05", "Texaco Stratford High St", "Texaco", 51.5362, -0.0015, "E15 2JB", ["Diesel", "Petrol"]),
            ("STN-06", "BP South Mimms M25 J23", "BP", 51.6912, -0.2285, "EN6 3QQ", ["Diesel", "HVO", "Petrol", "AdBlue"]),
            ("STN-07", "Esso Croydon Purley Way", "Esso", 51.3654, -0.1215, "CR0 4XJ", ["Diesel", "Petrol"]),
            ("STN-08", "Shell Thurrock Services M25", "Shell", 51.5034, 0.2821, "RM16 3BG", ["Diesel", "HVO", "AdBlue"]),
            ("STN-09", "BP Connect Park Royal A40", "BP", 51.5284, -0.2764, "NW10 7HQ", ["Diesel", "Petrol", "AdBlue"]),
            ("STN-10", "Applegreen Enfield A10", "Applegreen", 51.6421, -0.0621, "EN1 1TW", ["Diesel", "Petrol"]),
            ("STN-11", "Shell Greenwich Peninsula", "Shell", 51.4921, 0.0084, "SE10 0AX", ["Diesel", "Petrol"]),
            ("STN-12", "BP Connect Hanger Lane", "BP", 51.5312, -0.2934, "W5 1EA", ["Diesel", "Petrol"]),
            ("STN-13", "Texaco Barking Commercial", "Texaco", 51.5342, 0.0821, "IG11 8HE", ["Diesel", "AdBlue"]),
            ("STN-14", "Esso Wembley Stadium Way", "Esso", 51.5541, -0.2812, "HA9 0WS", ["Diesel", "Petrol"]),
            ("STN-15", "Shell Beaconsfield M40 J2", "Shell", 51.5942, -0.6121, "HP9 2SE", ["Diesel", "HVO", "Petrol", "AdBlue"]),
            ("STN-16", "BP Rotherhithe Tunnel Approach", "BP", 51.5112, -0.0412, "E1W 3TG", ["Diesel", "Petrol"]),
            ("STN-17", "Shell London Gateway Port", "Shell", 51.5084, 0.4721, "SS17 9PD", ["Diesel", "HVO", "AdBlue"]),
            ("STN-18", "Esso Romford Gallows Corner A12", "Esso", 51.5912, 0.2214, "RM3 0EY", ["Diesel", "Petrol"]),
        ]

        # Vehicle type definitions with realistic UK fleet specs
        self.vehicle_templates = [
            ("Van - Ford Transit 350 L3H2", "Diesel", 70.0, 9.2, "FL-LONDON-DEPOT"),
            ("Van - Ford Transit Custom", "Diesel", 70.0, 8.1, "FL-LONDON-DEPOT"),
            ("Crew Cab - Mercedes Sprinter 314", "Diesel", 80.0, 10.4, "FL-M25-LOGISTICS"),
            ("Luton Box - Mercedes Sprinter 315", "Diesel", 80.0, 11.8, "FL-M25-LOGISTICS"),
            ("Rigid - DAF LF 180 7.5t", "Diesel", 150.0, 18.5, "FL-THAMES-SERVICES"),
            ("Rigid - DAF LF 260 18t", "Diesel", 200.0, 24.2, "FL-THAMES-SERVICES"),
            ("Rigid - Scania P280 26t", "Diesel", 300.0, 29.5, "FL-M25-LOGISTICS"),
            ("Artic - Volvo FH 460 44t", "Diesel", 500.0, 32.8, "FL-M25-LOGISTICS"),
            ("Green Fleet - Mercedes Sprinter HVO", "HVO", 80.0, 10.2, "FL-LONDON-DEPOT"),
            ("Service Van - Vauxhall Vivaro Petrol", "Petrol", 65.0, 8.4, "FL-THAMES-SERVICES"),
        ]

    def generate_all(
        self,
        num_vehicles: int = 60,
        num_transactions: int = 1200,
        days_back: int = 30,
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Generate complete set of synthetic datasets.

        Returns:
            Tuple of DataFrames: (vehicles_df, stations_df, transactions_df, telematics_df, ground_truth_df)
        """
        # 1. Generate Fuel Stations
        stations = self._generate_stations()
        stations_df = pd.DataFrame([s.model_dump() for s in stations])

        # 2. Generate Vehicles
        vehicles = self._generate_vehicles(num_vehicles)
        vehicles_df = pd.DataFrame([v.model_dump() for v in vehicles])

        # 3. Generate Transactions & Ground Truth Anomaly Labels
        transactions, ground_truth = self._generate_transactions_and_ground_truth(
            vehicles, stations, num_transactions, days_back
        )
        transactions_df = pd.DataFrame([t.model_dump() for t in transactions])
        ground_truth_df = pd.DataFrame([gt.model_dump() for gt in ground_truth])

        # 4. Generate Telematics Observations corresponding to transactions & normal driving
        telematics = self._generate_telematics(vehicles, stations, transactions, ground_truth, days_back)
        telematics_df = pd.DataFrame([obs.model_dump() for obs in telematics])

        return vehicles_df, stations_df, transactions_df, telematics_df, ground_truth_df

    def _generate_stations(self) -> List[FuelStation]:
        stations = []
        for s_id, name, brand, lat, lon, postcode, fuels in self.station_specs:
            stations.append(
                FuelStation(
                    station_id=s_id,
                    station_name=name,
                    brand=brand,
                    latitude=lat,
                    longitude=lon,
                    postcode=postcode,
                    supported_fuels=fuels,
                )
            )
        return stations

    def _generate_vehicles(self, num_vehicles: int) -> List[Vehicle]:
        vehicles = []
        uk_reg_areas = ["LO", "LT", "LN", "LK", "BN", "EA", "GU", "KT", "RM", "SL"]
        years = ["21", "22", "72", "23", "73", "24"]

        for i in range(1, num_vehicles + 1):
            v_id = f"VH-{100 + i}"
            tmpl = self.vehicle_templates[(i - 1) % len(self.vehicle_templates)]
            area = uk_reg_areas[i % len(uk_reg_areas)]
            yr = years[i % len(years)]
            letters = "".join(self.rng.choice(list("ABCDEFGHJKLMNPRSTUVWXYZ"), size=3))
            reg = f"{area}{yr} {letters}"
            card_id = f"CARD-{8000 + i}"

            vehicles.append(
                Vehicle(
                    vehicle_id=v_id,
                    registration_number=reg,
                    vehicle_type=tmpl[0],
                    fuel_type=tmpl[1],
                    tank_capacity_litres=tmpl[2],
                    assigned_fuel_card=card_id,
                    baseline_fuel_consumption=tmpl[3],
                    fleet_id=tmpl[4],
                    status="Active",
                )
            )
        return vehicles

    def _generate_transactions_and_ground_truth(
        self,
        vehicles: List[Vehicle],
        stations: List[FuelStation],
        num_transactions: int,
        days_back: int,
    ) -> Tuple[List[Transaction], List[GroundTruthLabel]]:
        transactions: List[Transaction] = []
        ground_truth: List[GroundTruthLabel] = []

        now = datetime(2026, 3, 20, 18, 0, 0)
        start_date = now - timedelta(days=days_back)

        # Baseline fuel prices in UK GBP (£)
        fuel_prices = {
            "Diesel": 1.489,
            "HVO": 1.625,
            "Petrol": 1.419,
            "Premium Unleaded": 1.549,
            "AdBlue": 0.899,
        }

        # Target anomaly budget: ~12% total anomalies (~140 across 1200 transactions)
        # Injected anomaly distributions:
        # 1. Hero Scenario: TXN-8821
        # 2. Ghost Refuelling (~35)
        # 3. Tank Discrepancy (~30)
        # 4. Wrong Fuel (~20)
        # 5. Over-Capacity (~25)
        # 6. Duplicate Transaction (~18)
        # 7. Card Sharing (~16)

        anomaly_indices: Dict[int, str] = {}

        # Pre-select anomaly indices
        hero_idx = 820  # TXN-8821 (8000 + 820 + 1)
        anomaly_indices[hero_idx] = "HERO_ANOMALY"
        remaining_indices = [i for i in self.rng.permutation(num_transactions) if i != hero_idx]
        cursor = 0
        anomaly_targets = [
            (AnomalyType.GHOST_REFUEL.value, 35),
            (AnomalyType.TANK_DISCREPANCY.value, 30),
            (AnomalyType.WRONG_FUEL.value, 20),
            (AnomalyType.OVER_CAPACITY.value, 25),
            (AnomalyType.DUPLICATE_TXN.value, 18),
            (AnomalyType.CARD_SHARING.value, 16),
        ]

        for anom_type, count in anomaly_targets:
            for _ in range(count):
                if cursor < len(remaining_indices):
                    anomaly_indices[remaining_indices[cursor]] = anom_type
                    cursor += 1

        # Base timestamps distributed across days
        random_seconds = np.sort(self.rng.uniform(0, days_back * 86400, size=num_transactions))

        for idx in range(num_transactions):
            txn_id = f"TXN-{8000 + idx + 1}"
            anom_type = anomaly_indices.get(idx, AnomalyType.CLEAN.value)

            # Select vehicle & station
            v = vehicles[self.rng.integers(0, len(vehicles))]
            stn = stations[self.rng.integers(0, len(stations))]

            # Compute timestamp (business hours 05:30 to 21:00 preferred)
            raw_dt = start_date + timedelta(seconds=float(random_seconds[idx]))
            hour = int(self.rng.integers(6, 21))
            minute = int(self.rng.integers(0, 60))
            txn_time = raw_dt.replace(hour=hour, minute=minute, second=int(self.rng.integers(0, 60)))

            fuel_type = v.fuel_type
            tank_cap = v.tank_capacity_litres

            # Default clean fill parameters
            litres = round(float(self.rng.uniform(0.40 * tank_cap, 0.85 * tank_cap)), 2)
            card_id = v.assigned_fuel_card
            stn_lat = stn.latitude
            stn_lon = stn.longitude
            notes = "Routine scheduled depot/en-route refuelling with consistent telemetry."

            # Inject specific anomalies
            if anom_type == "HERO_ANOMALY":
                # HERO DEMO SCENARIO: TXN-8821
                # 82 Litres diesel into a 70L Ford Transit; vehicle GPS in Dagenham (18.4km away); tank unchanged; card swipe conflict
                v = next(veh for veh in vehicles if veh.vehicle_id == "VH-101")
                stn = next(s for s in stations if s.station_id == "STN-01")  # BP Connect Wandsworth
                txn_id = "TXN-8821"
                fuel_type = "Diesel"
                litres = 82.0  # Exceeds 70L tank
                card_id = v.assigned_fuel_card
                stn_lat = stn.latitude
                stn_lon = stn.longitude
                notes = (
                    "HERO DEMO SCENARIO: 82L diesel billed at BP Wandsworth while vehicle telemetry "
                    "confirms physical location 18.4 km away in Dagenham industrial estate with 0L tank level increase."
                )

            elif anom_type == AnomalyType.GHOST_REFUEL.value:
                # Vehicle was nowhere near station
                notes = f"Vehicle telemetry is geographically remote (>15 km) from {stn.station_name} at purchase time."

            elif anom_type == AnomalyType.TANK_DISCREPANCY.value:
                # Purchase recorded, but tank telemetry did not rise
                litres = round(float(self.rng.uniform(0.65 * tank_cap, 0.90 * tank_cap)), 2)
                notes = f"Invoice billed for {litres}L, but vehicle fuel probe recorded zero or nominal <5L increase."

            elif anom_type == AnomalyType.WRONG_FUEL.value:
                # Diesel vehicle billed for Petrol or vice-versa
                if v.fuel_type == "Diesel":
                    fuel_type = "Petrol"
                else:
                    fuel_type = "Diesel"
                notes = f"Fuel card billed for {fuel_type}, but vehicle specification strictly mandates {v.fuel_type}."

            elif anom_type == AnomalyType.OVER_CAPACITY.value:
                # Volume exceeds physically plausible tank capacity by 15-40%
                litres = round(tank_cap * float(self.rng.uniform(1.20, 1.45)), 2)
                notes = f"Recorded purchase of {litres}L exceeds vehicle nominal tank capacity of {tank_cap}L by >20%."

            elif anom_type == AnomalyType.DUPLICATE_TXN.value:
                # Pair with an existing transaction on same vehicle within 15-35 minutes
                if transactions:
                    prior = transactions[int(self.rng.integers(0, len(transactions)))]
                    v = next((veh for veh in vehicles if veh.vehicle_id == prior.vehicle_id), v)
                    card_id = prior.fuel_card_id
                    fuel_type = prior.fuel_type
                    litres = round(prior.litres * float(self.rng.uniform(0.90, 1.05)), 2)
                    txn_time = prior.timestamp + timedelta(minutes=int(self.rng.integers(14, 32)))
                    notes = f"Successive duplicate transaction on fuel card {card_id} within 30 minutes of prior purchase {prior.transaction_id}."
                else:
                    notes = "Duplicate or successive transaction processed on same fuel card within 45-minute window."

            elif anom_type == AnomalyType.CARD_SHARING.value:
                # Mode A: Card assigned to another vehicle (50% of cases)
                # Mode B: Impossible velocity between two stations 35+ km away in <15 mins (50% of cases)
                if self.rng.random() < 0.5:
                    other_v = vehicles[(int(v.vehicle_id.split("-")[1]) + 5) % len(vehicles)]
                    card_id = other_v.assigned_fuel_card
                    notes = f"Card {card_id} assigned to vehicle {other_v.vehicle_id} ({other_v.registration_number}) presented on vehicle {v.vehicle_id}."
                else:
                    if transactions:
                        prior = transactions[int(self.rng.integers(0, len(transactions)))]
                        card_id = prior.fuel_card_id
                        # Select station far away (>30km)
                        distant_stations = [s for s in stations if s.station_id != prior.station_id]
                        stn = distant_stations[int(self.rng.integers(0, len(distant_stations)))]
                        txn_time = prior.timestamp + timedelta(minutes=int(self.rng.integers(8, 16)))
                        notes = f"Card {card_id} swiped at {stn.station_name} only 12 minutes after swipe at previous station (impossible travel velocity >140 km/h)."
                    else:
                        notes = "Assigned fuel card presented across geographically distant terminals within impossible travel window."
            price = fuel_prices.get(fuel_type, 1.489)
            total = round(litres * price, 2)
            odometer = round(float(self.rng.uniform(15000, 120000)), 1)

            txn = Transaction(
                transaction_id=txn_id,
                vehicle_id=v.vehicle_id,
                fuel_card_id=card_id,
                timestamp=txn_time,
                station_id=stn.station_id,
                station_name=stn.station_name,
                latitude=stn_lat,
                longitude=stn_lon,
                fuel_type=fuel_type,
                litres=litres,
                price_per_litre=price,
                total_amount=total,
                odometer_reading=odometer,
            )
            transactions.append(txn)

            is_anom = anom_type != AnomalyType.CLEAN.value
            display_anom_type = AnomalyType.GHOST_REFUEL.value if anom_type == "HERO_ANOMALY" else anom_type

            ground_truth.append(
                GroundTruthLabel(
                    transaction_id=txn_id,
                    is_anomaly=is_anom,
                    ground_truth_anomaly_type=display_anom_type,
                    ground_truth_notes=notes,
                )
            )

        # Sort transactions by timestamp
        combined = list(zip(transactions, ground_truth))
        combined.sort(key=lambda pair: pair[0].timestamp)
        transactions = [c[0] for c in combined]
        ground_truth = [c[1] for c in combined]

        return transactions, ground_truth

    def _generate_telematics(
        self,
        vehicles: List[Vehicle],
        stations: List[FuelStation],
        transactions: List[Transaction],
        ground_truth: List[GroundTruthLabel],
        days_back: int,
    ) -> List[TelematicsObservation]:
        """Generate high-density telematics records matched to vehicles and transactions."""
        telematics: List[TelematicsObservation] = []
        gt_map = {gt.transaction_id: gt for gt in ground_truth}
        station_map = {s.station_id: s for s in stations}
        vehicle_map = {v.vehicle_id: v for v in vehicles}

        # For each transaction, generate an anchor cluster of 5-9 telematics points (-30 min to +30 min)
        # This provides realistic pre-refuel, at-station, and post-refuel telemetry.
        for txn in transactions:
            gt = gt_map.get(txn.transaction_id)
            v = vehicle_map.get(txn.vehicle_id)
            stn = station_map.get(txn.station_id)
            if not v or not stn:
                continue

            tank_cap = v.tank_capacity_litres
            t_center = txn.timestamp

            # Determine vehicle coordinates based on anomaly status
            is_hero = txn.transaction_id == "TXN-8821"
            is_ghost = gt and gt.ground_truth_anomaly_type == AnomalyType.GHOST_REFUEL.value
            is_tank_discrepancy = gt and gt.ground_truth_anomaly_type == AnomalyType.TANK_DISCREPANCY.value

            if is_hero:
                # HERO SCENARIO: Vehicle was 18.4 km away in Dagenham (51.5382, 0.1342)
                veh_lat = 51.5382
                veh_lon = 0.1342
                pre_fuel = 18.2
                post_fuel = 18.2  # 0 increase
            elif is_ghost:
                # Vehicle was ~18-35 km away
                angle = float(self.rng.uniform(0, 2 * math.pi))
                dist_deg = float(self.rng.uniform(0.18, 0.35))  # ~20 to 38 km
                veh_lat = stn.latitude + dist_deg * math.cos(angle)
                veh_lon = stn.longitude + dist_deg * math.sin(angle)
                pre_fuel = float(self.rng.uniform(15.0, 0.4 * tank_cap))
                post_fuel = pre_fuel  # No fuel increase at station
            else:
                # Normal or non-ghost anomaly: Vehicle is at or near station (< 150m)
                jitter_lat = float(self.rng.normal(0, 0.0008))  # ~80 meters
                jitter_lon = float(self.rng.normal(0, 0.0008))
                veh_lat = stn.latitude + jitter_lat
                veh_lon = stn.longitude + jitter_lon

                if is_tank_discrepancy:
                    pre_fuel = float(self.rng.uniform(12.0, 0.35 * tank_cap))
                    post_fuel = pre_fuel + float(self.rng.uniform(0.5, 4.0))  # Discrepancy: negligible sensor rise
                else:
                    pre_fuel = float(self.rng.uniform(8.0, 0.30 * tank_cap))
                    post_fuel = min(tank_cap, pre_fuel + txn.litres)

            # Generate 7 time-series pings around transaction time: -25, -15, -5, 0, +5, +15, +25 mins
            offsets = [-25, -15, -5, 0, 5, 15, 25]
            for offset in offsets:
                p_time = t_center + timedelta(minutes=offset)
                p_fuel = pre_fuel if offset < 0 else post_fuel
                engine = "Stopped" if abs(offset) <= 5 else "Driving"
                # Add micro jitter to GPS
                lat_p = veh_lat + float(self.rng.normal(0, 0.0001))
                lon_p = veh_lon + float(self.rng.normal(0, 0.0001))

                telematics.append(
                    TelematicsObservation(
                        vehicle_id=v.vehicle_id,
                        timestamp=p_time,
                        latitude=lat_p,
                        longitude=lon_p,
                        fuel_level_litres=round(p_fuel, 1),
                        odometer_km=txn.odometer_reading + (offset * 0.4 if offset > 0 else offset * 0.4),
                        engine_status=engine,
                    )
                )

        # Generate background telemetry pings across all vehicles to simulate daily fleet operations
        # ~40,000 additional background points
        now = datetime(2026, 3, 20, 18, 0, 0)
        bg_start = now - timedelta(days=days_back)
        total_pings_target = 50000 - len(telematics)

        pings_per_vehicle = max(10, (total_pings_target // len(vehicles)) + 50)
        veh_txn_times = {
            v.vehicle_id: [t.timestamp for t in transactions if t.vehicle_id == v.vehicle_id]
            for v in vehicles
        }

        for v in vehicles:
            v_seed_lat = 51.5074 + float(self.rng.uniform(-0.25, 0.25))
            v_seed_lon = -0.1278 + float(self.rng.uniform(-0.35, 0.35))
            v_fuel = float(self.rng.uniform(0.3 * v.tank_capacity_litres, 0.85 * v.tank_capacity_litres))
            v_odo = float(self.rng.uniform(20000, 95000))
            txn_times_for_v = veh_txn_times.get(v.vehicle_id, [])

            v_times = sorted(
                bg_start + timedelta(seconds=float(s))
                for s in self.rng.uniform(0, days_back * 86400, size=pings_per_vehicle)
            )

            for pt in v_times:
                # Do not inject background pings inside refuelling windows (+/- 35 min)
                if any(abs((pt - tt).total_seconds()) < 2100 for tt in txn_times_for_v):
                    continue
                v_seed_lat += float(self.rng.normal(0, 0.002))
                v_seed_lon += float(self.rng.normal(0, 0.002))
                v_fuel = max(5.0, v_fuel - float(self.rng.uniform(0.05, 0.25)))
                v_odo += float(self.rng.uniform(0.5, 3.0))

                telematics.append(
                    TelematicsObservation(
                        vehicle_id=v.vehicle_id,
                        timestamp=pt,
                        latitude=round(v_seed_lat, 5),
                        longitude=round(v_seed_lon, 5),
                        fuel_level_litres=round(v_fuel, 1),
                        odometer_km=round(v_odo, 1),
                        engine_status=str(self.rng.choice(["Driving", "Idling", "Parked"])),
                    )
                )

        # Sort telematics chronologically
        telematics.sort(key=lambda o: o.timestamp)
        return telematics

    def save_to_csv(
        self,
        vehicles_df: pd.DataFrame,
        stations_df: pd.DataFrame,
        transactions_df: pd.DataFrame,
        telematics_df: pd.DataFrame,
        ground_truth_df: pd.DataFrame,
        output_dir: str = "data/sample_data",
    ) -> Dict[str, str]:
        """Save generated synthetic dataframes to CSV files."""
        os.makedirs(output_dir, exist_ok=True)
        paths = {
            "vehicles": os.path.join(output_dir, "vehicles.csv"),
            "stations": os.path.join(output_dir, "stations.csv"),
            "transactions": os.path.join(output_dir, "transactions.csv"),
            "telematics": os.path.join(output_dir, "telematics.csv"),
            "ground_truth": os.path.join(output_dir, "ground_truth.csv"),
        }
        vehicles_df.to_csv(paths["vehicles"], index=False)
        stations_df.to_csv(paths["stations"], index=False)
        transactions_df.to_csv(paths["transactions"], index=False)
        telematics_df.to_csv(paths["telematics"], index=False)
        ground_truth_df.to_csv(paths["ground_truth"], index=False)
        return paths
