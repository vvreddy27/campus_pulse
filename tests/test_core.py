"""Automated unit and integration tests for CampusPulse core modules."""

from __future__ import annotations

import pandas as pd
import pytest

from src.config import ELECTRICITY_RATE_INR_PER_KWH, ZONES
from src.data_generator import (
    generate_campus_energy_data,
    generate_full_simulated_dataset,
    validate_uploaded_energy_csv,
)
from src.ml_models import detect_anomalies, train_and_forecast_energy
from src.simulator import run_hvac_what_if_simulation


def test_deterministic_data_generation() -> None:
    """Data generator must return identical datasets for the same seed (no random refresh drift)."""
    e1, eq1 = generate_full_simulated_dataset(days=7, seed=42)
    e2, eq2 = generate_full_simulated_dataset(days=7, seed=42)
    pd.testing.assert_frame_equal(e1, e2)
    pd.testing.assert_frame_equal(eq1, eq2)
    assert set(e1["zone"].unique()) == set(ZONES)
    assert set(eq1["category"].unique()) == {"AC", "Pumps", "Chillers", "Lifts"}


def test_random_forest_forecasting_metrics_and_horizon() -> None:
    """Random Forest forecaster must produce valid 24h (96-step) forecast and error metrics."""
    energy_df = generate_campus_energy_data(days=10, seed=42)
    res = train_and_forecast_energy(energy_df, zone_filter="All Campus")
    assert len(res.future_df) == 96
    assert (res.future_df["predicted_kwh"] >= 0).all()
    assert res.metrics["mae_kwh"] >= 0
    assert res.metrics["rmse_kwh"] >= 0
    assert res.metrics["r2_score"] > 0.5


def test_isolation_forest_detects_required_locations() -> None:
    """Isolation Forest pipeline must surface Lab 3, Chiller 2, and Hostel B alerts."""
    energy_df, equipment_df = generate_full_simulated_dataset(days=14, seed=42)
    alerts_df, scored_df, eq_status_df = detect_anomalies(energy_df, equipment_df)

    assert not alerts_df.empty
    assert not eq_status_df.empty
    locations = " ".join(alerts_df["location"].astype(str).tolist())
    assert "Lab 3" in locations
    assert "Chiller 2" in locations
    assert "Hostel B" in locations
    assert (scored_df["zero_occ_hvac_flag"] == 1).any()


def test_what_if_simulator_tariff_and_bounds() -> None:
    """Simulator must calculate ₹8/kWh savings accurately for ±4°C setpoint changes."""
    energy_df = generate_campus_energy_data(days=7, seed=42)
    pos_res = run_hvac_what_if_simulation(energy_df, delta_temp_c=2.0)
    neg_res = run_hvac_what_if_simulation(energy_df, delta_temp_c=-2.0)

    assert pos_res.daily_kwh_savings > 0
    assert pos_res.daily_cost_savings_inr == pytest.approx(
        round(pos_res.daily_kwh_savings * ELECTRICITY_RATE_INR_PER_KWH, 0), abs=5
    )
    assert neg_res.daily_kwh_savings < 0


def test_csv_upload_validation() -> None:
    """CSV validator must accept valid schemas and reject malformed uploads."""
    valid_df = generate_campus_energy_data(days=3, seed=42)
    validated = validate_uploaded_energy_csv(valid_df)
    assert (validated["data_source"] == "Uploaded CSV").all()

    bad_df = valid_df.drop(columns=["hvac_kwh"])
    with pytest.raises(ValueError, match="Missing required columns"):
        validate_uploaded_energy_csv(bad_df)

    too_short = valid_df.head(20)
    with pytest.raises(ValueError, match="at least 96 unique"):
        validate_uploaded_energy_csv(too_short)
