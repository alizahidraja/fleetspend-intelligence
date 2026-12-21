"""Interactive Plotly Charts for FleetSpend Intelligence."""

from datetime import datetime
from typing import Any, Dict, List
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from engine.evaluation import EvaluationSummary

# Enterprise Navy & Slate Color Palette
NAVY_PRIMARY = "#0f172a"
SLATE_SECONDARY = "#334155"
TEAL_ACCENT = "#0ea5e9"
AMBER_WARNING = "#f59e0b"
RED_CRITICAL = "#ef4444"
GREEN_SUCCESS = "#10b981"


def plot_spend_and_exposure_trend(audit_df: pd.DataFrame) -> go.Figure:
    """Daily fuel expenditure and questionable exposure trend."""
    df = audit_df.copy()
    if not pd.api.types.is_datetime64_any_dtype(df["timestamp"]):
        df["timestamp"] = pd.to_datetime(df["timestamp"])

    df["date"] = df["timestamp"].dt.date
    daily = (
        df.groupby("date")
        .agg(
            total_spend=("total_amount", "sum"),
            questionable_exposure=("estimated_exposure", "sum"),
            transaction_count=("transaction_id", "count"),
        )
        .reset_index()
    )

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=daily["date"],
            y=daily["total_spend"],
            name="Total Fuel Spend (£)",
            marker_color="#cbd5e1",
            opacity=0.85,
        )
    )

    fig.add_trace(
        go.Bar(
            x=daily["date"],
            y=daily["questionable_exposure"],
            name="Exposure Under Review (£)",
            marker_color=RED_CRITICAL,
            opacity=0.9,
        )
    )

    fig.update_layout(
        title="Daily Fuel Spend vs Estimated Exposure Under Review",
        barmode="overlay",
        xaxis_title="Date",
        yaxis_title="Amount (£ GBP)",
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=20, r=20, t=50, b=20),
        height=340,
    )
    return fig


