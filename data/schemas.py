"""Pydantic data schemas and validation models for FleetSpend Intelligence."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class FuelType(str, Enum):
    DIESEL = "Diesel"
    HVO = "HVO"  # Hydrotreated Vegetable Oil (common in green UK fleets)
    PETROL = "Petrol"
    PREMIUM_UNLEADED = "Premium Unleaded"
    ADBLUE = "AdBlue"
    EV = "EV"


class VehicleStatus(str, Enum):
    ACTIVE = "Active"
    IN_SERVICE = "In-Service"
    MAINTENANCE = "Maintenance"


class EngineStatus(str, Enum):
    DRIVING = "Driving"
    IDLING = "Idling"
    STOPPED = "Stopped"
    PARKED = "Parked"


class AnomalyType(str, Enum):
    CLEAN = "Clean"
    GHOST_REFUEL = "Ghost Refuelling"
    TANK_DISCREPANCY = "Tank-Level Discrepancy"
    WRONG_FUEL = "Fuel-Type Mismatch"
    OVER_CAPACITY = "Over-Capacity Fill"
    DUPLICATE_TXN = "Duplicate Transaction"
    CARD_SHARING = "Card Sharing"


class RiskCategory(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class ReviewState(str, Enum):
    PENDING = "Pending Review"
    INVESTIGATING = "Under Investigation"
    RESOLVED_ACCEPTABLE = "Resolved - Acceptable"
    ESCALATED = "Escalated for Action"


class Vehicle(BaseModel):
    vehicle_id: str = Field(..., description="Unique vehicle identifier e.g. VH-101")
    registration_number: str = Field(..., description="UK Registration plate e.g. LO22 XPR")
    vehicle_type: str = Field(..., description="Model description e.g. Ford Transit 350")
    fuel_type: str = Field(..., description="Primary fuel type e.g. Diesel")
    tank_capacity_litres: float = Field(..., gt=0, description="Manufacturer tank capacity in litres")
    assigned_fuel_card: str = Field(..., description="Card assigned to vehicle e.g. CARD-801")
    baseline_fuel_consumption: float = Field(..., gt=0, description="Baseline L/100km")
    fleet_id: str = Field(..., description="Fleet division or depot identifier")
    status: str = Field(default="Active", description="Operating status")


class FuelStation(BaseModel):
    station_id: str = Field(..., description="Unique station ID")
    station_name: str = Field(..., description="Station brand and location")
    brand: str = Field(..., description="Shell, BP, Esso, Texaco, etc.")
    latitude: float = Field(..., description="GPS latitude")
    longitude: float = Field(..., description="GPS longitude")
    postcode: str = Field(..., description="UK postcode")
    supported_fuels: List[str] = Field(default_factory=lambda: ["Diesel", "Petrol"])


class Transaction(BaseModel):
    transaction_id: str = Field(..., description="Unique transaction ID e.g. TXN-8001")
    vehicle_id: str = Field(..., description="Vehicle ID associated with purchase")
    fuel_card_id: str = Field(..., description="Card used for transaction")
    timestamp: datetime = Field(..., description="ISO timestamp of purchase")
    station_id: str = Field(..., description="Station identifier")
    station_name: str = Field(..., description="Station name")
    latitude: float = Field(..., description="Station latitude")
    longitude: float = Field(..., description="Station longitude")
    fuel_type: str = Field(..., description="Fuel type purchased")
    litres: float = Field(..., gt=0, description="Volume in litres")
    price_per_litre: float = Field(..., gt=0, description="Price per litre in GBP (£)")
    total_amount: float = Field(..., gt=0, description="Total spend in GBP (£)")
    odometer_reading: float = Field(..., ge=0, description="Odometer in km entered at pump")


class TelematicsObservation(BaseModel):
    vehicle_id: str = Field(..., description="Vehicle identifier")
    timestamp: datetime = Field(..., description="Timestamp of telemetry ping")
    latitude: float = Field(..., description="Vehicle GPS latitude")
    longitude: float = Field(..., description="Vehicle GPS longitude")
    fuel_level_litres: float = Field(..., ge=0, description="Ultrasonic or CAN bus fuel level")
    odometer_km: float = Field(..., ge=0, description="ECU odometer reading")
    engine_status: str = Field(default="Driving", description="Engine operating state")


class GroundTruthLabel(BaseModel):
    """Ground truth metadata for synthetic anomaly evaluation.

    STRICTLY ISOLATED from the detection and scoring engines.
    """
    transaction_id: str
    is_anomaly: bool
    ground_truth_anomaly_type: str
    ground_truth_notes: str


class RuleResult(BaseModel):
    rule_id: str
    rule_name: str
    triggered: bool
    severity: str  # NONE, LOW, MEDIUM, HIGH, CRITICAL
    score_contribution: int
    observed_value: str
    expected_value: str
    explanation: str
    evidence: Dict[str, Any] = Field(default_factory=dict)


class ToolTraceStep(BaseModel):
    """Structured tool execution trace step for explainable investigations."""
    step_id: int
    tool_name: str
    input_summary: str
    output_summary: str
    execution_status: str  # SUCCESS, WARNING, FAILED
    duration_ms: float
    evidence_references: List[str] = Field(default_factory=list)


class AuditResult(BaseModel):
    """Comprehensive audit output for a single fuel transaction."""
    transaction_id: str
    vehicle_id: str
    fuel_card_id: str
    timestamp: datetime
    station_name: str
    litres: float
    total_amount: float
    risk_score: int  # 0 to 100
    risk_category: str  # Low, Medium, High, Critical
    requires_investigation: bool
    estimated_exposure: float
    primary_anomaly: str
    rule_results: List[RuleResult]
    matched_telemetry_distance_km: Optional[float] = None
    matched_telemetry_time_delta_min: Optional[float] = None
    observed_tank_delta_litres: Optional[float] = None
    data_quality_flags: List[str] = Field(default_factory=list)
