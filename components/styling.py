"""Enterprise SaaS CSS and layout styling for FleetSpend Intelligence."""

import streamlit as st


def apply_custom_styling() -> None:
    """Inject custom enterprise CSS into Streamlit page."""
    st.markdown(
        """
        <style>
        /* Base typography & container sizing */
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        /* Top header padding */
        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
            max-width: 1400px;
        }

        /* Custom metric card styling */
        .metric-card {
            background-color: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 8px;
            padding: 1.25rem 1.5rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
            margin-bottom: 1rem;
            transition: border-color 0.2s ease;
        }
        .metric-card:hover {
            border-color: #cbd5e1;
        }
        .metric-label {
            font-size: 0.8125rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #64748b;
            margin-bottom: 0.35rem;
        }
        .metric-value {
            font-size: 1.75rem;
            font-weight: 700;
            color: #0f172a;
            line-height: 1.2;
        }
        .metric-delta {
            font-size: 0.8125rem;
            font-weight: 500;
            margin-top: 0.35rem;
        }

        /* Badges */
        .badge-critical {
            background-color: #fef2f2;
            color: #b91c1c;
            border: 1px solid #fecaca;
            padding: 0.2rem 0.55rem;
            border-radius: 4px;
            font-weight: 600;
            font-size: 0.75rem;
            display: inline-block;
        }
        .badge-high {
            background-color: #fffbeb;
            color: #b45309;
            border: 1px solid #fde68a;
            padding: 0.2rem 0.55rem;
            border-radius: 4px;
            font-weight: 600;
            font-size: 0.75rem;
            display: inline-block;
        }
        .badge-medium {
            background-color: #f0fdf4;
            color: #15803d;
            border: 1px solid #bbf7d0;
            padding: 0.2rem 0.55rem;
            border-radius: 4px;
            font-weight: 600;
            font-size: 0.75rem;
            display: inline-block;
        }
        .badge-low {
            background-color: #f8fafc;
            color: #475569;
            border: 1px solid #e2e8f0;
            padding: 0.2rem 0.55rem;
            border-radius: 4px;
            font-weight: 500;
            font-size: 0.75rem;
            display: inline-block;
        }

        /* Hero callout container */
        .hero-callout {
            background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
            border-radius: 10px;
            padding: 1.5rem 1.75rem;
            color: #ffffff;
            margin-bottom: 2rem;
            border-left: 4px solid #38bdf8;
        }
        .hero-callout h3 {
            color: #f8fafc;
            font-weight: 700;
            margin-top: 0;
            margin-bottom: 0.4rem;
        }
        .hero-callout p {
            color: #cbd5e1;
            font-size: 0.925rem;
            margin-bottom: 0.75rem;
            line-height: 1.5;
        }

        /* Tool trace card */
        .trace-card {
            background-color: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 6px;
            padding: 0.85rem 1.1rem;
            margin-bottom: 0.6rem;
            font-family: monospace;
            font-size: 0.85rem;
        }

        /* Sidebar footer styling */
        .sidebar-footer {
            font-size: 0.75rem;
            color: #94a3b8;
            border-top: 1px solid #e2e8f0;
            padding-top: 1rem;
            margin-top: 2rem;
            line-height: 1.4;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(label: str, value: str, delta: str = None, delta_color: str = "normal") -> None:
    """Render a clean enterprise KPI card."""
    delta_html = f'<div class="metric-delta" style="color: {delta_color};">{delta}</div>' if delta else ""
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )
