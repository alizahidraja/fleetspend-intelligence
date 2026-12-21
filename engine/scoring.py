"""Explainable Risk Scoring Engine for FleetSpend Intelligence.

Translates rule evaluation results into transparent, decomposable risk scores (0 to 100):
- Weighted sum of triggered detection rules
- Capped at 100 (prevents uncontrolled score inflation)
- Categorizes risk: Low (0-29), Medium (30-59), High (60-79), Critical (80-100)
- Computes estimated exposure under review (never premature savings claims)
- Decomposes every score into exact rule contributions
"""

from typing import List, Tuple
from config.settings import PolicySettings, DEFAULT_POLICY
from data.schemas import AuditResult, RiskCategory, RuleResult
from engine.matching import MatchedEvidence


class RiskScoringEngine:
    """Calculates transparent, fully explainable risk scores and audit outcomes."""

    def __init__(self, policy: PolicySettings = DEFAULT_POLICY):
        self.policy = policy

    def score_transaction(
        self,
        evidence: MatchedEvidence,
        rule_results: List[RuleResult],
    ) -> AuditResult:
        """Score a transaction based on rule results and return complete AuditResult."""
        raw_score = 0
        triggered_rules: List[RuleResult] = []

        for r in rule_results:
            if r.triggered:
                raw_score += r.score_contribution
                triggered_rules.append(r)

        # Cap score at 100
        risk_score = min(100, raw_score)

        # Classify risk category
        risk_category, requires_investigation = self._classify_risk(risk_score)

        # Calculate estimated exposure under review
        estimated_exposure = self._calculate_exposure(evidence, triggered_rules, risk_score)

        # Determine primary anomaly label
        primary_anomaly = self._determine_primary_anomaly(triggered_rules)

        return AuditResult(
            transaction_id=evidence.transaction_id,
            vehicle_id=evidence.vehicle_id,
            fuel_card_id=evidence.fuel_card_id,
            timestamp=evidence.timestamp,
            station_name=evidence.station_name,
            litres=evidence.litres_purchased,
            total_amount=evidence.total_amount,
            risk_score=risk_score,
            risk_category=risk_category.value,
            requires_investigation=requires_investigation,
            estimated_exposure=estimated_exposure,
            primary_anomaly=primary_anomaly,
            rule_results=rule_results,
            matched_telemetry_distance_km=evidence.distance_to_station_km,
            matched_telemetry_time_delta_min=evidence.time_delta_minutes,
            observed_tank_delta_litres=evidence.observed_tank_delta_litres,
            data_quality_flags=evidence.data_quality_flags,
        )

    def _classify_risk(self, score: int) -> Tuple[RiskCategory, bool]:
        """Classify score into standardized risk categories."""
        if score <= self.policy.threshold_low_max:
            return RiskCategory.LOW, False
        elif score <= self.policy.threshold_medium_max:
            return RiskCategory.MEDIUM, True
        elif score <= self.policy.threshold_high_max:
            return RiskCategory.HIGH, True
        else:
            return RiskCategory.CRITICAL, True

    def _calculate_exposure(
        self,
        evidence: MatchedEvidence,
        triggered_rules: List[RuleResult],
        risk_score: int,
    ) -> float:
        """Estimate the questionable financial exposure under review.

        Uses evidence-grounded proportional calculations:
        - If ghost refuel or card sharing: 100% of transaction amount is questioned.
        - If tank discrepancy: questioned amount equals unverified litres * price per litre.
        - If over-capacity: questioned amount equals excess litres over nominal capacity * price per litre.
        - Otherwise: proportional to risk score.
        """
        if not triggered_rules or risk_score < 30:
            return 0.0

        total = evidence.total_amount
        unit_price = total / max(0.1, evidence.litres_purchased)

        rule_ids = {r.rule_id for r in triggered_rules}

        # Ghost refuelling or card sharing implies entire fill is suspicious
        if "RULE_LOCATION_MISMATCH" in rule_ids or "RULE_CARD_SHARING" in rule_ids:
            return round(total, 2)

        # Tank discrepancy exposure = volume that did not enter tank
        if "RULE_TANK_DISCREPANCY" in rule_ids and evidence.observed_tank_delta_litres is not None:
            discrepancy = max(0.0, evidence.litres_purchased - evidence.observed_tank_delta_litres)
            return round(min(total, discrepancy * unit_price), 2)

        # Over-capacity exposure = excess volume over nominal tank limit
        if "RULE_CAPACITY_VIOLATION" in rule_ids:
            excess = max(0.0, evidence.litres_purchased - evidence.tank_capacity_litres)
            return round(min(total, excess * unit_price), 2)

        # Default: proportional to risk weight
        return round(total * (risk_score / 100.0), 2)

    def _determine_primary_anomaly(self, triggered_rules: List[RuleResult]) -> str:
        """Select the highest severity rule as the primary anomaly label."""
        if not triggered_rules:
            return "Clean"

        severity_rank = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1, "NONE": 0}
        sorted_rules = sorted(
            triggered_rules,
            key=lambda r: (severity_rank.get(r.severity, 0), r.score_contribution),
            reverse=True,
        )
        return sorted_rules[0].rule_name
