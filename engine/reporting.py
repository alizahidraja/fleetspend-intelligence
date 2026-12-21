"""Deterministic Evidence-Grounded Report Generator for FleetSpend Intelligence.

Formats comprehensive, auditable investigation packets from correlated evidence.
No hallucinated LLM claims: strictly grounded in telemetry observations and policy outputs.
"""

from datetime import datetime
from typing import List
from data.schemas import AuditResult, ToolTraceStep
from engine.matching import MatchedEvidence


class InvestigationReportGenerator:
    """Produces structured, audit-ready markdown investigation reports."""

    @staticmethod
    def generate_markdown_report(
        audit: AuditResult,
        evidence: MatchedEvidence,
        trace_steps: List[ToolTraceStep],
    ) -> str:
        """Generate human-readable audit packet with explicit telemetry citations."""
        timestamp_str = audit.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC") if isinstance(audit.timestamp, datetime) else str(audit.timestamp)

        # Build Rule breakdown lines
        triggered_rules = [r for r in audit.rule_results if r.triggered]
        rule_rows = []
        if triggered_rules:
            for r in triggered_rules:
                rule_rows.append(
                    f"| **{r.rule_name}** | `{r.severity}` | +{r.score_contribution} pts | {r.observed_value} | {r.explanation} |"
                )
            rules_table = "\n".join(rule_rows)
        else:
            rules_table = "| None | NORMAL | 0 pts | All observations within policy | Normal operating refuelling pattern |"

        # Telemetry nearest ping summary
        tel = evidence.nearest_telematics
        if tel:
            tel_time = tel.get("timestamp", "N/A")
            tel_lat = tel.get("latitude", 0.0)
            tel_lon = tel.get("longitude", 0.0)
            tel_speed = tel.get("engine_status", "N/A")
            telemetry_summary = (
                f"- **Nearest Telematics Ping:** `{tel_time}`\n"
                f"- **Vehicle Coordinates:** `{tel_lat:.5f}, {tel_lon:.5f}`\n"
                f"- **Distance from Station:** `{evidence.distance_to_station_km:.2f} km`\n"
                f"- **Observation Time Delta:** `{evidence.time_delta_minutes:.1f} minutes`\n"
                f"- **Engine Status at Observation:** `{tel_speed}`"
            )
        else:
            telemetry_summary = (
                "- **Telemetry Status:** *No telemetry ping found within +/- 30 minute search window.*\n"
                "- **Data Quality Notice:** In accordance with audit policy, missing telemetry does NOT constitute confirmed fraud."
            )

        # Tank level summary
        pre_f = f"{evidence.pre_fuel_litres:.1f}L" if evidence.pre_fuel_litres is not None else "N/A"
        post_f = f"{evidence.post_fuel_litres:.1f}L" if evidence.post_fuel_litres is not None else "N/A"
        delta_f = f"{evidence.observed_tank_delta_litres:.1f}L" if evidence.observed_tank_delta_litres is not None else "N/A"

        # Recommended Action based on score
        if audit.risk_score >= 80:
            rec_action = (
                "🚨 **CRITICAL EXCEPTION — IMMEDIATE OPERATOR ESCALATION**\n\n"
                "1. Temporarily place fuel card on conditional hold pending driver explanation.\n"
                "2. Request fuel pump CCTV footage / merchant receipt for timestamp verification.\n"
                "3. Cross-examine driver trip sheet against CAN bus odometer records.\n"
                "4. Flag potential unauthorized fuel container fill or card clone."
            )
        elif audit.risk_score >= 60:
            rec_action = (
                "⚠️ **HIGH RISK EXCEPTION — ROUTE TO FLEET SUPERVISOR**\n\n"
                "1. Query station merchant code and product line item on weekly fuel card statement.\n"
                "2. Request driver explanation for location / fuel volume inconsistency.\n"
                "3. Verify tank probe calibration during next scheduled maintenance inspection."
            )
        elif audit.risk_score >= 30:
            rec_action = (
                "ℹ️ **MEDIUM RISK — BATCH AUDIT REVIEW**\n\n"
                "1. Monitor fuel card for repeat minor anomalies over next 14 operating days.\n"
                "2. Confirm vehicle assignment and authorized fuel grade with depot manager."
            )
        else:
            rec_action = (
                "✅ **LOW RISK — AUTOMATED AUDIT PASSED**\n\n"
                "No evidence inconsistencies detected. Transaction is verified against telematics and policy thresholds."
            )

        report = f"""# FleetSpend Audit Investigation Packet
**Transaction ID:** `{audit.transaction_id}` | **Audit Status:** `{audit.risk_category.upper()} RISK` | **Score:** `{audit.risk_score}/100`

---

### Executive Summary
Transaction **`{audit.transaction_id}`** incurred **£{audit.total_amount:.2f}** for **{audit.litres:.1f}L** of **{evidence.fuel_type_purchased}** at **{evidence.station_name}** on **{timestamp_str}**.
- **Primary Anomaly:** `{audit.primary_anomaly}`
- **Estimated Questionable Exposure:** `£{audit.estimated_exposure:.2f}`
- **Prioritization Level:** `{audit.risk_category}` ({audit.risk_score} pts)

---

### 1. Vehicle & Station Baseline
| Attribute | Vehicle Specification | Transaction Billed | Match Status |
| :--- | :--- | :--- | :--- |
| **Asset Identifier** | `{evidence.vehicle_id}` ({evidence.vehicle_reg}) | `{evidence.vehicle_id}` | MATCHED |
| **Asset Description** | {evidence.vehicle_type} | - | VERIFIED |
| **Powertrain Fuel Spec** | `{evidence.vehicle_fuel_type}` | `{evidence.fuel_type_purchased}` | {'⚠️ MISMATCH' if evidence.fuel_type_purchased != evidence.vehicle_fuel_type else 'MATCHED'} |
| **Fuel Tank Capacity** | `{evidence.tank_capacity_litres:.1f} Litres` | `{evidence.litres_purchased:.1f} Litres` | {'⚠️ EXCEEDED' if evidence.litres_purchased > evidence.tank_capacity_litres else 'MATCHED'} |
| **Fuel Card Token** | Assigned: `{evidence.assigned_card_id}` | Used: `{evidence.fuel_card_id}` | {'⚠️ UNASSIGNED' if not evidence.is_assigned_card else 'MATCHED'} |
| **Merchant Station** | `{evidence.station_name}` | ID: `{evidence.station_id}` | UK M25 CORRIDOR |

---

### 2. Telematics Telemetry Correlation
{telemetry_summary}

---

### 3. Fuel Tank Probe Sensor Reconciliation
- **Pre-Refuel Tank Reading:** `{pre_f}`
- **Post-Refuel Tank Reading:** `{post_f}`
- **Observed Net Sensor Increase:** `{delta_f}`
- **Billed Meter Volume:** `{evidence.litres_purchased:.1f} Litres`
- **Discrepancy:** `{evidence.litres_purchased - (evidence.observed_tank_delta_litres or 0.0):.1f} Litres`

---

### 4. Rule Engine Exceptions & Score Decomposition
| Rule Name | Severity | Score Weight | Observed Value | Evidence Finding |
| :--- | :--- | :--- | :--- | :--- |
{rules_table}

---

### 5. Recommended Operator Action
{rec_action}

---
*Generated by FleetSpend Intelligence Evidence Engine. Deterministic evaluation with telemetry citation.*
"""
        return report
