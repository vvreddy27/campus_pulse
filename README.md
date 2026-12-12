# CampusPulse – Smart Campus Operations

Hackathon prototype for predicting, monitoring, and reducing electricity consumption across a college campus using **Python**, **Streamlit**, **Scikit-learn**, **Pandas/NumPy**, and **Plotly**.

> **Note:** All telemetry and savings values in default mode are clearly labeled as **simulated** (deterministic seeded dataset). No fake live sensor connections are used. You can also upload historical smart-meter CSV files in **Data Management**.

## Features

1. **Dashboard**: 24h campus consumption (kWh), estimated daily cost (₹8/kWh), simulated savings potential (%), active Isolation Forest alert count, 15-min load curve, and zone-wise energy breakdown.
2. **Energy Forecasting**: Trains a `RandomForestRegressor` on 15-minute campus intervals to evaluate backtest metrics (MAE, RMSE, MAPE, R²) and forecast the next 24 hours (96 intervals) with a 90% ensemble confidence band.
3. **Anomaly Detection**: Dual `IsolationForest` pipeline detecting zero-occupancy HVAC operation and abnormal equipment temperature/current readings, including alerts for **Lab 3**, **Chiller 2**, and **Hostel B**.
4. **Campus Zones**: Occupancy, 24h electricity consumption, current load, and equipment health across **Classrooms**, **Laboratories**, **Hostels**, and **Administration Blocks**.
5. **What-If Savings Simulator**: Interactive HVAC setpoint adjustment slider (±4°C) calculating simulated kWh and cost savings (₹8/kWh) with before-and-after comparisons.
6. **Equipment Monitoring**: Tracks **AC**, **Pumps**, **Chillers**, and **Lifts** with simulated temperature, current, health status, and Isolation Forest anomaly risk scores.
7. **Data Management**: Deterministic simulated data regeneration, sample CSV downloads, and validated CSV upload for real-world data integration.

## Running Locally

```bash
cd /Users/vishnu/.gemini/antigravity/scratch/campus_pulse
.venv/bin/streamlit run app.py
```

## Running Tests

```bash
.venv/bin/pytest -v
```
