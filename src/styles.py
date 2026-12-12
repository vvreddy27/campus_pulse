"""Clean, modern light-mode website UI styling and Plotly chart helpers."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st


def inject_custom_css() -> None:
    """Inject clean, simple, normal-website CSS (light neutral surfaces, crisp borders)."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        }

        /* Clean light page background */
        .stApp {
            background-color: #F9FAFB;
            color: #111827;
        }

        /* Clean white sidebar */
        section[data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E5E7EB;
        }

        /* Top bar */
        header[data-testid="stHeader"] {
            background: rgba(255, 255, 255, 0.9);
            border-bottom: 1px solid #F3F4F6;
        }

        /* Simple clean page header */
        .cp-hero {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 10px;
            padding: 1.1rem 1.4rem;
            margin-bottom: 1.1rem;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
        }

        .cp-hero-title {
            font-size: 1.45rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: #111827;
            margin: 0;
        }

        .cp-hero-sub {
            color: #6B7280;
            font-size: 0.88rem;
            margin-top: 0.2rem;
        }

        .cp-badge {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.3rem 0.7rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            border: 1px solid #D1D5DB;
            background-color: #F3F4F6;
            color: #374151;
        }

        .cp-badge-sim {
            border-color: #FCD34D;
            background-color: #FEF3C7;
            color: #92400E;
        }

        /* KPI Metric Card */
        .cp-kpi-card {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 10px;
            padding: 1rem 1.15rem;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
            height: 100%;
            min-height: 126px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }

        .cp-kpi-label {
            font-size: 0.76rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #6B7280;
            font-weight: 600;
            margin-bottom: 0.35rem;
        }

        .cp-kpi-value {
            font-size: 1.65rem;
            font-weight: 700;
            color: #111827;
            line-height: 1.15;
            font-variant-numeric: tabular-nums;
        }

        .cp-kpi-delta {
            font-size: 0.79rem;
            margin-top: 0.4rem;
            color: #4B5563;
        }

        /* Generic section card */
        .cp-card {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 10px;
            padding: 1.05rem 1.2rem;
            margin-bottom: 1rem;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
        }

        .cp-section-title {
            font-size: 1rem;
            font-weight: 600;
            color: #111827;
            margin-bottom: 0.65rem;
            display: flex;
            align-items: center;
            gap: 0.45rem;
        }

        /* Severity badges */
        .sev-pill {
            display: inline-block;
            padding: 0.18rem 0.55rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.03em;
        }
        .sev-critical {
            background-color: #FEE2E2;
            color: #B91C1C;
            border: 1px solid #FCA5A5;
        }
        .sev-high {
            background-color: #FEF3C7;
            color: #B45309;
            border: 1px solid #FCD34D;
        }
        .sev-medium {
            background-color: #F3F4F6;
            color: #374151;
            border: 1px solid #D1D5DB;
        }
        .sev-healthy {
            background-color: #D1FAE5;
            color: #047857;
            border: 1px solid #6EE7B7;
        }

        /* Alert Card */
        .cp-alert-card {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-left: 4px solid #6B7280;
            border-radius: 8px;
            padding: 0.9rem 1.05rem;
            margin-bottom: 0.7rem;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03);
        }
        .cp-alert-critical { border-left-color: #DC2626; }
        .cp-alert-high { border-left-color: #D97706; }
        .cp-alert-medium { border-left-color: #4B5563; }

        /* Native metric polish */
        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 10px;
            padding: 0.8rem 1rem;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03);
        }

        div[data-testid="stDataFrame"] {
            border: 1px solid #E5E7EB;
            border-radius: 8px;
            overflow: hidden;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, delta: str = "", accent: str = "#111827") -> None:
    """Render a clean light-mode KPI card."""
    st.markdown(
        f"""
        <div class="cp-kpi-card">
            <div class="cp-kpi-label">{label}</div>
            <div class="cp-kpi-value" style="color: {accent};">{value}</div>
            <div class="cp-kpi-delta">{delta}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def style_plotly_figure(fig: go.Figure, height: int = 380, title: str = "") -> go.Figure:
    """Apply clean light-mode website styling to Plotly figures."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color="#111827"), x=0.01, y=0.97, yanchor="top") if title else None,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Inter, sans-serif", color="#374151", size=12),
        height=height,
        margin=dict(l=16, r=16, t=46 if title else 24, b=82),
        legend=dict(
            bgcolor="#F9FAFB",
            bordercolor="#E5E7EB",
            borderwidth=1,
            orientation="h",
            yanchor="top",
            y=-0.26,
            xanchor="center",
            x=0.5,
        ),
        xaxis=dict(
            gridcolor="#F3F4F6",
            linecolor="#E5E7EB",
            zerolinecolor="#E5E7EB",
        ),
        yaxis=dict(
            gridcolor="#F3F4F6",
            linecolor="#E5E7EB",
            zerolinecolor="#E5E7EB",
        ),
        hovermode="x unified",
    )
    return fig
