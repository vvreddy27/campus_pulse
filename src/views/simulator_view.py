"""What-If HVAC Temperature Setpoint Savings Simulator view."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import BASELINE_HVAC_SETPOINT_C, COLORS, ELECTRICITY_RATE_INR_PER_KWH, MAX_SETPOINT_DELTA_C, ZONES
from src.simulator import run_hvac_what_if_simulation
from src.styles import render_kpi_card, style_plotly_figure


def render_simulator(energy_df: pd.DataFrame) -> None:
    """Render the interactive What-If Savings Simulator page."""
    st.markdown(
        f"""
        <div class="cp-card" style="border-color: #FCD34D;">
            <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:0.5rem;">
                <div class="cp-section-title" style="margin-bottom:0;">🎛️ What-If HVAC Setpoint Savings Simulator</div>
                <span class="cp-badge cp-badge-sim">SIMULATION • ESTIMATES ONLY (₹{ELECTRICITY_RATE_INR_PER_KWH:.0f}/kWh)</span>
            </div>
            <p style="color:#4B5563; font-size:0.88rem; margin-top:0.5rem; margin-bottom:0;">
                Adjust the campus HVAC cooling setpoint by up to ±{MAX_SETPOINT_DELTA_C:.0f}°C from the {BASELINE_HVAC_SETPOINT_C:.1f}°C baseline
                to simulate energy (kWh) and electricity cost (₹) reductions before deploying BMS policy changes.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    ctrl1, ctrl2 = st.columns([2.2, 1.2])
    with ctrl1:
        delta_c = st.slider(
            "HVAC Temperature Setpoint Adjustment (Δ°C from 22.0°C Baseline)",
            min_value=-MAX_SETPOINT_DELTA_C,
            max_value=MAX_SETPOINT_DELTA_C,
            value=float(st.session_state.get("sim_delta_c", 2.0)),
            step=0.5,
            format="%+.1f °C",
            help="Positive values raise cooling setpoint (energy savings); negative values lower setpoint (higher cooling demand).",
        )
        st.session_state["sim_delta_c"] = delta_c
    with ctrl2:
        sim_scope = st.selectbox("Target Campus Scope", ["All Campus"] + ZONES, index=0)

    res = run_hvac_what_if_simulation(energy_df, delta_temp_c=delta_c, zone_filter=sim_scope)

    st.info(
        f"**Simulated Scenario:** Changing HVAC setpoint from **{res.baseline_setpoint_c:.1f}°C** to "
        f"**{res.simulated_setpoint_c:.1f}°C** (`{res.delta_temp_c:+.1f}°C`) for **{sim_scope}** "
        f"(Simulated Model Estimate — not live metered savings)."
    )

    # Before vs After KPI Cards
    k1, k2, k3, k4 = st.columns(4)
    savings_color = COLORS["emerald"] if res.daily_kwh_savings >= 0 else COLORS["rose"]
    with k1:
        render_kpi_card(
            "Simulated Daily Energy",
            f"{res.after_daily_kwh:,.1f} kWh",
            f"Baseline: {res.before_daily_kwh:,.1f} kWh (24h)",
            COLORS["cyan"],
        )
    with k2:
        render_kpi_card(
            "Est. Daily kWh Savings",
            f"{res.daily_kwh_savings:+,.1f} kWh",
            f"Simulated change: {res.savings_pct:+.1f}%",
            savings_color,
        )
    with k3:
        render_kpi_card(
            "Est. Daily Cost Savings",
            f"₹{res.daily_cost_savings_inr:+,.0f}",
            f"Before ₹{res.before_daily_cost_inr:,.0f} → After ₹{res.after_daily_cost_inr:,.0f}",
            savings_color,
        )
    with k4:
        render_kpi_card(
            "Projected Annual Savings",
            f"₹{res.annual_cost_savings_inr:+,.0f}",
            f"Monthly: ₹{res.monthly_cost_savings_inr:+,.0f} @ ₹8/kWh (Simulated)",
            COLORS["blue"],
        )

    st.markdown("<div style='height:0.8rem;'></div>", unsafe_allow_html=True)

    # Before & After Charts
    c_left, c_right = st.columns([1.35, 1.0])
    with c_left:
        h_df = res.hourly_comparison_df
        fig_hr = go.Figure()
        fig_hr.add_trace(
            go.Scatter(
                x=h_df["hour_bucket"],
                y=h_df["before_kwh"],
                name="Before (Baseline 22.0°C)",
                mode="lines",
                line=dict(color="#6B7280", width=2.2, dash="dash"),
            )
        )
        fig_hr.add_trace(
            go.Scatter(
                x=h_df["hour_bucket"],
                y=h_df["after_kwh"],
                name=f"After (Simulated {res.simulated_setpoint_c:.1f}°C)",
                mode="lines",
                line=dict(color=COLORS["cyan"], width=2.8),
                fill="tonexty",
                fillcolor="rgba(5, 150, 105, 0.12)" if res.daily_kwh_savings >= 0 else "rgba(220, 38, 38, 0.12)",
            )
        )
        style_plotly_figure(fig_hr, height=380, title="24h Before vs. After Load (Simulated)")
        fig_hr.update_yaxes(title_text="Energy (kWh / hr)")
        st.plotly_chart(fig_hr, width="stretch")

    with c_right:
        z_df = res.zone_comparison_df
        fig_bar = go.Figure()
        fig_bar.add_trace(
            go.Bar(
                x=z_df["zone"],
                y=z_df["before_kwh"],
                name="Before (Baseline)",
                marker_color="#9CA3AF",
            )
        )
        fig_bar.add_trace(
            go.Bar(
                x=z_df["zone"],
                y=z_df["after_kwh"],
                name="After (Simulated)",
                marker_color=COLORS["cyan"],
            )
        )
        fig_bar.update_layout(barmode="group")
        style_plotly_figure(fig_bar, height=380, title="Simulated Before vs. After by Zone (24h kWh)")
        fig_bar.update_yaxes(title_text="24h Energy (kWh)")
        st.plotly_chart(fig_bar, width="stretch")

    # Breakdown table
    st.markdown('<div class="cp-section-title">📊 Simulated Savings Breakdown (₹8 / kWh)</div>', unsafe_allow_html=True)
    disp = res.zone_comparison_df.rename(
        columns={
            "zone": "Campus Zone",
            "before_kwh": "Baseline 24h (kWh)",
            "after_kwh": "Simulated 24h (kWh)",
            "kwh_saved": "Est. Daily Savings (kWh)",
            "cost_saved_inr": "Est. Daily Cost Savings (₹)",
        }
    )
    st.dataframe(disp, width="stretch", hide_index=True)
