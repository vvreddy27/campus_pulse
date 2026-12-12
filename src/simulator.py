"""What-If HVAC setpoint savings simulator (clearly labeled as simulated estimates)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

import numpy as np
import pandas as pd

from src.config import BASELINE_HVAC_SETPOINT_C, ELECTRICITY_RATE_INR_PER_KWH


@dataclass
class SimulationResult:
    """Outputs of the HVAC setpoint what-if simulation."""

    baseline_setpoint_c: float
    simulated_setpoint_c: float
    delta_temp_c: float
    before_daily_kwh: float
    after_daily_kwh: float
    daily_kwh_savings: float
    savings_pct: float
    before_daily_cost_inr: float
    after_daily_cost_inr: float
    daily_cost_savings_inr: float
    monthly_cost_savings_inr: float
    annual_cost_savings_inr: float
    hourly_comparison_df: pd.DataFrame
    zone_comparison_df: pd.DataFrame


def run_hvac_what_if_simulation(
    energy_df: pd.DataFrame,
    delta_temp_c: float,
    zone_filter: str = "All Campus",
    tariff_inr_per_kwh: float = ELECTRICITY_RATE_INR_PER_KWH,
) -> SimulationResult:
    """Simulate impact of changing HVAC temperature setpoint by up to ±4°C.

    Positive delta_temp_c raises cooling setpoint (saves HVAC energy ~7% per °C).
    Negative delta_temp_c lowers cooling setpoint (increases HVAC energy ~7.5% per °C).
    """
    max_ts = energy_df["timestamp"].max()
    last_24h = energy_df[energy_df["timestamp"] > max_ts - pd.Timedelta(hours=24)].copy()
    if zone_filter != "All Campus":
        last_24h = last_24h[last_24h["zone"] == zone_filter].copy()

    if last_24h.empty:
        raise ValueError("No data available in the latest 24-hour window for simulation.")

    # Empirical ASHRAE / BEE thermal sensitivity factor (~7% HVAC savings per +1°C setpoint increase)
    if delta_temp_c >= 0:
        hvac_multiplier = max(0.68, 1.0 - 0.07 * delta_temp_c)
    else:
        hvac_multiplier = 1.0 + 0.075 * abs(delta_temp_c)

    last_24h["sim_hvac_kwh"] = np.round(last_24h["hvac_kwh"] * hvac_multiplier, 3)
    non_hvac = np.maximum(last_24h["energy_kwh"] - last_24h["hvac_kwh"], 0.0)
    last_24h["sim_energy_kwh"] = np.round(non_hvac + last_24h["sim_hvac_kwh"], 3)

    before_kwh = float(last_24h["energy_kwh"].sum())
    after_kwh = float(last_24h["sim_energy_kwh"].sum())
    kwh_savings = before_kwh - after_kwh
    savings_pct = (kwh_savings / before_kwh * 100.0) if before_kwh > 0 else 0.0

    before_cost = before_kwh * tariff_inr_per_kwh
    after_cost = after_kwh * tariff_inr_per_kwh
    daily_cost_savings = kwh_savings * tariff_inr_per_kwh

    # Hourly comparison curve
    last_24h["hour_bucket"] = last_24h["timestamp"].dt.floor("h")
    hourly_df = (
        last_24h.groupby("hour_bucket", as_index=False)
        .agg(
            before_kwh=("energy_kwh", "sum"),
            after_kwh=("sim_energy_kwh", "sum"),
        )
        .sort_values("hour_bucket")
    )
    hourly_df["kwh_saved"] = np.round(hourly_df["before_kwh"] - hourly_df["after_kwh"], 2)

    # Zone breakdown
    zone_df = (
        last_24h.groupby("zone", as_index=False)
        .agg(
            before_kwh=("energy_kwh", "sum"),
            after_kwh=("sim_energy_kwh", "sum"),
        )
        .sort_values("before_kwh", ascending=False)
    )
    zone_df["kwh_saved"] = np.round(zone_df["before_kwh"] - zone_df["after_kwh"], 2)
    zone_df["cost_saved_inr"] = np.round(zone_df["kwh_saved"] * tariff_inr_per_kwh, 2)

    return SimulationResult(
        baseline_setpoint_c=BASELINE_HVAC_SETPOINT_C,
        simulated_setpoint_c=round(BASELINE_HVAC_SETPOINT_C + delta_temp_c, 1),
        delta_temp_c=round(delta_temp_c, 1),
        before_daily_kwh=round(before_kwh, 1),
        after_daily_kwh=round(after_kwh, 1),
        daily_kwh_savings=round(kwh_savings, 1),
        savings_pct=round(savings_pct, 2),
        before_daily_cost_inr=round(before_cost, 0),
        after_daily_cost_inr=round(after_cost, 0),
        daily_cost_savings_inr=round(daily_cost_savings, 0),
        monthly_cost_savings_inr=round(daily_cost_savings * 30.0, 0),
        annual_cost_savings_inr=round(daily_cost_savings * 365.0, 0),
        hourly_comparison_df=hourly_df,
        zone_comparison_df=zone_df,
    )