def plot_anomaly_distribution(audit_df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart of primary anomaly exceptions."""
    anomalies = audit_df.loc[audit_df["requires_investigation"].astype(bool)]
    counts = anomalies["primary_anomaly"].value_counts().reset_index()
    counts.columns = ["Anomaly Type", "Count"]

    fig = px.bar(
        counts,
        x="Count",
        y="Anomaly Type",
        orientation="h",
        color="Count",
        color_continuous_scale=["#fde68a", "#f59e0b", "#ef4444"],
        title="Exception Breakdown by Primary Detection Signal",
    )

    fig.update_layout(
        template="plotly_white",
        coloraxis_showscale=False,
        yaxis=dict(autorange="reversed"),
        margin=dict(l=20, r=20, t=50, b=20),
        height=320,
    )
    return fig


def plot_fleet_risk_breakdown(audit_df: pd.DataFrame, vehicles_df: pd.DataFrame) -> go.Figure:
    """Breakdown of questionable exposure across fleet depots."""
    merged = pd.merge(audit_df, vehicles_df[["vehicle_id", "fleet_id"]], on="vehicle_id", how="left")
    depot_summary = (
        merged.groupby("fleet_id")
        .agg(
            total_spend=("total_amount", "sum"),
            exposure=("estimated_exposure", "sum"),
            flagged_count=("requires_investigation", "sum"),
        )
        .reset_index()
    )

    fig = px.bar(
        depot_summary,
        x="fleet_id",
        y=["total_spend", "exposure"],
        barmode="group",
        title="Fleet Spend & Exposure by UK Operating Depot",
        labels={"value": "Amount (£ GBP)", "fleet_id": "Fleet Depot", "variable": "Metric"},
        color_discrete_map={"total_spend": "#94a3b8", "exposure": RED_CRITICAL},
    )

    fig.update_layout(
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=20, r=20, t=50, b=20),
        height=320,
    )
    return fig


def plot_tank_level_timeline(observations: List[Dict[str, Any]], txn_time: datetime, billed_litres: float) -> go.Figure:
    """Timeline of fuel tank probe readings around transaction."""
    if not observations:
        fig = go.Figure()
        fig.update_layout(
            title="Tank Level Timeline (No observations in window)",
            template="plotly_white",
            height=280,
        )
        return fig

    df = pd.DataFrame(observations).copy()
    if not pd.api.types.is_datetime64_any_dtype(df["timestamp"]):
        df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp")

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["fuel_level_litres"],
            mode="lines+markers",
            name="Tank Sensor Probe (L)",
            line=dict(color=TEAL_ACCENT, width=3),
            marker=dict(size=8, color=NAVY_PRIMARY),
        )
    )

    # Vertical line at transaction timestamp
    fig.add_vline(
        x=txn_time,
        line_width=2,
        line_dash="dash",
        line_color=AMBER_WARNING,
        annotation_text=f"Refuel Event (+{billed_litres:.1f}L billed)",
        annotation_position="top right",
    )

    fig.update_layout(
        title="Fuel Probe Level Reconciliation (Pre vs Post Fill)",
        xaxis_title="Telemetry Timestamp",
        yaxis_title="Observed Tank Fuel (Litres)",
        template="plotly_white",
        margin=dict(l=20, r=20, t=50, b=20),
        height=300,
    )
    return fig


def plot_evaluation_tradeoff_curve(summary: EvaluationSummary) -> go.Figure:
    """Precision-Recall and F1 vs Decision Threshold sensitivity curve."""
    curve = pd.DataFrame([p.__dict__ for p in summary.threshold_curve])

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=curve["threshold"],
            y=curve["precision"] * 100.0,
            mode="lines+markers",
            name="Precision (%)",
            line=dict(color=TEAL_ACCENT, width=2.5),
        )
    )

    fig.add_trace(
        go.Scatter(
            x=curve["threshold"],
            y=curve["recall"] * 100.0,
            mode="lines+markers",
            name="Recall (%)",
            line=dict(color=GREEN_SUCCESS, width=2.5),
        )
    )

    fig.add_trace(
        go.Scatter(
            x=curve["threshold"],
            y=curve["f1_score"] * 100.0,
            mode="lines+markers",
            name="F1 Score (%)",
            line=dict(color=AMBER_WARNING, width=2.5, dash="dot"),
        )
    )

    # Add vertical line for current decision threshold
    fig.add_vline(
        x=summary.decision_threshold,
        line_width=2,
        line_dash="dash",
        line_color=RED_CRITICAL,
        annotation_text=f"Active Threshold = {summary.decision_threshold}",
        annotation_position="top left",
    )

    fig.update_layout(
        title="Detection Sensitivity & Precision/Recall Trade-Off Curve",
        xaxis_title="Risk Score Decision Threshold (0 - 100)",
        yaxis_title="Metric Performance (%)",
        template="plotly_white",
        yaxis=dict(range=[0, 105]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=20, r=20, t=50, b=20),
        height=340,
    )
    return fig


def plot_confusion_matrix_heatmap(summary: EvaluationSummary) -> go.Figure:
    """Confusion matrix heatmap representation."""
    z = [
        [summary.true_positives, summary.false_negatives],
        [summary.false_positives, summary.true_negatives],
    ]
    x = ["Predicted Anomaly", "Predicted Clean"]
    y = ["Actual Anomaly", "Actual Clean"]

    annotations = []
    labels = [
        [f"TP: {summary.true_positives}", f"FN: {summary.false_negatives}"],
        [f"FP: {summary.false_positives}", f"TN: {summary.true_negatives}"],
    ]

    for i in range(2):
        for j in range(2):
            annotations.append(
                dict(
                    x=x[j],
                    y=y[i],
                    text=labels[i][j],
                    font=dict(color="white" if z[i][j] > 200 else "#0f172a", size=14, family="Inter"),
                    showarrow=False,
                )
            )

    fig = go.Figure(
        data=go.Heatmap(
            z=z,
            x=x,
            y=y,
            colorscale=[[0, "#f8fafc"], [0.2, "#bae6fd"], [1.0, "#0284c7"]],
            showscale=False,
        )
    )

    fig.update_layout(
        title="Confusion Matrix (Evaluation on Synthetic Ground Truth)",
        annotations=annotations,
        template="plotly_white",
        margin=dict(l=20, r=20, t=50, b=20),
        height=280,
    )
    return fig
