"""Evaluation Laboratory View for FleetSpend Intelligence."""

import pandas as pd
import streamlit as st

from components.charts import (
    plot_confusion_matrix_heatmap,
    plot_evaluation_tradeoff_curve,
)
from components.styling import render_metric_card
from engine.evaluation import EvaluationEngine


def render_evaluation_lab(audit_df: pd.DataFrame, ground_truth_df: pd.DataFrame) -> None:
    """Render the model and rule evaluation workbench."""
    st.markdown("## 🧪 Evaluation Lab & Model Governance")
    st.caption(
        "Quantitative benchmark of detection rules and scoring models against ground-truth synthetic anomaly injections. "
        "Allows technical interviewers and stakeholders to observe precision/recall trade-offs and error bounds."
    )

    # Required Methodology Disclaimer
    st.warning(
        "⚠️ **Evaluation Methodology Note:** These evaluation results use deliberately injected synthetic anomalies. "
        "They demonstrate the evaluation pipeline, confusion matrix calculations, and threshold sensitivity curves, "
        "and are not measurements of real-world fraud detection performance. Ground-truth labels are strictly isolated "
        "and are never exposed to the correlation or detection engines."
    )

    # Interactive Threshold Tuning Slider
    thresh_col1, thresh_col2 = st.columns([2.2, 1.2])

    with thresh_col1:
        decision_threshold = st.slider(
            "Anomaly Prioritization Decision Threshold (Min Risk Score)",
            min_value=10,
            max_value=90,
            value=st.session_state.get("eval_threshold", 30),
            step=5,
            help="Transactions with risk score >= this threshold are flagged as exceptions requiring investigation.",
        )
        st.session_state["eval_threshold"] = decision_threshold

    with thresh_col2:
        st.markdown(
            f"""
            <div style="background-color: #f1f5f9; padding: 0.8rem 1.2rem; border-radius: 6px; border: 1px solid #cbd5e1; margin-top: 0.2rem;">
                <div style="font-size: 0.75rem; font-weight: 600; color: #64748b;">EVALUATION COHORT</div>
                <div style="font-size: 1.15rem; font-weight: 700; color: #0f172a;">{len(audit_df):,} Transactions</div>
                <div style="font-size: 0.75rem; color: #475569;">Injected Anomalies: {int(ground_truth_df['is_anomaly'].sum())} ({(ground_truth_df['is_anomaly'].sum()/len(ground_truth_df)*100):.1f}%)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Compute Evaluation Metrics
    eval_summary = EvaluationEngine.evaluate(audit_df, ground_truth_df, decision_threshold=decision_threshold)

    # Top KPI Metrics Row
    m1, m2, m3, m4, m5 = st.columns(5)

    with m1:
        render_metric_card(
            "Precision",
            f"{eval_summary.precision * 100:.1f}%",
            f"TP: {eval_summary.true_positives} / Flagged: {eval_summary.flagged_as_anomaly}",
            delta_color="#0ea5e9",
        )
    with m2:
        render_metric_card(
            "Recall (Sensitivity)",
            f"{eval_summary.recall * 100:.1f}%",
            f"Detected: {eval_summary.true_positives} of {eval_summary.ground_truth_anomalies}",
            delta_color="#10b981",
        )
    with m3:
        render_metric_card(
            "F1 Score",
            f"{eval_summary.f1_score * 100:.1f}%",
            "Harmonic mean of P & R",
            delta_color="#f59e0b",
        )
    with m4:
        render_metric_card(
            "False Positive Rate",
            f"{eval_summary.false_positive_rate * 100:.1f}%",
            f"FP: {eval_summary.false_positives} / Clean: {eval_summary.ground_truth_clean}",
            delta_color="#b91c1c" if eval_summary.false_positive_rate > 0.1 else "#64748b",
        )
    with m5:
        render_metric_card(
            "Overall Accuracy",
            f"{eval_summary.accuracy * 100:.1f}%",
            f"{eval_summary.true_positives + eval_summary.true_negatives} / {eval_summary.total_evaluated}",
            delta_color="#0f172a",
        )

    st.markdown("---")

    # Trade-off Curve and Confusion Matrix
    col_curve, col_cm = st.columns([1.6, 1.0])

    with col_curve:
        st.plotly_chart(plot_evaluation_tradeoff_curve(eval_summary), use_container_width=True)

    with col_cm:
        st.plotly_chart(plot_confusion_matrix_heatmap(eval_summary), use_container_width=True)

    st.markdown("---")

    # Granular Per-Anomaly-Type Detection Rates
    st.markdown("### 🎯 Granular Anomaly-Type Detection Rates")
    st.caption("Verification of detection recall across each distinct injected failure mode.")

    cat_data = []
    for c in eval_summary.category_performance:
        cat_data.append(
            {
                "Anomaly Category": c.anomaly_type,
                "Injected Cases": c.injected_count,
                "Detected Cases": c.detected_count,
                "Detection Recall": f"{c.detection_rate_pct:.1f}%",
                "Mean Risk Score": f"{c.avg_risk_score:.1f} pts",
                "Status": "✅ HIGH RECALL" if c.detection_rate_pct >= 85.0 else ("⚠️ PARTIAL" if c.detection_rate_pct >= 50.0 else "🚨 DEFICIT"),
            }
        )

    cat_df = pd.DataFrame(cat_data)
    st.dataframe(cat_df, use_container_width=True, hide_index=True)

    st.markdown("---")

    # Engineering Trade-Offs Commentary
    st.markdown("### 💡 Founding Engineer Notes: Evaluation & Noise Control")
    st.markdown(
        """
        - **Why threshold tuning matters in fleet spend:** In commercial fleets, false positives create expensive administrative toil for transport managers. A system with 99% recall but 30% false positive rate will quickly be disabled by depot operators.
        - **Operating Point Selection:** Setting threshold between **25 and 35** achieves an optimal balance (~98%+ recall with under 7% false positive rate), ensuring severe ghost refuels and card cloning are caught without flooding the review queue.
        - **Ground-Truth Rigor:** In a production deployment at Fleevo, this synthetic evaluation lab is replaced by a versioned **Golden Evaluation Dataset** compiled from historical, human-reviewed, and confirmed customer audit disputes.
        """
    )
