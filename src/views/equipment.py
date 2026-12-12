"""Equipment Monitoring view: AC, Pumps, Chillers, and Lifts."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.config import COLORS
from src.styles import render_kpi_card, style_plotly_figure


def render_equipment(equipment_df: pd.DataFrame, equipment_status_df: pd.DataFrame) -> None:
    """Render equipment monitoring for AC, pumps, chillers, and lifts."""
    st.markdown(
        """
        <div class="cp-card">
            <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:0.5rem;">
                <div class="cp-section-title" style="margin-bottom:0;">⚙️ Campus Equipment Health &amp; Telemetry Monitoring</div>
                <span class="cp-badge cp-badge-sim">SIMULATED TELEMETRY • NO LIVE HARDWARE SENSORS</span>
            </div>
            <p style="color:#4B5563; font-size:0.88rem; margin-top:0.5rem; margin-bottom:0;">
                Simulated temperature (°C), current draw (A), health classification, and Isolation Forest anomaly risk scores
                across <strong>AC</strong>, <strong>Pumps</strong>, <strong>Chillers</strong>, and <strong>Lifts</strong>.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if equipment_status_df.empty:
        st.warning("No equipment telemetry available.")
        return

    # Category summary KPIs
    categories = ["AC", "Chillers", "Pumps", "Lifts"]
    cols = st.columns(4)
    for idx, cat in enumerate(categories):
        sub = equipment_status_df[equipment_status_df["category"] == cat]
        crit = int((sub["health_status"] == "Critical").sum())
        warn = int((sub["health_status"] == "Warning").sum())
        avg_risk = float(sub["effective_risk_score"].mean()) if not sub.empty else 0.0
        accent = COLORS["rose"] if crit > 0 else (COLORS["amber"] if warn > 0 else COLORS["emerald"])
        with cols[idx]:
            render_kpi_card(
                f"{cat} ({len(sub)} Units)",
                f"{avg_risk:.0f}% Avg Risk",
                f"{crit} Critical • {warn} Warning",
                accent=accent,
            )

    st.markdown("<div style='height:0.8rem;'></div>", unsafe_allow_html=True)

    # Filters
    f1, f2 = st.columns(2)
    with f1:
        cat_filter = st.multiselect("Equipment Type", categories, default=categories)
    with f2:
        health_filter = st.multiselect("Health Status", ["Critical", "Warning", "Healthy"], default=["Critical", "Warning", "Healthy"])

    filtered = equipment_status_df[
        equipment_status_df["category"].isin(cat_filter)
        & equipment_status_df["health_status"].isin(health_filter)
    ]

    if filtered.empty:
        st.info("No equipment matches the selected filters.")
    else:
        # Render equipment cards in 2-column grid
        for i in range(0, len(filtered), 2):
            row_cols = st.columns(2)
            for j in range(2):
                if i + j >= len(filtered):
                    break
                r = filtered.iloc[i + j]
                status = str(r["health_status"])
                sev_cls = {"Critical": "sev-critical", "Warning": "sev-high", "Healthy": "sev-healthy"}.get(status, "sev-medium")
                risk = float(r["effective_risk_score"])
                risk_color = COLORS["rose"] if risk >= 75 else (COLORS["amber"] if risk >= 55 else COLORS["emerald"])

                with row_cols[j]:
                    st.markdown(
                        f"""
                        <div class="cp-card">
                            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.45rem;">
                                <div>
                                    <span style="font-weight:700; color:#111827; font-size:1.02rem;">{r['equipment_name']}</span>
                                    <span style="color:#6B7280; font-size:0.82rem;"> • {r['category']}</span>
                                </div>
                                <span class="sev-pill {sev_cls}">{status}</span>
                            </div>
                            <div style="color:#6B7280; font-size:0.8rem; margin-bottom:0.7rem;">
                                📍 {r['location']} ({r['zone']}) • ID: <code>{r['equipment_id']}</code>
                            </div>
                            <div style="display:grid; grid-template-columns: repeat(4, 1fr); gap:0.5rem;">
                                <div style="background:#F9FAFB; border:1px solid #E5E7EB; padding:0.55rem; border-radius:8px;">
                                    <div style="font-size:0.68rem; color:#6B7280;">TEMP (SIM)</div>
                                    <div style="font-size:1.05rem; font-weight:700; color:#111827;">{r['temperature_c']:.1f}°C</div>
                                    <div style="font-size:0.68rem; color:#6B7280;">Norm {r['normal_temp_c']:.0f}°C</div>
                                </div>
                                <div style="background:#F9FAFB; border:1px solid #E5E7EB; padding:0.55rem; border-radius:8px;">
                                    <div style="font-size:0.68rem; color:#6B7280;">CURRENT (SIM)</div>
                                    <div style="font-size:1.05rem; font-weight:700; color:#111827;">{r['current_a']:.1f} A</div>
                                    <div style="font-size:0.68rem; color:#6B7280;">Rated {r['rated_current_a']:.0f} A</div>
                                </div>
                                <div style="background:#F9FAFB; border:1px solid #E5E7EB; padding:0.55rem; border-radius:8px;">
                                    <div style="font-size:0.68rem; color:#6B7280;">POWER</div>
                                    <div style="font-size:1.05rem; font-weight:700; color:#0F766E;">{r['power_kw']:.1f} kW</div>
                                    <div style="font-size:0.68rem; color:#6B7280;">Simulated</div>
                                </div>
                                <div style="background:#F9FAFB; border:1px solid #E5E7EB; padding:0.55rem; border-radius:8px;">
                                    <div style="font-size:0.68rem; color:#6B7280;">RISK SCORE</div>
                                    <div style="font-size:1.05rem; font-weight:700; color:{risk_color};">{risk:.1f}%</div>
                                    <div style="font-size:0.68rem; color:#6B7280;">IsoForest</div>
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    # Asset 48h telemetry trend chart
    st.markdown('<div class="cp-section-title">📈 Equipment Telemetry Trend (48h Simulated)</div>', unsafe_allow_html=True)
    eq_names = equipment_status_df["equipment_name"].tolist()
    default_idx = eq_names.index("Chiller 2") if "Chiller 2" in eq_names else 0
    selected_eq = st.selectbox("Select Equipment Unit to Inspect", eq_names, index=default_idx)

    hist = equipment_df[equipment_df["equipment_name"] == selected_eq].sort_values("timestamp")
    if not hist.empty:
        rated_a = float(hist["rated_current_a"].iloc[0])
        norm_t = float(hist["normal_temp_c"].iloc[0])

        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(
            go.Scatter(
                x=hist["timestamp"],
                y=hist["temperature_c"],
                name="Simulated Temperature (°C)",
                line=dict(color=COLORS["amber"], width=2.4),
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                x=hist["timestamp"],
                y=hist["current_a"],
                name="Simulated Current (A)",
                line=dict(color=COLORS["cyan"], width=2.4),
            ),
            secondary_y=True,
        )
        fig.add_hline(y=norm_t + 10.0, line_dash="dot", line_color=COLORS["rose"], annotation_text="High Temp Threshold", annotation_position="top left", secondary_y=False)
        fig.add_hline(y=rated_a, line_dash="dash", line_color=COLORS["indigo"], annotation_text="Rated Current (A)", annotation_position="bottom left", secondary_y=True)

        style_plotly_figure(fig, height=370, title=f"{selected_eq} — Temperature & Current Telemetry (Simulated)")
        fig.update_yaxes(title_text="Temperature (°C)", secondary_y=False)
        fig.update_yaxes(title_text="Current (A)", secondary_y=True)
        st.plotly_chart(fig, width="stretch")
