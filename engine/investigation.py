"""Investigation Orchestrator and Tool Trace Engine.

Executes deterministic, inspectable diagnostic tools in sequence:
- lookup_transaction()
- lookup_vehicle()
- verify_station_location()
- get_nearest_telematics()
- compare_tank_levels()
- inspect_card_history()
- evaluate_fuel_policy()
- generate_investigation_report()

Captures execution metrics, tool input/output summaries, and citations.
"""

import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
import pandas as pd

from config.settings import PolicySettings, DEFAULT_POLICY
from data.schemas import AuditResult, ToolTraceStep
from engine.matching import MatchedEvidence, TelematicsMatchingEngine
from engine.reporting import InvestigationReportGenerator
from engine.rules import DetectionRuleEngine
from engine.scoring import RiskScoringEngine


@dataclass
class InvestigationSession:
    """Complete diagnostic output of an orchestrated anomaly investigation."""
    transaction_id: str
    audit_result: AuditResult
    evidence: MatchedEvidence
    trace_steps: List[ToolTraceStep]
    investigation_report: str
    recommended_action: str


class InvestigationOrchestrator:
    """Coordinates deterministic diagnostic tools into an auditable investigation workflow."""

    def __init__(
        self,
        vehicles_df: pd.DataFrame,
        stations_df: pd.DataFrame,
        transactions_df: pd.DataFrame,
        telematics_df: pd.DataFrame,
        policy: PolicySettings = DEFAULT_POLICY,
    ):
        self.policy = policy
        self.vehicles_df = vehicles_df
        self.stations_df = stations_df
        self.transactions_df = transactions_df
        self.telematics_df = telematics_df

        self.matching_engine = TelematicsMatchingEngine(vehicles_df, stations_df, telematics_df, policy)
        self.rule_engine = DetectionRuleEngine(policy)
        self.scoring_engine = RiskScoringEngine(policy)

    def run_investigation(self, transaction_id: str) -> Optional[InvestigationSession]:
        """Execute full deterministic investigation pipeline with structured tool trace."""
        trace_steps: List[ToolTraceStep] = []
        step_id = 1

        # Tool 1: lookup_transaction
        t0 = time.perf_counter()
        txn_matches = self.transactions_df[self.transactions_df["transaction_id"] == transaction_id]
        if txn_matches.empty:
            return None
        txn_dict = txn_matches.iloc[0].to_dict()
        dur = (time.perf_counter() - t0) * 1000.0

        trace_steps.append(
            ToolTraceStep(
                step_id=step_id,
                tool_name="lookup_transaction",
                input_summary=f"transaction_id='{transaction_id}'",
                output_summary=f"Found txn for vehicle {txn_dict['vehicle_id']} at {txn_dict['station_name']} ({txn_dict['litres']}L, £{txn_dict['total_amount']})",
                execution_status="SUCCESS",
                duration_ms=round(dur, 2),
                evidence_references=[f"transactions.csv:transaction_id={transaction_id}"],
            )
        )
        step_id += 1

        # Tool 2: lookup_vehicle
        t0 = time.perf_counter()
        v_id = str(txn_dict["vehicle_id"])
        v_matches = self.vehicles_df[self.vehicles_df["vehicle_id"] == v_id]
        v_dict = v_matches.iloc[0].to_dict() if not v_matches.empty else {}
        dur = (time.perf_counter() - t0) * 1000.0

        trace_steps.append(
            ToolTraceStep(
                step_id=step_id,
                tool_name="lookup_vehicle",
                input_summary=f"vehicle_id='{v_id}'",
                output_summary=f"Reg: {v_dict.get('registration_number')}, Model: {v_dict.get('vehicle_type')}, Fuel: {v_dict.get('fuel_type')}, Tank: {v_dict.get('tank_capacity_litres')}L",
                execution_status="SUCCESS" if v_dict else "WARNING",
                duration_ms=round(dur, 2),
                evidence_references=[f"vehicles.csv:vehicle_id={v_id}"],
            )
        )
        step_id += 1

        # Tool 3: verify_station_location
        t0 = time.perf_counter()
        stn_id = str(txn_dict["station_id"])
        stn_matches = self.stations_df[self.stations_df["station_id"] == stn_id]
        stn_dict = stn_matches.iloc[0].to_dict() if not stn_matches.empty else {}
        dur = (time.perf_counter() - t0) * 1000.0

        trace_steps.append(
            ToolTraceStep(
                step_id=step_id,
                tool_name="verify_station_location",
                input_summary=f"station_id='{stn_id}', coords=({txn_dict['latitude']}, {txn_dict['longitude']})",
                output_summary=f"Station verified: {stn_dict.get('station_name')} ({stn_dict.get('postcode')})",
                execution_status="SUCCESS" if stn_dict else "WARNING",
                duration_ms=round(dur, 2),
                evidence_references=[f"stations.csv:station_id={stn_id}"],
            )
        )
        step_id += 1

        # Tool 4: get_nearest_telematics & Haversine distance
        t0 = time.perf_counter()
        evidence = self.matching_engine.correlate_transaction(txn_dict, all_transactions_df=self.transactions_df)
        dur = (time.perf_counter() - t0) * 1000.0

        nearest = evidence.nearest_telematics
        tel_status = "SUCCESS" if nearest else "WARNING"
        tel_summary = (
            f"Nearest ping at {nearest.get('timestamp')} (delta: {evidence.time_delta_minutes}m), distance to station: {evidence.distance_to_station_km:.2f} km"
            if nearest
            else "No telematics pings located within +/- 30m window"
        )

        trace_steps.append(
            ToolTraceStep(
                step_id=step_id,
                tool_name="get_nearest_telematics",
                input_summary=f"vehicle_id='{v_id}', timestamp='{txn_dict['timestamp']}', window={self.policy.telemetry_window_minutes}m",
                output_summary=tel_summary,
                execution_status=tel_status,
                duration_ms=round(dur, 2),
                evidence_references=[f"telematics.csv:vehicle_id={v_id}"],
            )
        )
        step_id += 1

        # Tool 5: compare_tank_levels
        t0 = time.perf_counter()
        dur = (time.perf_counter() - t0) * 1000.0
        tank_summary = (
            f"Pre-fill: {evidence.pre_fuel_litres}L, Post-fill: {evidence.post_fuel_litres}L, Net Delta: {evidence.observed_tank_delta_litres}L (Billed: {evidence.litres_purchased}L)"
            if evidence.observed_tank_delta_litres is not None
            else "Tank sensor readings incomplete across observation window"
        )

        trace_steps.append(
            ToolTraceStep(
                step_id=step_id,
                tool_name="compare_tank_levels",
                input_summary=f"vehicle_id='{v_id}', billed_litres={evidence.litres_purchased}L",
                output_summary=tank_summary,
                execution_status="SUCCESS" if evidence.observed_tank_delta_litres is not None else "WARNING",
                duration_ms=round(dur, 2),
                evidence_references=["telematics.csv:fuel_level_litres"],
            )
        )
        step_id += 1

        # Tool 6: inspect_card_history
        t0 = time.perf_counter()
        dur = (time.perf_counter() - t0) * 1000.0
        prev_card = evidence.previous_card_txn
        card_summary = (
            f"Prev usage {evidence.time_since_prev_card_txn_min}m prior at {prev_card.get('station_name')}, implied speed: {evidence.implied_speed_kmh} km/h"
            if prev_card
            else "No preceding card swipes found in history"
        )

        trace_steps.append(
            ToolTraceStep(
                step_id=step_id,
                tool_name="inspect_card_history",
                input_summary=f"fuel_card_id='{evidence.fuel_card_id}'",
                output_summary=card_summary,
                execution_status="SUCCESS",
                duration_ms=round(dur, 2),
                evidence_references=[f"transactions.csv:fuel_card_id={evidence.fuel_card_id}"],
            )
        )
        step_id += 1

        # Tool 7: evaluate_fuel_policy
        t0 = time.perf_counter()
        rule_results = self.rule_engine.evaluate(evidence)
        audit_result = self.scoring_engine.score_transaction(evidence, rule_results)
        dur = (time.perf_counter() - t0) * 1000.0

        triggered_names = [r.rule_name for r in rule_results if r.triggered]
        trig_summary = (
            f"Score: {audit_result.risk_score}/100 ({audit_result.risk_category}). Triggered rules: {', '.join(triggered_names)}"
            if triggered_names
            else f"Score: {audit_result.risk_score}/100 ({audit_result.risk_category}). All policy rules passed cleanly."
        )

        trace_steps.append(
            ToolTraceStep(
                step_id=step_id,
                tool_name="evaluate_fuel_policy",
                input_summary="MatchedEvidence packet against Active PolicySettings",
                output_summary=trig_summary,
                execution_status="SUCCESS",
                duration_ms=round(dur, 2),
                evidence_references=[f"rules:{r.rule_id}" for r in rule_results if r.triggered],
            )
        )
        step_id += 1

        # Tool 8: generate_investigation_report
        t0 = time.perf_counter()
        report_md = InvestigationReportGenerator.generate_markdown_report(audit_result, evidence, trace_steps)
        dur = (time.perf_counter() - t0) * 1000.0

        trace_steps.append(
            ToolTraceStep(
                step_id=step_id,
                tool_name="generate_investigation_report",
                input_summary="AuditResult + Evidence + ToolTrace",
                output_summary=f"Audit packet compiled ({len(report_md)} chars) with evidence citations",
                execution_status="SUCCESS",
                duration_ms=round(dur, 2),
                evidence_references=["InvestigationReportGenerator:markdown"],
            )
        )

        rec_action = (
            "Escalate to Fleet Supervisor & Request Pump CCTV"
            if audit_result.risk_score >= 60
            else ("Review in next routine audit batch" if audit_result.risk_score >= 30 else "Close as acceptable")
        )

        return InvestigationSession(
            transaction_id=transaction_id,
            audit_result=audit_result,
            evidence=evidence,
            trace_steps=trace_steps,
            investigation_report=report_md,
            recommended_action=rec_action,
        )
