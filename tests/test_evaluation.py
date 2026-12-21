"""Unit tests for Evaluation Engine and Metric Integrity."""

import pandas as pd
import pytest

from engine.evaluation import EvaluationEngine


def test_evaluation_metrics_confusion_matrix():
    """Verify confusion matrix and metrics calculation on controlled synthetic predictions."""
    audit_data = [
        {"transaction_id": "TXN-01", "risk_score": 85, "requires_investigation": True, "estimated_exposure": 100.0, "primary_anomaly": "Ghost Refuel"},
        {"transaction_id": "TXN-02", "risk_score": 75, "requires_investigation": True, "estimated_exposure": 80.0, "primary_anomaly": "Tank Discrepancy"},
        {"transaction_id": "TXN-03", "risk_score": 10, "requires_investigation": False, "estimated_exposure": 0.0, "primary_anomaly": "Clean"},
        {"transaction_id": "TXN-04", "risk_score": 0, "requires_investigation": False, "estimated_exposure": 0.0, "primary_anomaly": "Clean"},
        {"transaction_id": "TXN-05", "risk_score": 55, "requires_investigation": True, "estimated_exposure": 50.0, "primary_anomaly": "Duplicate"},
    ]
    audit_df = pd.DataFrame(audit_data)

    gt_data = [
        {"transaction_id": "TXN-01", "is_anomaly": True, "ground_truth_anomaly_type": "Ghost Refuelling"},  # TP
        {"transaction_id": "TXN-02", "is_anomaly": True, "ground_truth_anomaly_type": "Tank-Level Discrepancy"},  # TP
        {"transaction_id": "TXN-03", "is_anomaly": False, "ground_truth_anomaly_type": "Clean"},  # TN
        {"transaction_id": "TXN-04", "is_anomaly": True, "ground_truth_anomaly_type": "Over-Capacity Fill"},  # FN (score 0 < 30)
        {"transaction_id": "TXN-05", "is_anomaly": False, "ground_truth_anomaly_type": "Clean"},  # FP (score 55 >= 30)
    ]
    gt_df = pd.DataFrame(gt_data)

    summary = EvaluationEngine.evaluate(audit_df, gt_df, decision_threshold=30)

    # TP = 2 (TXN-01, TXN-02)
    # FP = 1 (TXN-05)
    # TN = 1 (TXN-03)
    # FN = 1 (TXN-04)
    assert summary.true_positives == 2
    assert summary.false_positives == 1
    assert summary.true_negatives == 1
    assert summary.false_negatives == 1

    # Precision = 2 / (2 + 1) = 0.6667
    assert round(summary.precision, 2) == 0.67

    # Recall = 2 / (2 + 1) = 0.6667
    assert round(summary.recall, 2) == 0.67

    # F1 = 0.6667
    assert round(summary.f1_score, 2) == 0.67

    # FPR = 1 / (1 + 1) = 0.50
    assert summary.false_positive_rate == 0.50


def test_threshold_curve_monotonicity():
    """Flagged count must decrease or stay equal as threshold increases."""
    audit_data = [
        {"transaction_id": f"TXN-{i}", "risk_score": i * 10, "requires_investigation": i >= 3, "estimated_exposure": 50.0, "primary_anomaly": "Signal"}
        for i in range(10)
    ]
    gt_data = [
        {"transaction_id": f"TXN-{i}", "is_anomaly": i >= 4, "ground_truth_anomaly_type": "Anomaly" if i >= 4 else "Clean"}
        for i in range(10)
    ]

    summary = EvaluationEngine.evaluate(pd.DataFrame(audit_data), pd.DataFrame(gt_data), decision_threshold=30)
    curve = summary.threshold_curve
    assert len(curve) > 0

    flagged_counts = [p.flagged_count for p in curve]
    for idx in range(len(flagged_counts) - 1):
        assert flagged_counts[idx] >= flagged_counts[idx + 1]
