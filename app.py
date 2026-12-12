"""CampusPulse – Smart Campus Operations Streamlit Application."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config import (
    APP_SUBTITLE,
    APP_TITLE,
    DEFAULT_DAYS,
    DEFAULT_SEED,
    ELECTRICITY_RATE_INR_PER_KWH,
)
from src.data_generator import generate_full_simulated_dataset
from src.ml_models import detect_anomalies
from src.styles import inject_custom_css
from src.views.anomalies import render_anomalies
from src.views.dashboard import render_dashboard
from src.views.data_management import render_data_management
from src.views.equipment import render_equipment
from src.views.forecasting import render_forecasting
from src.views.simulator_view import render_simulator
from src.views.zones import render_zones

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()


@st.cache_data(show_spinner=False)
def _cached_anomaly_pipeline(
    energy_df: pd.DataFrame,
    equipment_df: pd.DataFrame,
):
    """Run Isolation Forest anomaly detection with Streamlit data caching."""
    return detect_anomalies(energy_df=energy_df, equipment_df=equipment_df)


def _init_session_state() -> None:
    """Initialize deterministic simulated campus data and UI state."""
    if "energy_df" not in st.session_state or "equipment_df" not in st.session_state:
        energy_df, equipment_df = generate_full_simulated_dataset(
            days=DEFAULT_DAYS,
            seed=DEFAULT_SEED,
        )
        st.session_state["energy_df"] = energy_df
        st.session_state["equipment_df"] = equipment_df
        st.session_state["data_source"] = "Simulated (Default)"
        st.session_state["sim_days"] = DEFAULT_DAYS
        st.session_state["sim_seed"] = DEFAULT_SEED

    if "sim_delta_c" not in st.session_state:
        st.session_state["sim_delta_c"] = 2.0

    if "acknowledged_alerts" not in st.session_state:
        st.session_state["acknowledged_alerts"] = set()


def main() -> None:
    """Render sidebar navigation, hero banner, and selected operational view."""
    _init_session_state()

    energy_df: pd.DataFrame = st.session_state["energy_df"]
    equipment_df: pd.DataFrame = st.session_state["equipment_df"]
    data_source: str = st.session_state["data_source"]
    acknowledged_ids: set = st.session_state["acknowledged_alerts"]

    alerts_df, scored_energy_df, equipment_status_df = _cached_anomaly_pipeline(
        energy_df, equipment_df
    )
    active_alert_count = (
        int((~alerts_df["alert_id"].isin(acknowledged_ids)).sum())
        if not alerts_df.empty
        else 0
    )

    with st.sidebar:
        st.markdown(
            """
            <div style="padding: 0.4rem 0 0.8rem 0;">
                <div style="font-size:1.25rem; font-weight:700; color:#0F766E; letter-spacing:-0.01em;">⚡ CampusPulse</div>
                <div style="font-size:0.78rem; color:#6B7280;">Smart Campus Operations</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        page = st.radio(
            "Navigation",
            [
                "📊 Dashboard",
                "🔮 Energy Forecasting",
                "🚨 Anomaly Detection",
                "🏫 Campus Zones",
                "🎛️ What-If Simulator",
                "⚙️ Equipment Monitoring",
                "💾 Data Management",
            ],
            label_visibility="collapsed",
        )

        st.markdown("---")
        st.markdown(
            f"""
            <div style="font-size:0.82rem; color:#374151; line-height:1.6;">
                <div><strong>Dataset:</strong> <span style="color:#0F766E; font-weight:600;">{data_source}</span></div>
                <div><strong>Tariff Rate:</strong> ₹{ELECTRICITY_RATE_INR_PER_KWH:.0f} / kWh</div>
                <div><strong>Forecast Model:</strong> Random Forest</div>
                <div><strong>Anomaly Model:</strong> Isolation Forest</div>
                <div><strong>Active Alerts:</strong> <span style="color:#DC2626; font-weight:600;">{active_alert_count}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Top Hero Header
    is_sim = "Simulated" in data_source
    source_badge_cls = "cp-badge cp-badge-sim" if is_sim else "cp-badge"
    st.markdown(
        f"""
        <div class="cp-hero">
            <div>
                <h1 class="cp-hero-title">{APP_TITLE}</h1>
                <div class="cp-hero-sub">{APP_SUBTITLE}</div>
            </div>
            <div style="display:flex; flex-wrap:wrap; gap:0.5rem;">
                <span class="{source_badge_cls}">● {data_source}</span>
                <span class="cp-badge">🚨 {active_alert_count} Active Alerts</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if page == "📊 Dashboard":
        render_dashboard(
            energy_df=energy_df,
            scored_energy_df=scored_energy_df,
            alerts_df=alerts_df,
            acknowledged_ids=acknowledged_ids,
            sim_delta_c=float(st.session_state["sim_delta_c"]),
        )
    elif page == "🔮 Energy Forecasting":
        render_forecasting(energy_df=energy_df)
    elif page == "🚨 Anomaly Detection":
        render_anomalies(
            alerts_df=alerts_df,
            scored_energy_df=scored_energy_df,
            acknowledged_ids=acknowledged_ids,
        )
    elif page == "🏫 Campus Zones":
        render_zones(
            energy_df=energy_df,
            equipment_status_df=equipment_status_df,
        )
    elif page == "🎛️ What-If Simulator":
        render_simulator(energy_df=energy_df)
    elif page == "⚙️ Equipment Monitoring":
        render_equipment(
            equipment_df=equipment_df,
            equipment_status_df=equipment_status_df,
        )
    elif page == "💾 Data Management":
        render_data_management(
            energy_df=energy_df,
            equipment_df=equipment_df,
            active_source=data_source,
        )


if __name__ == "__main__":
    main()
