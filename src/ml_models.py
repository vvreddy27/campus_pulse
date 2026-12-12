"""Scikit-learn Random Forest forecasting and Isolation Forest anomaly detection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from src.config import DEFAULT_SEED, INTERVAL_MINUTES, INTERVALS_PER_DAY


@dataclass
class ForecastResult:
    """Container for Random Forest energy forecast outputs and validation metrics."""

    validation_df: pd.DataFrame
    future_df: pd.DataFrame
    feature_importance_df: pd.DataFrame
    metrics: Dict[str, float]
    target_scope: str


def _build_time_series_features(series_df: pd.DataFrame) -> pd.DataFrame:
    """Create calendar, weather, occupancy, and lag features for 15-min energy forecasting."""
    df = series_df.sort_values("timestamp").reset_index(drop=True).copy()
    hours = df["timestamp"].dt.hour + df["timestamp"].dt.minute / 60.0
    dow = df["timestamp"].dt.day_of_week

    df["hour_sin"] = np.sin(2.0 * np.pi * hours / 24.0)
    df["hour_cos"] = np.cos(2.0 * np.pi * hours / 24.0)
    df["dow_sin"] = np.sin(2.0 * np.pi * dow / 7.0)
    df["dow_cos"] = np.cos(2.0 * np.pi * dow / 7.0)
    df["is_weekend"] = (dow >= 5).astype(int)

    df["lag_1"] = df["energy_kwh"].shift(1)
    df["lag_4"] = df["energy_kwh"].shift(4)
    df["lag_96"] = df["energy_kwh"].shift(INTERVALS_PER_DAY)
    df["rolling_mean_4"] = df["energy_kwh"].shift(1).rolling(4, min_periods=1).mean()
    return df


FEATURE_COLS = [
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "is_weekend",
    "occupancy_count",
    "outdoor_temp_c",
    "lag_1",
    "lag_4",
    "lag_96",
    "rolling_mean_4",
]


def train_and_forecast_energy(
    energy_df: pd.DataFrame,
    zone_filter: Optional[str] = None,
    seed: int = DEFAULT_SEED,
) -> ForecastResult:
    """Train RandomForestRegressor on 15-min data, evaluate last 24h, and forecast next 24h."""
    if zone_filter and zone_filter != "All Campus":
        scoped = energy_df[energy_df["zone"] == zone_filter].copy()
        scope_label = zone_filter
    else:
        scoped = (
            energy_df.groupby("timestamp", as_index=False)
            .agg(
                energy_kwh=("energy_kwh", "sum"),
                hvac_kwh=("hvac_kwh", "sum"),
                occupancy_count=("occupancy_count", "sum"),
                outdoor_temp_c=("outdoor_temp_c", "mean"),
            )
        )
        scope_label = "All Campus"

    feat_df = _build_time_series_features(scoped).dropna().reset_index(drop=True)
    if len(feat_df) < INTERVALS_PER_DAY + 24:
        raise ValueError("Not enough historical 15-minute intervals to train the Random Forest forecaster.")

    val_size = min(INTERVALS_PER_DAY, max(24, len(feat_df) // 5))
    train_df = feat_df.iloc[:-val_size]
    val_df = feat_df.iloc[-val_size:].copy()

    rf_val = RandomForestRegressor(
        n_estimators=160,
        max_depth=14,
        min_samples_leaf=2,
        random_state=seed,
        n_jobs=-1,
    )
    rf_val.fit(train_df[FEATURE_COLS], train_df["energy_kwh"])
    val_preds = rf_val.predict(val_df[FEATURE_COLS])
    val_df["predicted_kwh"] = np.round(val_preds, 3)

    # Validation metrics
    y_true = val_df["energy_kwh"].to_numpy()
    y_pred = val_df["predicted_kwh"].to_numpy()
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    nonzero_mask = y_true > 1e-3
    mape = float(
        np.mean(np.abs((y_true[nonzero_mask] - y_pred[nonzero_mask]) / y_true[nonzero_mask])) * 100.0
    ) if nonzero_mask.any() else 0.0
    r2 = float(r2_score(y_true, y_pred))

    # Refit on full feature set for next 24h (96 x 15-min steps) recursive forecast
    rf_full = RandomForestRegressor(
        n_estimators=180,
        max_depth=14,
        min_samples_leaf=2,
        random_state=seed,
        n_jobs=-1,
    )
    rf_full.fit(feat_df[FEATURE_COLS], feat_df["energy_kwh"])

    # Empirical profile by (is_weekend, slot_of_day) for expected occupancy & outdoor temp
    scoped_sorted = scoped.sort_values("timestamp").reset_index(drop=True)
    scoped_sorted["is_weekend"] = (scoped_sorted["timestamp"].dt.day_of_week >= 5).astype(int)
    scoped_sorted["slot"] = scoped_sorted["timestamp"].dt.hour * 4 + scoped_sorted["timestamp"].dt.minute // 15
    profile = scoped_sorted.groupby(["is_weekend", "slot"], as_index=False).agg(
        occupancy_count=("occupancy_count", "median"),
        outdoor_temp_c=("outdoor_temp_c", "median"),
        energy_kwh_med=("energy_kwh", "median"),
    )
    profile_lookup = profile.set_index(["is_weekend", "slot"])

    history_kwh = scoped_sorted["energy_kwh"].tolist()
    last_ts = scoped_sorted["timestamp"].max()

    future_rows = []
    for step in range(1, INTERVALS_PER_DAY + 1):
        ts = last_ts + pd.Timedelta(minutes=INTERVAL_MINUTES * step)
        hours = ts.hour + ts.minute / 60.0
        dow = ts.day_of_week
        is_wknd = int(dow >= 5)
        slot = ts.hour * 4 + ts.minute // 15

        if (is_wknd, slot) in profile_lookup.index:
            prof_row = profile_lookup.loc[(is_wknd, slot)]
            exp_occ = float(prof_row["occupancy_count"])
            exp_temp = float(prof_row["outdoor_temp_c"])
        else:
            exp_occ = float(scoped_sorted["occupancy_count"].median())
            exp_temp = float(scoped_sorted["outdoor_temp_c"].median())

        lag_1 = history_kwh[-1]
        lag_4 = history_kwh[-4] if len(history_kwh) >= 4 else history_kwh[0]
        lag_96 = history_kwh[-INTERVALS_PER_DAY] if len(history_kwh) >= INTERVALS_PER_DAY else lag_4
        rolling_4 = float(np.mean(history_kwh[-4:]))

        x_row = pd.DataFrame(
            [
                {
                    "hour_sin": np.sin(2.0 * np.pi * hours / 24.0),
                    "hour_cos": np.cos(2.0 * np.pi * hours / 24.0),
                    "dow_sin": np.sin(2.0 * np.pi * dow / 7.0),
                    "dow_cos": np.cos(2.0 * np.pi * dow / 7.0),
                    "is_weekend": is_wknd,
                    "occupancy_count": exp_occ,
                    "outdoor_temp_c": exp_temp,
                    "lag_1": lag_1,
                    "lag_4": lag_4,
                    "lag_96": lag_96,
                    "rolling_mean_4": rolling_4,
                }
            ]
        )

        tree_preds = np.array([tree.predict(x_row[FEATURE_COLS].to_numpy())[0] for tree in rf_full.estimators_])
        pred_mean = float(np.mean(tree_preds))
        pred_std = float(np.std(tree_preds))

        history_kwh.append(pred_mean)
        future_rows.append(
            {
                "timestamp": ts,
                "predicted_kwh": round(pred_mean, 3),
                "ci_lower_kwh": round(max(0.0, pred_mean - 1.64 * pred_std), 3),
                "ci_upper_kwh": round(pred_mean + 1.64 * pred_std, 3),
                "expected_occupancy": int(round(exp_occ)),
                "expected_outdoor_temp_c": round(exp_temp, 2),
            }
        )

    future_df = pd.DataFrame(future_rows)
    importance_df = pd.DataFrame(
        {
            "feature": FEATURE_COLS,
            "importance": np.round(rf_full.feature_importances_, 4),
        }
    ).sort_values("importance", ascending=False)

    return ForecastResult(
        validation_df=val_df[["timestamp", "energy_kwh", "predicted_kwh", "occupancy_count", "outdoor_temp_c"]],
        future_df=future_df,
        feature_importance_df=importance_df,
        metrics={
            "mae_kwh": round(mae, 2),
            "rmse_kwh": round(rmse, 2),
            "mape_pct": round(mape, 2),
            "r2_score": round(r2, 4),
            "predicted_24h_total_kwh": round(float(future_df["predicted_kwh"].sum()), 1),
        },
        target_scope=scope_label,
    )


def _scores_to_risk_pct(decision_scores: np.ndarray) -> np.ndarray:
    """Convert Isolation Forest decision_function (higher=more normal) into 0–100 anomaly risk."""
    # Typical decision_function spans roughly [-0.25, +0.25]
    raw = -decision_scores
    min_v = float(np.min(raw))
    max_v = float(np.max(raw))
    if max_v - min_v < 1e-6:
        return np.zeros_like(raw)
    scaled = (raw - min_v) / (max_v - min_v)
    return np.round(np.clip(scaled * 100.0, 0.0, 100.0), 1)


def detect_anomalies(
    energy_df: pd.DataFrame,
    equipment_df: Optional[pd.DataFrame] = None,
    contamination: float = 0.04,
    seed: int = DEFAULT_SEED,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run Isolation Forest across zone/HVAC occupancy and equipment telemetry.

    Returns:
        alerts_df: Structured active alerts sorted by severity & timestamp.
        scored_energy_df: Zone energy DataFrame annotated with Isolation Forest predictions & risk scores.
        equipment_status_df: Latest snapshot per equipment with health status & anomaly risk scores.
    """
    e_df = energy_df.copy()
    e_df["hour"] = e_df["timestamp"].dt.hour
    e_df["hvac_per_occ"] = e_df["hvac_kwh"] / (e_df["occupancy_count"] + 0.5)
    e_df["zero_occ_hvac_flag"] = ((e_df["occupancy_count"] == 0) & (e_df["hvac_kwh"] >= 10.0)).astype(int)

    zone_features = ["hvac_kwh", "energy_kwh", "occupancy_count", "hvac_per_occ", "hour", "zero_occ_hvac_flag"]
    iso_zone = IsolationForest(
        n_estimators=150,
        contamination=contamination,
        random_state=seed,
    )
    e_df["if_label"] = iso_zone.fit_predict(e_df[zone_features])
    e_df["anomaly_risk_score"] = _scores_to_risk_pct(iso_zone.decision_function(e_df[zone_features]))
    e_df["is_anomaly"] = (e_df["if_label"] == -1) | (e_df["zero_occ_hvac_flag"] == 1)

    alerts: List[Dict[str, object]] = []

    # Summarize recent zero-occupancy HVAC & zone energy anomalies (last 48h)
    max_ts = e_df["timestamp"].max()
    recent_e = e_df[e_df["timestamp"] >= max_ts - pd.Timedelta(hours=48)]
    anomalous_e = recent_e[recent_e["is_anomaly"]].copy()

    # Group consecutive/same-location alerts so dashboard shows crisp operational alerts
    if not anomalous_e.empty:
        grouped = (
            anomalous_e.groupby(["zone", "sub_location"], as_index=False)
            .agg(
                latest_ts=("timestamp", "max"),
                interval_count=("timestamp", "count"),
                max_hvac_kwh=("hvac_kwh", "max"),
                max_energy_kwh=("energy_kwh", "max"),
                min_occ=("occupancy_count", "min"),
                max_risk=("anomaly_risk_score", "max"),
                zero_occ_intervals=("zero_occ_hvac_flag", "sum"),
            )
            .sort_values(["max_risk", "latest_ts"], ascending=False)
        )

        for idx, row in grouped.iterrows():
            loc = str(row["sub_location"])
            zone = str(row["zone"])
            zero_occ_hits = int(row["zero_occ_intervals"])
            risk = float(row["max_risk"])

            if zero_occ_hits > 0:
                if loc == "Lab 3":
                    severity = "Critical"
                    category = "Zero-Occupancy HVAC"
                    summary = (
                        f"HVAC active ({row['max_hvac_kwh']:.1f} kWh/15m) with 0 occupants across "
                        f"{zero_occ_hits} intervals."
                    )
                    action = (
                        "Switch Lab 3 AHU to Eco/Standby mode immediately and enable occupancy-linked BMS schedule."
                    )
                elif loc == "Hostel B":
                    severity = "High"
                    category = "Zero-Occupancy HVAC & Load Surge"
                    summary = (
                        f"Unusual HVAC/power surge ({row['max_energy_kwh']:.1f} kWh/15m) while Hostel B wing "
                        f"occupancy was 0."
                    )
                    action = (
                        "Inspect Hostel B cooling bypass valve and shut down unoccupied floor AHUs."
                    )
                else:
                    severity = "High" if risk >= 75 else "Medium"
                    category = "Zero-Occupancy HVAC"
                    summary = f"HVAC running ({row['max_hvac_kwh']:.1f} kWh/15m) with zero occupancy in {loc}."
                    action = f"Verify occupancy sensor calibration and enforce automated night setback in {loc}."
            else:
                severity = "Medium" if risk < 80 else "High"
                category = "Abnormal Zone Demand"
                summary = f"Unusual peak interval demand ({row['max_energy_kwh']:.1f} kWh/15m) detected by Isolation Forest."
                action = f"Audit peak electrical feeders and stagger heavy equipment starts in {loc}."

            alerts.append(
                {
                    "alert_id": f"ALT-Z{idx + 1:02d}",
                    "timestamp": pd.Timestamp(row["latest_ts"]),
                    "severity": severity,
                    "category": category,
                    "location": loc,
                    "zone": zone,
                    "metric_summary": summary,
                    "anomaly_score": round(risk, 1),
                    "recommended_action": action,
                    "status": "Active",
                }
            )

    # Equipment Telemetry Isolation Forest
    eq_status_df = pd.DataFrame()
    if equipment_df is not None and not equipment_df.empty:
        eq = equipment_df.copy()
        eq["temp_delta_c"] = eq["temperature_c"] - eq["normal_temp_c"]
        eq["current_ratio"] = eq["current_a"] / eq["rated_current_a"].clip(lower=1.0)
        eq["idle_high_draw"] = ((eq["occupancy_count"] == 0) & (eq["current_ratio"] > 0.72)).astype(int)

        eq_features = ["temp_delta_c", "current_ratio", "power_kw", "occupancy_count", "idle_high_draw"]
        iso_eq = IsolationForest(
            n_estimators=150,
            contamination=0.05,
            random_state=seed,
        )
        eq["if_label"] = iso_eq.fit_predict(eq[eq_features])
        eq["anomaly_risk_score"] = _scores_to_risk_pct(iso_eq.decision_function(eq[eq_features]))

        # Latest reading per equipment
        latest_eq_ts = eq["timestamp"].max()
        latest_eq = (
            eq.sort_values("timestamp")
            .groupby("equipment_id", as_index=False)
            .last()
            .copy()
        )

        # Combine latest risk with recent 90-min max risk for robust equipment health status
        recent_eq = eq[eq["timestamp"] >= latest_eq_ts - pd.Timedelta(minutes=90)]
        recent_summary = recent_eq.groupby("equipment_id", as_index=False).agg(
            recent_max_risk=("anomaly_risk_score", "max"),
            recent_min_if=("if_label", "min"),
        )
        latest_eq = latest_eq.merge(recent_summary, on="equipment_id", how="left")
        latest_eq["effective_risk_score"] = np.maximum(
            latest_eq["anomaly_risk_score"], latest_eq["recent_max_risk"].fillna(0.0)
        )

        def _classify_health(r: pd.Series) -> str:
            if (
                r["temp_delta_c"] >= 12.0
                or r["current_ratio"] >= 1.25
                or (r["effective_risk_score"] >= 80.0 and r["recent_min_if"] == -1)
            ):
                return "Critical"
            if (
                r["temp_delta_c"] >= 6.0
                or r["current_ratio"] >= 1.08
                or r["idle_high_draw"] == 1
                or r["effective_risk_score"] >= 60.0
            ):
                return "Warning"
            return "Healthy"

        latest_eq["health_status"] = latest_eq.apply(_classify_health, axis=1)
        eq_status_df = latest_eq.sort_values("effective_risk_score", ascending=False).reset_index(drop=True)

        # Generate equipment-specific alerts for Warning/Critical items
        flagged_eq = eq_status_df[eq_status_df["health_status"].isin(["Critical", "Warning"])]
        for idx, r in flagged_eq.iterrows():
            name = str(r["equipment_name"])
            loc = str(r["location"])
            severity = "Critical" if r["health_status"] == "Critical" else "High"

            if name == "Chiller 2":
                summary = (
                    f"Chiller 2 temperature at {r['temperature_c']:.1f}°C (normal {r['normal_temp_c']:.0f}°C) "
                    f"& current draw {r['current_a']:.1f} A (rated {r['rated_current_a']:.0f} A)."
                )
                action = (
                    "Inspect Chiller 2 condenser fouling, refrigerant pressure, and shift partial load to Chiller 1."
                )
                loc_label = "Chiller 2"
            elif "Hostel B" in name or "Hostel B" in loc:
                summary = (
                    f"{name} drawing {r['current_a']:.1f} A at {r['temperature_c']:.1f}°C "
                    f"with 0 wing occupancy."
                )
                action = "Throttle Hostel B cooling unit compressor and verify thermostat/relay fault."
                loc_label = "Hostel B"
            elif "Lab 3" in name or "Lab 3" in loc:
                summary = (
                    f"{name} operating at {r['current_a']:.1f} A and {r['temperature_c']:.1f}°C "
                    f"during unoccupied period."
                )
                action = "Check Lab 3 damper actuator and enforce occupancy-interlocked AHU shutoff."
                loc_label = "Lab 3"
            else:
                summary = (
                    f"{name} abnormal telemetry: {r['temperature_c']:.1f}°C, {r['current_a']:.1f} A "
                    f"(risk {r['effective_risk_score']:.1f}%)."
                )
                action = f"Schedule preventive maintenance check for {name} in {loc}."
                loc_label = loc

            # Avoid duplicate alert for identical location if already represented with same/higher detail,
            # EXCEPT keep Chiller 2, Lab 3, and Hostel B clearly surfaced!
            existing_locs = {(a["location"], a["category"]) for a in alerts}
            cat = "Equipment Temp & Current Anomaly"
            if (loc_label, cat) not in existing_locs:
                alerts.append(
                    {
                        "alert_id": f"ALT-E{idx + 1:02d}",
                        "timestamp": pd.Timestamp(r["timestamp"]),
                        "severity": severity,
                        "category": cat,
                        "location": loc_label,
                        "zone": str(r["zone"]),
                        "metric_summary": summary,
                        "anomaly_score": round(float(r["effective_risk_score"]), 1),
                        "recommended_action": action,
                        "status": "Active",
                    }
                )

    alerts_df = pd.DataFrame(alerts)
    if not alerts_df.empty:
        sev_rank = {"Critical": 0, "High": 1, "Medium": 2}
        alerts_df["_sev_rank"] = alerts_df["severity"].map(sev_rank).fillna(3)
        alerts_df = (
            alerts_df.sort_values(["_sev_rank", "anomaly_score", "timestamp"], ascending=[True, False, False])
            .drop(columns=["_sev_rank"])
            .reset_index(drop=True)
        )

    return alerts_df, e_df, eq_status_df
