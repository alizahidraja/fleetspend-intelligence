"""Configurable Detection Rule Engine for Fuel Transaction Auditing.

Implements 6 distinct, explainable anomaly detection rules:
1. Location Mismatch (spatial GPS vs station)
2. Tank-Level Discrepancy (CAN/ultrasonic sensor vs pump meter)
3. Fuel-Type Mismatch (fuel grade compatibility)
4. Capacity Violation (volume exceeding physical tank limits)
5. Duplicate Transaction (rapid successive card swipes)
6. Card-Sharing Indicator (cross-vehicle usage or velocity impossibility)
"""

from typing import List, Protocol
from config.settings import PolicySettings, DEFAULT_POLICY
from data.schemas import RuleResult
from engine.matching import MatchedEvidence


class Rule(Protocol):
    """Protocol for detection rules."""
    rule_id: str
    rule_name: str

    def evaluate(self, evidence: MatchedEvidence, policy: PolicySettings) -> RuleResult:
        ...


class LocationMismatchRule:
    """Flags when vehicle telematics is physically distant from the fuel station at purchase time."""

    rule_id = "RULE_LOCATION_MISMATCH"
    rule_name = "GPS Location Mismatch"

    def evaluate(self, evidence: MatchedEvidence, policy: PolicySettings) -> RuleResult:
        dist = evidence.distance_to_station_km
        threshold = policy.max_station_distance_km

        if dist is None:
            # Missing telemetry is recorded as evidence limitation, not fraud
            return RuleResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                triggered=False,
                severity="NONE",
                score_contribution=0,
                observed_value="No telemetry in search window",
                expected_value=f"<= {threshold} km",
                explanation="No telematics observation found within matching window; spatial presence unverified.",
                evidence={"data_quality_note": "Missing telemetry prevents positive location confirmation."},
            )

        triggered = dist > threshold
        severity = "NONE"
        score = policy.weight_location_mismatch if triggered else 0

        if triggered:
            if dist > 15.0:
                severity = "CRITICAL"
            elif dist > 5.0:
                severity = "HIGH"
            else:
                severity = "MEDIUM"
            explanation = (
                f"Vehicle GPS observation was {dist:.1f} km from {evidence.station_name} "
                f"at purchase time (policy limit: {threshold:.1f} km)."
            )
        else:
            explanation = f"Vehicle confirmed at fuel station ({dist:.2f} km, within {threshold:.1f} km threshold)."

        return RuleResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            triggered=triggered,
            severity=severity,
            score_contribution=score,
            observed_value=f"{dist:.1f} km",
            expected_value=f"<= {threshold:.1f} km",
            explanation=explanation,
            evidence={
                "distance_km": dist,
                "threshold_km": threshold,
                "station_name": evidence.station_name,
                "nearest_telemetry": evidence.nearest_telematics,
            },
        )


class TankDiscrepancyRule:
    """Compares billed fuel volume against physical fuel tank probe delta."""

    rule_id = "RULE_TANK_DISCREPANCY"
    rule_name = "Tank-Level Sensor Discrepancy"

    def evaluate(self, evidence: MatchedEvidence, policy: PolicySettings) -> RuleResult:
        delta = evidence.observed_tank_delta_litres
        purchased = evidence.litres_purchased
        tolerance = policy.tank_discrepancy_tolerance_litres

        if delta is None:
            return RuleResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                triggered=False,
                severity="NONE",
                score_contribution=0,
                observed_value="No tank sensor readings",
                expected_value=f"Delta ~ {purchased:.1f}L (+/- {tolerance}L)",
                explanation="Pre/post refuel tank readings unavailable in observation window.",
                evidence={"data_quality_note": "Tank probe reading missing"},
            )

        # Expected delta should roughly match litres purchased (accounting for sensor lag/tolerance)
        discrepancy = purchased - delta
        triggered = discrepancy > tolerance
        severity = "NONE"
        score = policy.weight_tank_discrepancy if triggered else 0

        if triggered:
            if discrepancy > 35.0 or delta <= 3.0:
                severity = "CRITICAL"
            elif discrepancy > 20.0:
                severity = "HIGH"
            else:
                severity = "MEDIUM"

            explanation = (
                f"Purchased {purchased:.1f}L fuel, but vehicle tank sensor recorded an increase of "
                f"only {delta:.1f}L (discrepancy: {discrepancy:.1f}L exceeds {tolerance:.1f}L tolerance)."
            )
        else:
            explanation = (
                f"Tank sensor increase ({delta:.1f}L) is consistent with billed purchase ({purchased:.1f}L "
                f"within {tolerance:.1f}L sensor tolerance)."
            )

        return RuleResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            triggered=triggered,
            severity=severity,
            score_contribution=score,
            observed_value=f"Sensor +{delta:.1f}L (Billed: {purchased:.1f}L)",
            expected_value=f"+{purchased:.1f}L (+/- {tolerance:.1f}L)",
            explanation=explanation,
            evidence={
                "purchased_litres": purchased,
                "observed_tank_delta": delta,
                "discrepancy_litres": round(discrepancy, 1),
                "tolerance_litres": tolerance,
                "pre_fuel_litres": evidence.pre_fuel_litres,
                "post_fuel_litres": evidence.post_fuel_litres,
            },
        )


