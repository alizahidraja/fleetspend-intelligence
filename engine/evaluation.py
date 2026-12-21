"""Evaluation Engine for FleetSpend Intelligence.

Measures detection quality against synthetic ground-truth anomaly labels:
- Precision, Recall, F1 Score, False Positive Rate (FPR), Accuracy
- Confusion Matrix breakdown (TP, FP, TN, FN)
- Granular per-anomaly-type detection rates
- Precision-Recall and Threshold Sensitivity curves
- Explicit disclaimer that metrics evaluate synthetic scenario recall, not real-world fraud rates
"""

from dataclasses import dataclass, field
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd


@dataclass
class AnomalyTypePerformance:
    """Detection performance breakdown for a specific injected anomaly category."""
    anomaly_type: str
    injected_count: int
    detected_count: int
    detection_rate_pct: float
    avg_risk_score: float


@dataclass
class ThresholdCurvePoint:
    """Metric values at a specific decision threshold."""
    threshold: int
    precision: float
    recall: float
    f1_score: float
    false_positive_rate: float
    flagged_count: int


@dataclass
class EvaluationSummary:
    """Complete evaluation report for a given policy and decision threshold."""
    decision_threshold: int
    total_evaluated: int
    ground_truth_anomalies: int
    ground_truth_clean: int
    flagged_as_anomaly: int

    # Confusion Matrix
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int

    # Performance Metrics
    precision: float
    recall: float
    f1_score: float
    false_positive_rate: float
    accuracy: float

    # Granular Category Performance
    category_performance: List[AnomalyTypePerformance] = field(default_factory=list)

    # Threshold Sweep Curve for Plotting
    threshold_curve: List[ThresholdCurvePoint] = field(default_factory=list)


class EvaluationEngine:
    """Evaluates audit detection outputs against isolated ground truth labels."""

    @staticmethod
    def evaluate(
        audit_df: pd.DataFrame,
        ground_truth_df: pd.DataFrame,
        decision_threshold: int = 30,
    ) -> EvaluationSummary:
        """Calculate precision, recall, F1, FPR, confusion matrix, and category breakdowns."""
        # Merge audit results with ground truth on transaction_id
        merged = pd.merge(
            audit_df[["transaction_id", "risk_score", "requires_investigation", "estimated_exposure", "primary_anomaly"]],
            ground_truth_df[["transaction_id", "is_anomaly", "ground_truth_anomaly_type"]],
            on="transaction_id",
            how="inner",
        )

        total = len(merged)
        gt_anomalies = int(merged["is_anomaly"].sum())
        gt_clean = total - gt_anomalies

        # Decision rule: flagged if risk_score >= decision_threshold
        merged["flagged"] = merged["risk_score"] >= decision_threshold
        flagged_count = int(merged["flagged"].sum())

        tp = int(((merged["flagged"]) & (merged["is_anomaly"])).sum())
        fp = int(((merged["flagged"]) & (~merged["is_anomaly"])).sum())
        tn = int(((~merged["flagged"]) & (~merged["is_anomaly"])).sum())
        fn = int(((~merged["flagged"]) & (merged["is_anomaly"])).sum())

        precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
        recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
        f1 = (
            round(2.0 * (precision * recall) / (precision + recall), 4)
            if (precision + recall) > 0
            else 0.0
        )
        fpr = round(fp / (fp + tn), 4) if (fp + tn) > 0 else 0.0
        accuracy = round((tp + tn) / total, 4) if total > 0 else 0.0

        # Granular Anomaly Type Breakdown
        category_perf: List[AnomalyTypePerformance] = []
        anom_subset = merged[merged["is_anomaly"]]

        for anom_type, group in anom_subset.groupby("ground_truth_anomaly_type"):
            injected = len(group)
            detected = int(group["flagged"].sum())
            rate = round((detected / injected) * 100.0, 1) if injected > 0 else 0.0
            avg_score = round(float(group["risk_score"].mean()), 1)

            category_perf.append(
                AnomalyTypePerformance(
                    anomaly_type=str(anom_type),
                    injected_count=injected,
                    detected_count=detected,
                    detection_rate_pct=rate,
                    avg_risk_score=avg_score,
                )
            )

        # Sort categories by detection rate descending
        category_perf.sort(key=lambda c: c.detection_rate_pct, reverse=True)

        # Threshold Sweep Curve (10 to 90 in steps of 5)
        curve_points: List[ThresholdCurvePoint] = []
        for t in range(10, 95, 5):
            t_flagged = merged["risk_score"] >= t
            t_tp = int(((t_flagged) & (merged["is_anomaly"])).sum())
            t_fp = int(((t_flagged) & (~merged["is_anomaly"])).sum())
            t_tn = int(((~t_flagged) & (~merged["is_anomaly"])).sum())
            t_fn = int(((~t_flagged) & (merged["is_anomaly"])).sum())

            p = round(t_tp / (t_tp + t_fp), 4) if (t_tp + t_fp) > 0 else 1.0
            r = round(t_tp / (t_tp + t_fn), 4) if (t_tp + t_fn) > 0 else 0.0
            f = round(2.0 * (p * r) / (p + r), 4) if (p + r) > 0 else 0.0
            rate_fp = round(t_fp / (t_fp + t_tn), 4) if (t_fp + t_tn) > 0 else 0.0

            curve_points.append(
                ThresholdCurvePoint(
                    threshold=t,
                    precision=p,
                    recall=r,
                    f1_score=f,
                    false_positive_rate=rate_fp,
                    flagged_count=int(t_flagged.sum()),
                )
            )

        return EvaluationSummary(
            decision_threshold=decision_threshold,
            total_evaluated=total,
            ground_truth_anomalies=gt_anomalies,
            ground_truth_clean=gt_clean,
            flagged_as_anomaly=flagged_count,
            true_positives=tp,
            false_positives=fp,
            true_negatives=tn,
            false_negatives=fn,
            precision=precision,
            recall=recall,
            f1_score=f1,
            false_positive_rate=fpr,
            accuracy=accuracy,
            category_performance=category_perf,
            threshold_curve=curve_points,
        )
