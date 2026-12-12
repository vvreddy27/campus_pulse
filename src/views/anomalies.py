"""Anomaly Detection view powered by Scikit-learn Isolation Forest."""

from __future__ import annotations

from typing import Set

import pandas as pd
import plotly.express as px
import streamlit as st

from src.config import COLORS
from src.styles import render_kpi_card, style_plotly_figure


def render_anomalies(
    alerts_df: pd.DataFrame,
    scored_energy_df: pd.DataFrame,
    acknowledged_ids: Set[str],
) -> None:
    """Render Isolation Forest anomaly detection & alert management page."""
    st.markdown(
        """
        <div class="cp-card">
            <div class="cp-section-title">🛡️ Isolation Forest Anomaly Detection</div>
            <p style="color:#4B5563; font-size:0.88rem; margin:0;">
                Two <code>IsolationForest</code> models monitor (1) HVAC operation during zero-occupancy intervals and
                (2) equipment temperature &amp; current deviations across chillers, AHUs, pumps, and lifts.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if alerts_df.empty:
        st.info("No anomalies detected in the current dataset.")
        return

    active_df = alerts_df[~alerts_df["alert_id"].isin(acknowledged_ids)]
    crit_n = int((active_df["severity"] == "Critical").sum())
    high_n = int((active_df["severity"] == "High").sum())
    zero_occ_n = int(active_df["category"].str.contains("Zero-Occupancy", case=False, na=False).sum())

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Active Alerts", str(len(active_df)), f"{len(acknowledged_ids)} acknowledged", COLORS["rose"] if len(active_df) else COLORS["emerald"])
    with k2:
        render_kpi_card("Critical Alerts", str(crit_n), "Immediate intervention advised", COLORS["rose"])
    with k3:
        render_kpi_card("High Severity", str(high_n), "Elevated energy / thermal waste", COLORS["amber"])
    with k4:
        render_kpi_card("Zero-Occupancy HVAC", str(zero_occ_n), "Unoccupied cooling detected", COLORS["cyan"])

    st.markdown("<div style='height:0.8rem;'></div>", unsafe_allow_html=True)

    # Filter controls
    f1, f2, f3 = st.columns(3)
    with f1:
        sev_filter = st.multiselect("Filter by Severity", ["Critical", "High", "Medium"], default=["Critical", "High", "Medium"])
    with f2:
        loc_options = sorted(alerts_df["location"].unique().tolist())
        loc_filter = st.multiselect("Filter by Location", loc_options, default=loc_options)
    with f3:
        status_filter = st.selectbox("Alert Status", ["Active Only", "All Alerts", "Acknowledged Only"], index=0)

    filtered = alerts_df[
        alerts_df["severity"].isin(sev_filter) & alerts_df["location"].isin(loc_filter)
    ].copy()
    filtered["ack_status"] = filtered["alert_id"].apply(
        lambda aid: "Acknowledged" if aid in acknowledged_ids else "Active"
    )
    if status_filter == "Active Only":
        filtered = filtered[filtered["ack_status"] == "Active"]
    elif status_filter == "Acknowledged Only":
        filtered = filtered[filtered["ack_status"] == "Acknowledged"]

    if filtered.empty:
        st.info("No alerts match the selected filters.")
    else:
        for _, row in filtered.iterrows():
            aid = str(row["alert_id"])
            is_ack = aid in acknowledged_ids
            sev = str(row["severity"]).lower()
            sev_cls = f"sev-{sev}" if sev in ("critical", "high", "medium") else "sev-medium"
            card_cls = f"cp-alert-{sev}" if sev in ("critical", "high", "medium") else "cp-alert-medium"

            col_card, col_btn = st.columns([5.2, 1.0])
            with col_card:
                st.markdown(
                    f"""
                    <div class="cp-alert-card {card_cls}" style="opacity: {'0.6' if is_ack else '1.0'};">
                        <div style="display:flex; flex-wrap:wrap; justify-content:space-between; gap:0.5rem; align-items:center; margin-bottom:0.4rem;">
                            <div style="font-weight:700; color:#111827; font-size:1rem;">
                                📍 {row['location']}
                                <span style="color:#6B7280; font-weight:400; font-size:0.86rem;">• {row['zone']} • {row['category']}</span>
                            </div>
                            <div>
                                <span class="sev-pill {sev_cls}">{row['severity']}</span>
                                <span class="cp-badge" style="margin-left:0.4rem; padding:0.18rem 0.55rem; font-size:0.72rem;">
                                    Score: {row['anomaly_score']:.1f}%
                                </span>
                            </div>
                        </div>
                        <div style="color:#374151; font-size:0.9rem; margin-bottom:0.35rem;">{row['metric_summary']}</div>
                        <div style="display:flex; flex-wrap:wrap; justify-content:space-between; gap:0.5rem; font-size:0.82rem;">
                            <span style="color:#0F766E;"><strong>Recommended Action:</strong> {row['recommended_action']}</span>
                            <span style="color:#6B7280;">Detected: {pd.Timestamp(row['timestamp']).strftime('%Y-%m-%d %H:%M')}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with col_btn:
                st.markdown("<div style='height:1.2rem;'></div>", unsafe_allow_html=True)
                if not is_ack:
                    if st.button("Acknowledge", key=f"ack_{aid}", width="stretch"):
                        acknowledged_ids.add(aid)
                        st.rerun()
                else:
                    if st.button("Restore", key=f"rest_{aid}", width="stretch"):
                        acknowledged_ids.discard(aid)
                        st.rerun()

    # Zero-occupancy HVAC scatter plot
    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
    max_ts = scored_energy_df["timestamp"].max()
    recent = scored_energy_df[scored_energy_df["timestamp"] >= max_ts - pd.Timedelta(hours=72)].copy()
    recent["Point Status"] = recent.apply(
        lambda r: "Zero-Occupancy HVAC Anomaly"
        if r["zero_occ_hvac_flag"] == 1
        else ("Isolation Forest Anomaly" if r["is_anomaly"] else "Normal Operation"),
        axis=1,
    )

    fig_scatter = px.scatter(
        recent,
        x="occupancy_count",
        y="hvac_kwh",
        color="Point Status",
        hover_data=["timestamp", "zone", "sub_location", "anomaly_risk_score"],
        color_discrete_map={
            "Normal Operation": "#0F766E",
            "Isolation Forest Anomaly": "#D97706",
            "Zero-Occupancy HVAC Anomaly": "#DC2626",
        },
        opacity=0.82,
    )
    style_plotly_figure(fig_scatter, height=390, title="HVAC Energy vs. Zone Occupancy (72h Isolation Forest Analysis)")
    fig_scatter.update_xaxes(title_text="Zone Occupancy (People)")
    fig_scatter.update_yaxes(title_text="HVAC Energy (kWh / 15 min)")
    st.plotly_chart(fig_scatter, width="stretch")
