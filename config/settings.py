"""FleetSpend Intelligence - System Configuration & Policy Defaults.

Provides immutable system defaults and configurable audit policy definitions.
"""

from typing import Dict
from pydantic import BaseModel, Field


class PolicySettings(BaseModel):
    """Configurable thresholds and parameters for the detection and scoring engines."""

    # Distance threshold: max acceptable distance between vehicle GPS and fuel station
    max_station_distance_km: float = Field(
        default=2.0,
        description="Max acceptable distance in km between nearest vehicle telemetry and station",
    )

    # Time window for matching nearest telemetry observation
    telemetry_window_minutes: int = Field(
        default=30,
        description="Search window (+/- minutes) around transaction timestamp for telematics",
    )

    # Tank delta tolerance: expected vs observed volume discrepancy
    tank_discrepancy_tolerance_litres: float = Field(
        default=12.0,
        description="Allowable difference in litres between purchased fuel and observed tank delta (accounts for sensor float noise)",
    )

    # Over-capacity headroom factor (e.g., 1.05 allows 5% filler neck volume)
    capacity_headroom_factor: float = Field(
        default=1.05,
        description="Multiplier on nominal tank capacity before flagging over-capacity",
    )

    # Duplicate purchase time window
    duplicate_window_minutes: int = Field(
        default=60,
        description="Time window in minutes to flag duplicate or near-duplicate card purchases",
    )

    # Velocity threshold between consecutive card uses (implausible travel speed)
    card_sharing_speed_threshold_kmh: float = Field(
        default=120.0,
        description="Implausible travel speed in km/h indicating physical card sharing across vehicles",
    )

    # Rule Scoring Weights (0 to 100 scale)
    weight_location_mismatch: int = Field(default=30, description="Weight for GPS location mismatch")
    weight_tank_discrepancy: int = Field(default=30, description="Weight for tank level discrepancy")
    weight_fuel_type_mismatch: int = Field(default=30, description="Weight for incompatible fuel type")
    weight_capacity_violation: int = Field(default=30, description="Weight for purchase exceeding tank capacity")
    weight_duplicate_transaction: int = Field(default=30, description="Weight for duplicate card swipe")
    weight_card_sharing: int = Field(default=35, description="Weight for card sharing indicator")

    # Risk Score Thresholds
    threshold_low_max: int = Field(default=29, description="Upper bound for Low risk")
    threshold_medium_max: int = Field(default=59, description="Upper bound for Medium risk")
    threshold_high_max: int = Field(default=79, description="Upper bound for High risk")
    # 80-100 is Critical

    def get_weights_dict(self) -> Dict[str, int]:
        """Return mapping of rule_id to configured weight."""
        return {
            "RULE_LOCATION_MISMATCH": self.weight_location_mismatch,
            "RULE_TANK_DISCREPANCY": self.weight_tank_discrepancy,
            "RULE_FUEL_TYPE_MISMATCH": self.weight_fuel_type_mismatch,
            "RULE_CAPACITY_VIOLATION": self.weight_capacity_violation,
            "RULE_DUPLICATE_TXN": self.weight_duplicate_transaction,
            "RULE_CARD_SHARING": self.weight_card_sharing,
        }


DEFAULT_POLICY = PolicySettings()
