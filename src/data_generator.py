"""Deterministic simulated campus energy and equipment telemetry generator."""

from __future__ import annotations

from datetime import datetime
from typing import Tuple

import numpy as np
import pandas as pd

from src.config import (
    BASELINE_HVAC_SETPOINT_C,
    DEFAULT_DAYS,
    DEFAULT_SEED,
    EQUIPMENT_CATALOG,
    INTERVAL_MINUTES,
    REQUIRED_ENERGY_COLUMNS,
    ZONE_METADATA,
    ZONES,
)

# Fixed anchor timestamp for deterministic hackathon demos
SIMULATION_END_TIMESTAMP = pd.Timestamp("2026-12-12 11:30:00")


def _outdoor_temperature_profile(timestamps: pd.DatetimeIndex, rng: np.random.Generator) -> np.ndarray:
    """Generate realistic diurnal ambient temperature curve (°C)."""
    hours = timestamps.hour + timestamps.minute / 60.0
    day_index = (timestamps - timestamps[0]).total_seconds() / 86400.0
    diurnal = 27.5 + 5.8 * np.sin((hours - 9.0) * np.pi / 12.0)
    synoptic = 1.4 * np.sin(day_index * 2.0 * np.pi / 7.0)
    noise = rng.normal(0.0, 0.35, size=len(timestamps))
    return np.round(diurnal + synoptic + noise, 2)


def _zone_occupancy_profile(
    zone: str,
    timestamps: pd.DatetimeIndex,
    rng: np.random.Generator,
) -> np.ndarray:
    """Return realistic 15-min occupancy counts per zone."""
    hours = timestamps.hour + timestamps.minute / 60.0
    is_weekend = timestamps.day_of_week >= 5
    cap = ZONE_METADATA[zone]["capacity"]

    if zone == "Classrooms":
        weekday_curve = np.exp(-0.5 * ((hours - 11.5) / 2.6) ** 2) * 0.78 + np.exp(
            -0.5 * ((hours - 15.0) / 1.8) ** 2
        ) * 0.42
        weekday_curve = np.where((hours >= 7.5) & (hours <= 18.0), weekday_curve, 0.0)
        weekend_curve = np.where((hours >= 9.0) & (hours <= 14.0), 0.06, 0.0)
        frac = np.where(is_weekend, weekend_curve, np.clip(weekday_curve, 0.0, 0.92))

    elif zone == "Laboratories":
        weekday_curve = np.exp(-0.5 * ((hours - 14.0) / 3.5) ** 2) * 0.85
        weekday_curve = np.where((hours >= 8.5) & (hours <= 21.0), weekday_curve, 0.0)
        weekend_curve = np.where((hours >= 10.0) & (hours <= 17.0), 0.22, 0.0)
        frac = np.where(is_weekend, weekend_curve, np.clip(weekday_curve, 0.0, 0.90))

    elif zone == "Hostels":
        # High in evening & night, lower during academic hours
        day_dip = 1.0 - 0.68 * np.exp(-0.5 * ((hours - 13.0) / 3.0) ** 2)
        weekend_dip = 1.0 - 0.32 * np.exp(-0.5 * ((hours - 14.0) / 3.0) ** 2)
        frac = np.where(is_weekend, weekend_dip * 0.88, day_dip * 0.86)
        frac = np.clip(frac, 0.15, 0.95)

    else:  # Administration Blocks
        weekday_curve = np.exp(-0.5 * ((hours - 13.0) / 2.8) ** 2) * 0.88
        weekday_curve = np.where((hours >= 8.75) & (hours <= 18.25), weekday_curve, 0.0)
        weekend_curve = np.where((hours >= 10.0) & (hours <= 13.0), 0.04, 0.0)
        frac = np.where(is_weekend, weekend_curve, np.clip(weekday_curve, 0.0, 0.92))

    noise = rng.normal(1.0, 0.04, size=len(timestamps))
    occ = np.round(cap * frac * noise).astype(int)
    occ = np.clip(occ, 0, cap)
    # Force strict zero occupancy during deep night for non-hostels
    if zone in ("Classrooms", "Administration Blocks"):
        occ = np.where((hours < 7.0) | (hours > 20.5), 0, occ)
    elif zone == "Laboratories":
        occ = np.where((hours < 7.5) | (hours > 22.0), 0, occ)
    return occ


