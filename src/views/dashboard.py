"""Main CampusPulse Overview Dashboard view."""

from __future__ import annotations

from typing import Set

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.config import COLORS, ELECTRICITY_RATE_INR_PER_KWH, ZONE_COLORS
from src.simulator import run_hvac_what_if_simulation
from src.styles import render_kpi_card, style_plotly_figure


def render_dashboard(
    energy_df: pd.DataFrame,
    scored_energy_df: pd.DataFrame,
    alerts_df: pd.DataFrame,
    acknowledged_ids: Set[str],
    sim_delta_c: float,
) -> None:
    """Render the primary campus energy intelligence dashboard."""
    max_ts = energy_df["timestamp"].max()
    last_24h = energy_df[energy_df["timestamp"] > max_ts - pd.Timedelta(hours=24)]

    total_daily_kwh = float(last_24h["energy_kwh"].sum())
    daily_cost_inr = total_daily_kwh * ELECTRICITY_RATE_INR_PER_KWH

    # Savings % derived from active simulator setpoint (defaults to +2.0°C smart optimization target)
    sim_res = run_hvac_what_if_simulation(energy_df, delta_temp_c=sim_delta_c)
    savings_pct = sim_res.savings_pct

    active_alerts_df = (
        alerts_df[~alerts_df["alert_id"].isin(acknowledged_ids)] if not alerts_df.empty else alerts_df
    )
    active_alert_count = len(active_alerts_df)
    critical_count = (
        int((active_alerts_df["severity"] == "Critical").sum()) if active_alert_count > 0 else 0
    )

    # Top KPI Row
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "24h Campus Energy",
            f"{total_daily_kwh:,.1f} kWh",
            f"HVAC share: {last_24h['hvac_kwh'].sum() / max(total_daily_kwh, 1) * 100:.1f}% • Simulated",
            accent=COLORS["cyan"],
        )
    with c2:
        render_kpi_card(
            "Est. Daily Electricity Cost",
            f"₹{daily_cost_inr:,.0f}",
            f"Tariff: ₹{ELECTRICITY_RATE_INR_PER_KWH:.0f}/kWh • ₹{daily_cost_inr * 30:,.0f}/mo",
            accent=COLORS["blue"],
        )
    with c3:
        render_kpi_card(
            "Sim. Savings Potential",
            f"{savings_pct:+.1f}%",
            f"At {sim_delta_c:+.1f}°C setpoint (₹{sim_res.daily_cost_savings_inr:,.0f}/day)",
            accent=COLORS["emerald"] if savings_pct >= 0 else COLORS["amber"],
        )
    with c4:
        render_kpi_card(
            "Active Anomaly Alerts",
            f"{active_alert_count}",
            f"{critical_count} Critical • Isolation Forest",
            accent=COLORS["rose"] if critical_count > 0 else COLORS["amber"],
        )

    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

    # Interactive time-window selector for main consumption chart
    ctrl_col1, ctrl_col2 = st.columns([2, 3])
    with ctrl_col1:
        window_choice = st.selectbox(
            "Consumption Trend Window",
            ["Last 24 Hours", "Last 72 Hours", "Last 7 Days", "Full Dataset"],
            index=1,
        )
    with ctrl_col2:
        show_anomalies = st.checkbox("Highlight Isolation Forest Anomaly Intervals", value=True)

    hours_map = {
        "Last 24 Hours": 24,
        "Last 72 Hours": 72,
        "Last 7 Days": 168,
        "Full Dataset": None,
    }
    hrs = hours_map[window_choice]
    plot_src = scored_energy_df.copy()
    if hrs is not None:
        plot_src = plot_src[plot_src["timestamp"] >= max_ts - pd.Timedelta(hours=hrs)]

    campus_ts = (
        plot_src.groupby("timestamp", as_index=False)
        .agg(
            total_kwh=("energy_kwh", "sum"),
            hvac_kwh=("hvac_kwh", "sum"),
            occupancy=("occupancy_count", "sum"),
            has_anomaly=("is_anomaly", "max"),
        )
        .sort_values("timestamp")
    )

    chart_col1, chart_col2 = st.columns([1.65, 1.0])

    with chart_col1:
        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=campus_ts["timestamp"],
                y=campus_ts["total_kwh"],
                name="Total Campus Load (kWh / 15m)",
                mode="lines",
                line=dict(color=COLORS["cyan"], width=2.4),
                fill="tozeroy",
                fillcolor="rgba(15, 118, 110, 0.08)",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=campus_ts["timestamp"],
                y=campus_ts["hvac_kwh"],
                name="HVAC Load (kWh / 15m)",
                mode="lines",
                line=dict(color=COLORS["indigo"], width=1.8, dash="dot"),
            )
        )
        if show_anomalies:
            anom_pts = campus_ts[campus_ts["has_anomaly"]]
            if not anom_pts.empty:
                fig.add_trace(
                    go.Scatter(
                        x=anom_pts["timestamp"],
                        y=anom_pts["total_kwh"],
                        name="Detected Anomaly Interval",
                        mode="markers",
                        marker=dict(color=COLORS["rose"], size=7, symbol="diamond"),
                    )
                )
        style_plotly_figure(fig, height=390, title="Campus Energy Consumption (15-Min Intervals)")
        fig.update_yaxes(title_text="Energy (kWh / 15 min)")
        st.plotly_chart(fig, width="stretch")

    with chart_col2:
        zone_24h = (
            last_24h.groupby("zone", as_index=False)
            .agg(
                energy_kwh=("energy_kwh", "sum"),
                hvac_kwh=("hvac_kwh", "sum"),
                avg_occupancy=("occupancy_count", "mean"),
            )
            .sort_values("energy_kwh", ascending=True)
        )
        fig_zone = go.Figure(
            go.Bar(
                x=zone_24h["energy_kwh"],
                y=zone_24h["zone"],
                orientation="h",
                marker=dict(
                    color=[ZONE_COLORS.get(z, COLORS["blue"]) for z in zone_24h["zone"]],
                    line=dict(color="#E5E7EB", width=1),
                ),
                text=[f"{v:,.0f} kWh" for v in zone_24h["energy_kwh"]],
                textposition="auto",
            )
        )
        style_plotly_figure(fig_zone, height=390, title="Zone-Wise 24h Energy Usage (kWh)")
        fig_zone.update_xaxes(title_text="24h Energy (kWh)")
        st.plotly_chart(fig_zone, width="stretch")

    # Bottom row: Active Alerts Snapshot + Hourly Zone Stacked Area
    b_col1, b_col2 = st.columns([1.15, 1.0])

    with b_col1:
        st.markdown('<div class="cp-section-title">🚨 Priority Active Alerts (Isolation Forest)</div>', unsafe_allow_html=True)
        if active_alerts_df.empty:
            st.success("No active unacknowledged anomalies in the current window.")
        else:
            for _, row in active_alerts_df.head(4).iterrows():
                sev = str(row["severity"]).lower()
                sev_cls = f"sev-{sev}" if sev in ("critical", "high", "medium") else "sev-medium"
                card_cls = f"cp-alert-{sev}" if sev in ("critical", "high", "medium") else "cp-alert-medium"
                st.markdown(
                    f"""
                    <div class="cp-alert-card {card_cls}">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.35rem;">
                            <span style="font-weight:600; color:#111827;">📍 {row['location']} <span style="color:#6B7280; font-weight:400;">({row['zone']})</span></span>
                            <span class="sev-pill {sev_cls}">{row['severity']} • {row['anomaly_score']:.0f}% Risk</span>
                        </div>
                        <div style="font-size:0.86rem; color:#374151; margin-bottom:0.3rem;">{row['metric_summary']}</div>
                        <div style="font-size:0.82rem; color:#0F766E;"><strong>Action:</strong> {row['recommended_action']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with b_col2:
        st.markdown('<div class="cp-section-title">📊 Last 24h Zone Demand Mix</div>', unsafe_allow_html=True)
        hourly_zone = last_24h.copy()
        hourly_zone["hour"] = hourly_zone["timestamp"].dt.floor("h")
        hourly_zone = hourly_zone.groupby(["hour", "zone"], as_index=False)["energy_kwh"].sum()
        fig_stack = px.area(
            hourly_zone,
            x="hour",
            y="energy_kwh",
            color="zone",
            color_discrete_map=ZONE_COLORS,
        )
        style_plotly_figure(fig_stack, height=340, title="Hourly Load Contribution by Zone")
        fig_stack.update_yaxes(title_text="Energy (kWh / hr)")
        fig_stack.update_xaxes(title_text="")
        st.plotly_chart(fig_stack, width="stretch")
