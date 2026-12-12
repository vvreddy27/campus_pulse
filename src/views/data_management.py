"""Data Management view: Simulated data generation, CSV upload, and sample export."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config import DEFAULT_DAYS, DEFAULT_SEED, REQUIRED_ENERGY_COLUMNS
from src.data_generator import generate_full_simulated_dataset, validate_uploaded_energy_csv


def render_data_management(
    energy_df: pd.DataFrame,
    equipment_df: pd.DataFrame,
    active_source: str,
) -> None:
    """Render dataset controls, sample downloads, and validated CSV upload."""
    st.markdown(
        f"""
        <div class="cp-card">
            <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:0.5rem;">
                <div class="cp-section-title" style="margin-bottom:0;">💾 Data Management &amp; Real-World Integration</div>
                <span class="cp-badge">Active Source: {active_source}</span>
            </div>
            <p style="color:#4B5563; font-size:0.88rem; margin-top:0.5rem; margin-bottom:0;">
                CampusPulse runs on deterministic simulated 15-minute campus data by default.
                Download sample CSVs, adjust simulation parameters, or upload historical BMS/smart-meter CSV exports.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_sim, col_up = st.columns(2)

    with col_sim:
        st.markdown('<div class="cp-section-title">🧪 Simulated Campus Data Generator</div>', unsafe_allow_html=True)
        sim_days = st.slider("Simulation History Length (Days)", min_value=7, max_value=30, value=int(st.session_state.get("sim_days", DEFAULT_DAYS)))
        sim_seed = st.number_input("Deterministic Seed", min_value=1, max_value=9999, value=int(st.session_state.get("sim_seed", DEFAULT_SEED)), step=1)

        b1, b2 = st.columns(2)
        with b1:
            if st.button("Regenerate Simulated Data", type="primary", width="stretch"):
                new_e, new_eq = generate_full_simulated_dataset(days=int(sim_days), seed=int(sim_seed))
                st.session_state["sim_days"] = int(sim_days)
                st.session_state["sim_seed"] = int(sim_seed)
                st.session_state["energy_df"] = new_e
                st.session_state["equipment_df"] = new_eq
                st.session_state["data_source"] = f"Simulated (seed={int(sim_seed)}, {int(sim_days)}d)"
                st.session_state["acknowledged_alerts"] = set()
                st.success("Regenerated deterministic simulated dataset.")
                st.rerun()
        with b2:
            if st.button("Reset Defaults", width="stretch"):
                new_e, new_eq = generate_full_simulated_dataset(days=DEFAULT_DAYS, seed=DEFAULT_SEED)
                st.session_state["sim_days"] = DEFAULT_DAYS
                st.session_state["sim_seed"] = DEFAULT_SEED
                st.session_state["energy_df"] = new_e
                st.session_state["equipment_df"] = new_eq
                st.session_state["data_source"] = "Simulated (Default)"
                st.session_state["acknowledged_alerts"] = set()
                st.success("Restored default hackathon dataset.")
                st.rerun()

        st.markdown("<div style='height:0.8rem;'></div>", unsafe_allow_html=True)
        st.markdown('<div class="cp-section-title">⬇️ Download Sample Datasets</div>', unsafe_allow_html=True)

        d1, d2 = st.columns(2)
        with d1:
            st.download_button(
                "Download Energy CSV",
                data=energy_df.to_csv(index=False).encode("utf-8"),
                file_name="campuspulse_simulated_energy_15min.csv",
                mime="text/csv",
                width="stretch",
            )
        with d2:
            st.download_button(
                "Download Equipment CSV",
                data=equipment_df.to_csv(index=False).encode("utf-8"),
                file_name="campuspulse_simulated_equipment_48h.csv",
                mime="text/csv",
                width="stretch",
            )

    with col_up:
        st.markdown('<div class="cp-section-title">📤 Upload Real-World Smart Meter CSV</div>', unsafe_allow_html=True)
        st.caption(
            "Required columns: `" + "`, `".join(REQUIRED_ENERGY_COLUMNS) + "` "
            "(at least 96 unique 15-minute timestamps; zones: Classrooms, Laboratories, Hostels, Administration Blocks)."
        )
        uploaded_file = st.file_uploader("Choose a CSV file", type=["csv"])
        if uploaded_file is not None:
            try:
                raw_df = pd.read_csv(uploaded_file)
                validated_df = validate_uploaded_energy_csv(raw_df)
                st.success(
                    f"Validated {len(validated_df):,} rows across {validated_df['timestamp'].nunique():,} timestamps."
                )
                st.dataframe(validated_df.head(8), width="stretch", hide_index=True)
                if st.button("Activate Uploaded Dataset in Dashboard", type="primary", width="stretch"):
                    st.session_state["energy_df"] = validated_df
                    st.session_state["data_source"] = f"Uploaded CSV ({uploaded_file.name})"
                    st.session_state["acknowledged_alerts"] = set()
                    st.success("Uploaded CSV is now active across Forecasting, Anomaly Detection, Zones, and Simulator!")
                    st.rerun()
            except ValueError as val_err:
                st.error(f"CSV Validation Error: {val_err}")
            except Exception as exc:
                st.error(f"Failed to read CSV file: {exc}")

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
    st.markdown('<div class="cp-section-title">🔎 Active Dataset Summary &amp; Preview</div>', unsafe_allow_html=True)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Zone Rows", f"{len(energy_df):,}")
    m2.metric("Unique 15m Timestamps", f"{energy_df['timestamp'].nunique():,}")
    m3.metric("Start Date", energy_df["timestamp"].min().strftime("%d %b %Y"))
    m4.metric("End Date", energy_df["timestamp"].max().strftime("%d %b %Y"))

    st.dataframe(energy_df.tail(20), width="stretch", hide_index=True)
