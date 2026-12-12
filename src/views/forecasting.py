"""Energy Forecasting view powered by Random Forest Regression."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import COLORS, ELECTRICITY_RATE_INR_PER_KWH, ZONES
from src.ml_models import train_and_forecast_energy
from src.styles import render_kpi_card, style_plotly_figure


def render_forecasting(energy_df: pd.DataFrame) -> None:
    """Render Random Forest 24-hour energy forecasting page."""
    st.markdown(
        """
        <div class="cp-card">
            <div class="cp-section-title">🔮 Random Forest 15-Minute Energy Forecaster</div>
            <p style="color:#4B5563; font-size:0.88rem; margin:0;">
                Trains a <code>RandomForestRegressor</code> on historical 15-minute campus intervals using cyclical time encodings,
                occupancy profiles, ambient temperature, and autoregressive lag features (15m, 1h, 24h) to forecast the next 24 hours (96 intervals).
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_ctrl1, col_ctrl2 = st.columns([1.4, 2.6])
    with col_ctrl1:
        scope = st.selectbox("Forecast Scope", ["All Campus"] + ZONES, index=0)
    with col_ctrl2:
        show_ci = st.checkbox("Show 90% Random Forest Tree-Ensemble Confidence Band", value=True)

    try:
        with st.spinner("Training Random Forest Regressor and generating 24-hour forecast..."):
            result = train_and_forecast_energy(energy_df, zone_filter=scope)
    except Exception as exc:
        st.error(f"Forecasting error: {exc}")
        return

    m = result.metrics
    pred_24h_cost = m["predicted_24h_total_kwh"] * ELECTRICITY_RATE_INR_PER_KWH

    # Metrics Row
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("Next 24h Forecast", f"{m['predicted_24h_total_kwh']:,.1f} kWh", f"Est. ₹{pred_24h_cost:,.0f} @ ₹8/kWh", COLORS["cyan"])
    with k2:
        render_kpi_card("MAE (Validation)", f"{m['mae_kwh']:.2f} kWh", "Mean Absolute Error (15m)", COLORS["blue"])
    with k3:
        render_kpi_card("RMSE (Validation)", f"{m['rmse_kwh']:.2f} kWh", "Root Mean Squared Error", COLORS["indigo"])
    with k4:
        render_kpi_card("MAPE (Validation)", f"{m['mape_pct']:.2f}%", "Mean Abs. Percentage Error", COLORS["emerald"])
    with k5:
        render_kpi_card("R² Score", f"{m['r2_score']:.3f}", "Explained Variance (24h Holdout)", COLORS["cyan"])

    st.markdown("<div style='height:0.8rem;'></div>", unsafe_allow_html=True)

    # Actual vs Forecasted Chart (24h validation + 24h future)
    val_df = result.validation_df
    fut_df = result.future_df

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=val_df["timestamp"],
            y=val_df["energy_kwh"],
            name="Actual Consumption (Last 24h)",
            mode="lines",
            line=dict(color="#111827", width=2.4),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=val_df["timestamp"],
            y=val_df["predicted_kwh"],
            name="RF Backtest Prediction (Last 24h)",
            mode="lines",
            line=dict(color=COLORS["blue"], width=2.0, dash="dash"),
        )
    )

    if show_ci:
        fig.add_trace(
            go.Scatter(
                x=pd.concat([fut_df["timestamp"], fut_df["timestamp"][::-1]]),
                y=pd.concat([fut_df["ci_upper_kwh"], fut_df["ci_lower_kwh"][::-1]]),
                fill="toself",
                fillcolor="rgba(15, 118, 110, 0.12)",
                line=dict(color="rgba(0,0,0,0)"),
                hoverinfo="skip",
                name="90% Forecast Interval",
            )
        )

    fig.add_trace(
        go.Scatter(
            x=fut_df["timestamp"],
            y=fut_df["predicted_kwh"],
            name="RF 24h Ahead Forecast",
            mode="lines",
            line=dict(color=COLORS["cyan"], width=2.8),
        )
    )

    # Vertical split line marking forecast start
    split_ts = val_df["timestamp"].max()
    fig.add_vline(x=split_ts, line_width=1.5, line_dash="dot", line_color=COLORS["amber"])
    fig.add_annotation(
        x=split_ts,
        y=1.05,
        yref="paper",
        text="Forecast Horizon Starts →",
        showarrow=False,
        font=dict(color=COLORS["amber"], size=11),
    )

    style_plotly_figure(fig, height=430, title=f"Actual vs. Random Forest Forecast — {result.target_scope} (15-Min Intervals)")
    fig.update_yaxes(title_text="Energy (kWh / 15 min)")
    st.plotly_chart(fig, width="stretch")

    # Feature importance & Forecast table
    c_left, c_right = st.columns([1.0, 1.25])
    with c_left:
        imp_df = result.feature_importance_df.sort_values("importance", ascending=True)
        fig_imp = go.Figure(
            go.Bar(
                x=imp_df["importance"] * 100.0,
                y=imp_df["feature"],
                orientation="h",
                marker=dict(color=COLORS["blue"]),
                text=[f"{v * 100:.1f}%" for v in imp_df["importance"]],
                textposition="auto",
            )
        )
        style_plotly_figure(fig_imp, height=360, title="Random Forest Feature Importance (%)")
        fig_imp.update_xaxes(title_text="Importance (%)")
        st.plotly_chart(fig_imp, width="stretch")

    with c_right:
        st.markdown('<div class="cp-section-title">📋 Next 24h Forecast Schedule (Sampled 15-Min Output)</div>', unsafe_allow_html=True)
        display_fut = fut_df.copy()
        display_fut["est_cost_inr"] = (display_fut["predicted_kwh"] * ELECTRICITY_RATE_INR_PER_KWH).round(1)
        display_fut = display_fut.rename(
            columns={
                "timestamp": "Timestamp",
                "predicted_kwh": "Forecast (kWh)",
                "ci_lower_kwh": "Lower 90%",
                "ci_upper_kwh": "Upper 90%",
                "expected_occupancy": "Est. Occupancy",
                "expected_outdoor_temp_c": "Est. Temp (°C)",
                "est_cost_inr": "Est. Cost (₹)",
            }
        )
        st.dataframe(display_fut, width="stretch", height=295)
        st.download_button(
            "Download 24h Forecast CSV",
            data=display_fut.to_csv(index=False).encode("utf-8"),
            file_name=f"campuspulse_24h_forecast_{scope.lower().replace(' ', '_')}.csv",
            mime="text/csv",
        )