def generate_campus_energy_data(
    days: int = DEFAULT_DAYS,
    seed: int = DEFAULT_SEED,
    end_timestamp: pd.Timestamp = SIMULATION_END_TIMESTAMP,
) -> pd.DataFrame:
    """Generate deterministic 15-minute simulated campus energy consumption data."""
    rng = np.random.default_rng(seed)
    n_intervals = days * (24 * 60 // INTERVAL_MINUTES)
    timestamps = pd.date_range(
        end=end_timestamp,
        periods=n_intervals,
        freq=f"{INTERVAL_MINUTES}min",
    )
    outdoor_temp = _outdoor_temperature_profile(timestamps, rng)
    interval_hours = INTERVAL_MINUTES / 60.0

    rows = []
    for zone in ZONES:
        meta = ZONE_METADATA[zone]
        occ = _zone_occupancy_profile(zone, timestamps, rng)
        occ_ratio = occ / max(meta["capacity"], 1)

        # Thermal cooling demand factor (increases above 22°C)
        cooling_drive = np.clip((outdoor_temp - 20.0) / 14.0, 0.15, 1.35)
        base_kw = meta["base_load_kw"]
        variable_kw = (meta["peak_load_kw"] - base_kw) * (0.65 * occ_ratio + 0.35 * occ_ratio * cooling_drive)
        total_kw = base_kw + variable_kw + rng.normal(0.0, 2.2, size=n_intervals)
        total_kw = np.clip(total_kw, base_kw * 0.7, meta["peak_load_kw"] * 1.18)

        hvac_share = meta["hvac_share"] * (0.75 + 0.35 * cooling_drive)
        hvac_share = np.clip(hvac_share, 0.25, 0.74)

        energy_kwh = total_kw * interval_hours
        hvac_kwh = energy_kwh * hvac_share
        lighting_eq_kwh = energy_kwh - hvac_kwh
        hvac_active = hvac_kwh > (base_kw * interval_hours * 0.22)

        sub_loc = {
            "Classrooms": "Academic Block A",
            "Laboratories": "Lab 3",
            "Hostels": "Hostel B",
            "Administration Blocks": "Admin Tower",
        }[zone]

        zone_df = pd.DataFrame(
            {
                "timestamp": timestamps,
                "zone": zone,
                "sub_location": sub_loc,
                "energy_kwh": np.round(energy_kwh, 3),
                "hvac_kwh": np.round(hvac_kwh, 3),
                "lighting_equipment_kwh": np.round(lighting_eq_kwh, 3),
                "occupancy_count": occ,
                "outdoor_temp_c": outdoor_temp,
                "hvac_setpoint_c": BASELINE_HVAC_SETPOINT_C,
                "hvac_active": hvac_active,
                "data_source": "Simulated",
            }
        )
        rows.append(zone_df)

    df = pd.concat(rows, ignore_index=True)

    # Inject realistic, physically grounded anomalies for hackathon demonstration
    # 1) Lab 3: HVAC running at high load with zero occupancy during early morning (01:00–05:30 on latest day)
    latest_date = timestamps.max().normalize()
    lab3_mask = (
        (df["zone"] == "Laboratories")
        & (df["timestamp"] >= latest_date + pd.Timedelta(hours=1))
        & (df["timestamp"] <= latest_date + pd.Timedelta(hours=5, minutes=30))
    )
    df.loc[lab3_mask, "occupancy_count"] = 0
    df.loc[lab3_mask, "hvac_kwh"] = np.round(rng.uniform(22.0, 26.5, size=lab3_mask.sum()), 3)
    df.loc[lab3_mask, "energy_kwh"] = np.round(
        df.loc[lab3_mask, "hvac_kwh"] + df.loc[lab3_mask, "lighting_equipment_kwh"] * 1.15, 3
    )
    df.loc[lab3_mask, "hvac_active"] = True

    # Also keep an active zero-occupancy HVAC event in Lab 3 right before latest timestamp if morning,
    # or on a lab wing during the most recent off-peak window (09:00-10:15 simulated maintenance idle)
    lab3_recent_mask = (
        (df["zone"] == "Laboratories")
        & (df["timestamp"] >= end_timestamp - pd.Timedelta(minutes=45))
        & (df["timestamp"] <= end_timestamp)
    )
    # Keep normal occupied lab readings during daytime, and inject a second zero-occupancy HVAC event yesterday night
    prev_night_mask = (
        (df["zone"] == "Laboratories")
        & (df["timestamp"] >= latest_date - pd.Timedelta(hours=22))
        & (df["timestamp"] <= latest_date - pd.Timedelta(hours=19))
    )
    df.loc[prev_night_mask, "occupancy_count"] = 0
    df.loc[prev_night_mask, "hvac_kwh"] = np.round(rng.uniform(20.5, 24.5, size=prev_night_mask.sum()), 3)
    df.loc[prev_night_mask, "energy_kwh"] = np.round(
        df.loc[prev_night_mask, "hvac_kwh"] + df.loc[prev_night_mask, "lighting_equipment_kwh"], 3
    )
    df.loc[prev_night_mask, "hvac_active"] = True

    # 2) Hostel B: Unusual midday electrical & HVAC surge when wing occupancy drops near zero (latest day 10:00–11:30)
    hostel_mask = (
        (df["zone"] == "Hostels")
        & (df["timestamp"] >= end_timestamp - pd.Timedelta(minutes=90))
        & (df["timestamp"] <= end_timestamp)
    )
    df.loc[hostel_mask, "occupancy_count"] = 0
    df.loc[hostel_mask, "hvac_kwh"] = np.round(rng.uniform(31.0, 36.5, size=hostel_mask.sum()), 3)
    df.loc[hostel_mask, "energy_kwh"] = np.round(
        df.loc[hostel_mask, "hvac_kwh"] + rng.uniform(28.0, 34.0, size=hostel_mask.sum()), 3
    )
    df.loc[hostel_mask, "hvac_active"] = True
    # Ensure daytime lab occupancy stays populated if mask touched it
    _ = lab3_recent_mask

    df = df.sort_values(["timestamp", "zone"]).reset_index(drop=True)
    return df


def generate_equipment_telemetry(
    energy_df: pd.DataFrame,
    hours_history: int = 48,
    seed: int = DEFAULT_SEED,
) -> pd.DataFrame:
    """Generate deterministic equipment telemetry (AC, pumps, chillers, lifts) aligned with energy_df."""
    rng = np.random.default_rng(seed + 101)
    max_ts = energy_df["timestamp"].max()
    min_ts = max_ts - pd.Timedelta(hours=hours_history)
    window_df = energy_df[energy_df["timestamp"] >= min_ts].copy()

    # Map zone occupancy & outdoor temp per timestamp
    zone_lookup = window_df.set_index(["timestamp", "zone"])
    unique_ts = np.sort(window_df["timestamp"].unique())

    records = []
    for eq in EQUIPMENT_CATALOG:
        eq_id = eq["equipment_id"]
        zone = eq["zone"]
        rated_a = eq["rated_current_a"]
        base_temp = eq["normal_temp_c"]
        rated_kw = eq["rated_power_kw"]

        for ts in unique_ts:
            row = zone_lookup.loc[(ts, zone)]
            occ = int(row["occupancy_count"])
            outdoor_t = float(row["outdoor_temp_c"])
            cap = ZONE_METADATA[zone]["capacity"]
            load_factor = np.clip(0.25 + 0.70 * (occ / max(cap, 1)), 0.12, 0.98)

            # Lifts and pumps cycle more lightly overnight
            hour = pd.Timestamp(ts).hour
            if eq["category"] == "Lifts" and (hour < 7 or hour > 22):
                load_factor = 0.08

            current_a = rated_a * load_factor + rng.normal(0.0, rated_a * 0.03)
            temp_c = base_temp + 0.28 * (outdoor_t - 26.0) + 4.5 * load_factor + rng.normal(0.0, 0.55)
            power_kw = rated_kw * (current_a / rated_a)

            records.append(
                {
                    "timestamp": pd.Timestamp(ts),
                    "equipment_id": eq_id,
                    "equipment_name": eq["name"],
                    "category": eq["category"],
                    "zone": zone,
                    "location": eq["location"],
                    "temperature_c": round(float(max(18.0, temp_c)), 2),
                    "current_a": round(float(max(1.5, current_a)), 2),
                    "power_kw": round(float(max(0.5, power_kw)), 2),
                    "occupancy_count": occ,
                    "rated_current_a": rated_a,
                    "normal_temp_c": base_temp,
                    "data_source": "Simulated",
                }
            )

    eq_df = pd.DataFrame(records)

    # Inject realistic equipment anomalies in the latest readings for:
    # 1) Chiller 2: overheating & overcurrent fault
    ch2_mask = (eq_df["equipment_name"] == "Chiller 2") & (
        eq_df["timestamp"] >= max_ts - pd.Timedelta(minutes=90)
    )
    eq_df.loc[ch2_mask, "temperature_c"] = np.round(rng.uniform(59.5, 64.2, size=ch2_mask.sum()), 2)
    eq_df.loc[ch2_mask, "current_a"] = np.round(rng.uniform(158.0, 171.0, size=ch2_mask.sum()), 2)
    eq_df.loc[ch2_mask, "power_kw"] = np.round(eq_df.loc[ch2_mask, "current_a"] * 0.66, 2)

    # 2) Lab 3 HVAC AHU: running at high load with 0 occupancy (align with Lab 3 anomaly + latest warning)
    lab3_eq_mask = (eq_df["location"] == "Lab 3") & (eq_df["occupancy_count"] == 0)
    eq_df.loc[lab3_eq_mask, "current_a"] = np.round(rng.uniform(33.5, 37.5, size=lab3_eq_mask.sum()), 2)
    eq_df.loc[lab3_eq_mask, "temperature_c"] = np.round(rng.uniform(31.0, 34.0, size=lab3_eq_mask.sum()), 2)
    eq_df.loc[lab3_eq_mask, "power_kw"] = np.round(eq_df.loc[lab3_eq_mask, "current_a"] * 0.64, 2)

    # 3) Hostel B Cooling Unit: elevated coil temp & abnormal current spike during 0 occupancy
    hb_eq_mask = (eq_df["location"] == "Hostel B") & (
        eq_df["timestamp"] >= max_ts - pd.Timedelta(minutes=90)
    )
    eq_df.loc[hb_eq_mask, "temperature_c"] = np.round(rng.uniform(44.5, 48.5, size=hb_eq_mask.sum()), 2)
    eq_df.loc[hb_eq_mask, "current_a"] = np.round(rng.uniform(63.0, 70.5, size=hb_eq_mask.sum()), 2)
    eq_df.loc[hb_eq_mask, "occupancy_count"] = 0
    eq_df.loc[hb_eq_mask, "power_kw"] = np.round(eq_df.loc[hb_eq_mask, "current_a"] * 0.63, 2)

    return eq_df.sort_values(["timestamp", "equipment_id"]).reset_index(drop=True)


def generate_full_simulated_dataset(
    days: int = DEFAULT_DAYS,
    seed: int = DEFAULT_SEED,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Return both campus 15-min energy DataFrame and equipment telemetry DataFrame."""
    energy_df = generate_campus_energy_data(days=days, seed=seed)
    equipment_df = generate_equipment_telemetry(energy_df=energy_df, hours_history=48, seed=seed)
    return energy_df, equipment_df


def validate_uploaded_energy_csv(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Validate and normalize an uploaded CSV into CampusPulse's energy schema."""
    if raw_df is None or raw_df.empty:
        raise ValueError("Uploaded CSV file is empty.")

    df = raw_df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]

    missing = [col for col in REQUIRED_ENERGY_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(
            f"Missing required columns: {', '.join(missing)}. "
            f"Required columns are: {', '.join(REQUIRED_ENERGY_COLUMNS)}."
        )

    try:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="raise")
    except Exception as exc:
        raise ValueError(f"Invalid 'timestamp' format: {exc}") from exc

    numeric_cols = ["energy_kwh", "hvac_kwh", "occupancy_count", "outdoor_temp_c"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if df[col].isna().any():
            raise ValueError(f"Column '{col}' contains non-numeric or missing values.")

    if (df["energy_kwh"] < 0).any() or (df["hvac_kwh"] < 0).any() or (df["occupancy_count"] < 0).any():
        raise ValueError("Energy and occupancy values cannot be negative.")

    df["zone"] = df["zone"].astype(str).str.strip()
    valid_zones = set(ZONES)
    invalid_zones = set(df["zone"].unique()) - valid_zones
    if invalid_zones:
        raise ValueError(
            f"Unsupported zone names: {', '.join(sorted(invalid_zones))}. "
            f"Allowed zones: {', '.join(ZONES)}."
        )

    if "lighting_equipment_kwh" not in df.columns:
        df["lighting_equipment_kwh"] = np.maximum(df["energy_kwh"] - df["hvac_kwh"], 0.0)
    if "hvac_setpoint_c" not in df.columns:
        df["hvac_setpoint_c"] = BASELINE_HVAC_SETPOINT_C
    if "hvac_active" not in df.columns:
        df["hvac_active"] = df["hvac_kwh"] > 1.0
    if "sub_location" not in df.columns:
        sub_map = {
            "Classrooms": "Academic Block A",
            "Laboratories": "Lab 3",
            "Hostels": "Hostel B",
            "Administration Blocks": "Admin Tower",
        }
        df["sub_location"] = df["zone"].map(sub_map)

    df["data_source"] = "Uploaded CSV"
    df = df.sort_values(["timestamp", "zone"]).reset_index(drop=True)
    if df["timestamp"].nunique() < 96:
        raise ValueError(
            "Uploaded dataset must contain at least 96 unique 15-minute timestamps (24 hours) "
            "for Random Forest forecasting."
        )
    return df