class FuelTypeMismatchRule:
    """Verifies that purchased fuel grade matches engine specifications."""

    rule_id = "RULE_FUEL_TYPE_MISMATCH"
    rule_name = "Fuel-Type Engine Compatibility"

    def evaluate(self, evidence: MatchedEvidence, policy: PolicySettings) -> RuleResult:
        purchased_fuel = evidence.fuel_type_purchased
        vehicle_fuel = evidence.vehicle_fuel_type

        # Check compatibility: HVO is compatible with Diesel engines; Petrol and Diesel are incompatible
        is_compatible = False
        if purchased_fuel.lower() == vehicle_fuel.lower():
            is_compatible = True
        elif vehicle_fuel.lower() == "diesel" and purchased_fuel.lower() in ["diesel", "hvo", "adblue"]:
            is_compatible = True
        elif vehicle_fuel.lower() == "hvo" and purchased_fuel.lower() in ["hvo", "diesel"]:
            is_compatible = True

        triggered = not is_compatible
        severity = "NONE"
        score = policy.weight_fuel_type_mismatch if triggered else 0

        if triggered:
            severity = "CRITICAL" if ("petrol" in purchased_fuel.lower() and "diesel" in vehicle_fuel.lower()) or \
                                      ("diesel" in purchased_fuel.lower() and "petrol" in vehicle_fuel.lower()) else "HIGH"
            explanation = (
                f"Fuel card charged for {purchased_fuel}, but vehicle specification strictly mandates {vehicle_fuel}."
            )
        else:
            explanation = f"Purchased fuel grade ({purchased_fuel}) matches vehicle powertrain specification ({vehicle_fuel})."

        return RuleResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            triggered=triggered,
            severity=severity,
            score_contribution=score,
            observed_value=purchased_fuel,
            expected_value=vehicle_fuel,
            explanation=explanation,
            evidence={
                "purchased_fuel": purchased_fuel,
                "vehicle_fuel": vehicle_fuel,
                "vehicle_type": evidence.vehicle_type,
            },
        )


class CapacityViolationRule:
    """Detects transactions where billed volume exceeds physical tank capacity."""

    rule_id = "RULE_CAPACITY_VIOLATION"
    rule_name = "Tank Capacity Exceeded"

    def evaluate(self, evidence: MatchedEvidence, policy: PolicySettings) -> RuleResult:
        purchased = evidence.litres_purchased
        capacity = evidence.tank_capacity_litres
        headroom = policy.capacity_headroom_factor
        max_allowable = capacity * headroom

        triggered = purchased > max_allowable
        severity = "NONE"
        score = policy.weight_capacity_violation if triggered else 0

        if triggered:
            excess_litres = round(purchased - capacity, 1)
            pct_over = round(((purchased / capacity) - 1.0) * 100.0, 1)
            severity = "CRITICAL" if pct_over > 15.0 else "HIGH"
            explanation = (
                f"Recorded fuel volume of {purchased:.1f}L exceeds nominal tank capacity of {capacity:.1f}L "
                f"by {excess_litres}L (+{pct_over}% above OEM tank capacity)."
            )
        else:
            explanation = f"Volume {purchased:.1f}L is within physical tank capacity ({capacity:.1f}L)."

        return RuleResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            triggered=triggered,
            severity=severity,
            score_contribution=score,
            observed_value=f"{purchased:.1f}L",
            expected_value=f"<= {capacity:.1f}L (+5% headroom)",
            explanation=explanation,
            evidence={
                "purchased_litres": purchased,
                "nominal_capacity_litres": capacity,
                "headroom_factor": headroom,
            },
        )


