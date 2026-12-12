"""Campus Zones view: Classrooms, Laboratories, Hostels, Administration Blocks."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.config import COLORS, ELECTRICITY_RATE_INR_PER_KWH, ZONE_COLORS, ZONE_METADATA, ZONES
from src.styles import style_plotly_figure


def render_zones(energy_df: pd.DataFrame, equipment_status_df: pd.DataFrame) -> None:
    """Render the four campus zones overview and interactive drill-down."""
    st.markdown(
        """
        <div class="cp-card">
            <div class="cp-section-title">🏫 Campus Zones Operations</div>
            <p style="color:#4B5563; font-size:0.88rem; margin:0;">
                Zone-level occupancy, electricity demand, and connected equipment health across
                <strong>Classrooms</strong>, <strong>Laboratories</strong>, <strong>Hostels</strong>, and <strong>Administration Blocks</strong>.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    max_ts = energy_df["timestamp"].max()
    last_24h = energy_df[energy_df["timestamp"] > max_ts - pd.Timedelta(hours=24)]
    latest_ts_df = energy_df[energy_df["timestamp"] == max_ts]

    # Four Zone Cards (2x2 grid for clean responsive layout)
    row1 = st.columns(2)
    row2 = st.columns(2)
    grid_cols = row1 + row2

    for idx, zone in enumerate(ZONES):
        meta = ZONE_METADATA[zone]
        z_latest = latest_ts_df[latest_ts_df["zone"] == zone]
        z_24h = last_24h[last_24h["zone"] == zone]

        curr_occ = int(z_latest["occupancy_count"].iloc[0]) if not z_latest.empty else 0
        occ_pct = curr_occ / max(meta["capacity"], 1) * 100.0
        kwh_24h = float(z_24h["energy_kwh"].sum())
        cost_24h = kwh_24h * ELECTRICITY_RATE_INR_PER_KWH
        curr_kw = float(z_latest["energy_kwh"].iloc[0]) * 4.0 if not z_latest.empty else 0.0

        # Equipment status summary for this zone
        if not equipment_status_df.empty:
            z_eq = equipment_status_df[equipment_status_df["zone"] == zone]
            crit_cnt = int((z_eq["health_status"] == "Critical").sum())
            warn_cnt = int((z_eq["health_status"] == "Warning").sum())
            total_eq = len(z_eq)
            if crit_cnt > 0:
                eq_badge = f'<span class="sev-pill sev-critical">{crit_cnt} Critical / {total_eq} Units</span>'
            elif warn_cnt > 0:
                eq_badge = f'<span class="sev-pill sev-high">{warn_cnt} Warning / {total_eq} Units</span>'
            else:
                eq_badge = f'<span class="sev-pill sev-healthy">All {total_eq} Healthy</span>'
        else:
            eq_badge = '<span class="sev-pill sev-medium">No Telemetry</span>'

        accent = ZONE_COLORS.get(zone, COLORS["cyan"])
        with grid_cols[idx]:
            st.markdown(
                f"""
                <div class="cp-card" style="border-top: 3px solid {accent};">
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.45rem;">
                        <div style="font-size:1.12rem; font-weight:700; color:#111827;">{meta['icon']} {zone}</div>
                        {eq_badge}
                    </div>
                    <p style="font-size:0.82rem; color:#4B5563; margin-bottom:0.85rem;">{meta['description']}</p>
                    <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:0.75rem;">
                        <div style="background:#F9FAFB; border:1px solid #E5E7EB; padding:0.65rem; border-radius:8px;">
                            <div style="font-size:0.72rem; color:#6B7280; text-transform:uppercase;">Occupancy</div>
                            <div style="font-size:1.15rem; font-weight:700; color:#111827;">{curr_occ:,}</div>
                            <div style="font-size:0.74rem; color:{accent};">{occ_pct:.0f}% of {meta['capacity']:,} cap</div>
                        </div>
                        <div style="background:#F9FAFB; border:1px solid #E5E7EB; padding:0.65rem; border-radius:8px;">
                            <div style="font-size:0.72rem; color:#6B7280; text-transform:uppercase;">24h Usage</div>
                            <div style="font-size:1.15rem; font-weight:700; color:#111827;">{kwh_24h:,.0f} kWh</div>
                            <div style="font-size:0.74rem; color:#0F766E;">₹{cost_24h:,.0f} / day</div>
                        </div>
                        <div style="background:#F9FAFB; border:1px solid #E5E7EB; padding:0.65rem; border-radius:8px;">
                            <div style="font-size:0.72rem; color:#6B7280; text-transform:uppercase;">Current Load</div>
                            <div style="font-size:1.15rem; font-weight:700; color:#111827;">{curr_kw:,.1f} kW</div>
                            <div style="font-size:0.74rem; color:#6B7280;">{meta['area_sqm']:,} m²</div>
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Zone comparison charts
    c1, c2 = st.columns(2)
    with c1:
        hourly = last_24h.copy()
        hourly["hour"] = hourly["timestamp"].dt.floor("h")
        hourly = hourly.groupby(["hour", "zone"], as_index=False)["energy_kwh"].sum()
        fig_line = px.line(
            hourly,
            x="hour",
            y="energy_kwh",
            color="zone",
            color_discrete_map=ZONE_COLORS,
            markers=True,
        )
        style_plotly_figure(fig_line, height=360, title="24-Hour Zone Load Curves (kWh / hr)")
        fig_line.update_yaxes(title_text="Energy (kWh / hr)")
        fig_line.update_xaxes(title_text="")
        st.plotly_chart(fig_line, width="stretch")

    with c2:
        occ_hourly = last_24h.copy()
        occ_hourly["hour"] = occ_hourly["timestamp"].dt.floor("h")
        occ_hourly = occ_hourly.groupby(["hour", "zone"], as_index=False)["occupancy_count"].mean()
        fig_occ = px.line(
            occ_hourly,
            x="hour",
            y="occupancy_count",
            color="zone",
            color_discrete_map=ZONE_COLORS,
        )
        style_plotly_figure(fig_occ, height=360, title="24-Hour Zone Occupancy Profiles")
        fig_occ.update_yaxes(title_text="Average Occupancy")
        fig_occ.update_xaxes(title_text="")
        st.plotly_chart(fig_occ, width="stretch")

    # Zone Drill-down
    selected_zone = st.selectbox("Inspect Zone Telemetry & Equipment", ZONES, index=1)
    if not equipment_status_df.empty:
        z_eq_table = equipment_status_df[equipment_status_df["zone"] == selected_zone][
            ["equipment_name", "category", "location", "temperature_c", "current_a", "power_kw", "health_status", "effective_risk_score"]
        ].rename(
            columns={
                "equipment_name": "Equipment",
                "category": "Type",
                "location": "Location",
                "temperature_c": "Temp (°C)",
                "current_a": "Current (A)",
                "power_kw": "Power (kW)",
                "health_status": "Health",
                "effective_risk_score": "Anomaly Risk (%)",
            }
        )
        st.dataframe(z_eq_table, width="stretch", hide_index=True)