class DuplicateTransactionRule:
    """Identifies suspicious repeat transactions on the same card within a tight window."""

    rule_id = "RULE_DUPLICATE_TXN"
    rule_name = "Rapid Duplicate Card Transaction"

    def evaluate(self, evidence: MatchedEvidence, policy: PolicySettings) -> RuleResult:
        prev_txn = evidence.previous_card_txn
        time_delta_min = evidence.time_since_prev_card_txn_min
        threshold_min = policy.duplicate_window_minutes

        if prev_txn is None or time_delta_min is None:
            return RuleResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                triggered=False,
                severity="NONE",
                score_contribution=0,
                observed_value="No prior card usage in history",
                expected_value=f"> {threshold_min} min",
                explanation="No preceding card transaction found for comparison.",
                evidence={},
            )

        triggered = time_delta_min <= threshold_min
        severity = "NONE"
        score = policy.weight_duplicate_transaction if triggered else 0

        if triggered:
            severity = "HIGH" if time_delta_min < 20 else "MEDIUM"
            prev_id = prev_txn.get("transaction_id", "UNKNOWN")
            explanation = (
                f"Fuel card {evidence.fuel_card_id} was used again only {time_delta_min:.1f} minutes after "
                f"prior transaction {prev_id} (threshold: {threshold_min} min)."
            )
        else:
            explanation = f"Prior card transaction occurred {time_delta_min:.1f} minutes earlier (exceeds {threshold_min}m threshold)."

        return RuleResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            triggered=triggered,
            severity=severity,
            score_contribution=score,
            observed_value=f"{time_delta_min:.1f} min gap",
            expected_value=f"> {threshold_min} min gap",
            explanation=explanation,
            evidence={
                "time_delta_minutes": time_delta_min,
                "previous_transaction_id": prev_txn.get("transaction_id"),
                "threshold_minutes": threshold_min,
            },
        )


class CardSharingRule:
    """Detects card misuse across multiple vehicles or physically impossible travel velocity."""

    rule_id = "RULE_CARD_SHARING"
    rule_name = "Card-Sharing & Impossible Velocity"

    def evaluate(self, evidence: MatchedEvidence, policy: PolicySettings) -> RuleResult:
        speed = evidence.implied_speed_kmh
        threshold_speed = policy.card_sharing_speed_threshold_kmh
        is_assigned = evidence.is_assigned_card

        reasons = []
        triggered = False
        severity = "NONE"

        # Check 1: Card assignment mismatch
        if not is_assigned:
            triggered = True
            reasons.append(f"Card {evidence.fuel_card_id} is assigned to a different vehicle (expected: {evidence.assigned_card_id}).")

        # Check 2: Physical impossibility (velocity between consecutive card presentations)
        if speed is not None and speed > threshold_speed:
            triggered = True
            reasons.append(
                f"Implied transit speed between successive card uses was {speed:.1f} km/h "
                f"(distance: {evidence.dist_from_prev_station_km:.1f} km in {evidence.time_since_prev_card_txn_min:.1f} min, max threshold: {threshold_speed:.1f} km/h)."
            )

        score = policy.weight_card_sharing if triggered else 0

        if triggered:
            severity = "CRITICAL" if (speed is not None and speed > threshold_speed) else "HIGH"
            explanation = " ".join(reasons)
        else:
            speed_str = f"{speed:.1f} km/h" if speed is not None else "N/A"
            explanation = f"Card assignment verified and inter-station transit velocity is normal ({speed_str})."

        return RuleResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            triggered=triggered,
            severity=severity,
            score_contribution=score,
            observed_value=f"Speed: {speed:.1f} km/h" if speed is not None else ("Unassigned Card" if not is_assigned else "Normal"),
            expected_value=f"<= {threshold_speed:.1f} km/h on assigned vehicle",
            explanation=explanation,
            evidence={
                "is_assigned_card": is_assigned,
                "assigned_card_id": evidence.assigned_card_id,
                "presented_card_id": evidence.fuel_card_id,
                "implied_speed_kmh": speed,
                "speed_threshold_kmh": threshold_speed,
            },
        )


ALL_RULES: List[Rule] = [
    LocationMismatchRule(),
    TankDiscrepancyRule(),
    FuelTypeMismatchRule(),
    CapacityViolationRule(),
    DuplicateTransactionRule(),
    CardSharingRule(),
]


class DetectionRuleEngine:
    """Evaluates all rules against matched evidence packets."""

    def __init__(self, policy: PolicySettings = DEFAULT_POLICY, rules: List[Rule] = None):
        self.policy = policy
        self.rules = rules or ALL_RULES

    def evaluate(self, evidence: MatchedEvidence) -> List[RuleResult]:
        """Evaluate all active rules on a transaction's correlated evidence."""
        return [rule.evaluate(evidence, self.policy) for rule in self.rules]
