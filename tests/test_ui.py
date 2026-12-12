"""Streamlit AppTest end-to-end verification across all CampusPulse pages."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


PAGES = [
    "📊 Dashboard",
    "🔮 Energy Forecasting",
    "🚨 Anomaly Detection",
    "🏫 Campus Zones",
    "🎛️ What-If Simulator",
    "⚙️ Equipment Monitoring",
    "💾 Data Management",
]


def test_all_streamlit_pages_render_without_exception() -> None:
    """Every navigation view in CampusPulse must render cleanly without exceptions."""
    at = AppTest.from_file("/Users/vishnu/.gemini/antigravity/scratch/campus_pulse/app.py", default_timeout=30)
    at.run()
    assert not at.exception, f"Initial render failed: {at.exception}"

    for page_label in PAGES:
        at.sidebar.radio[0].set_value(page_label).run()
        assert not at.exception, f"Page '{page_label}' raised exception: {at.exception}"


def test_what_if_slider_and_alert_acknowledge_interactions() -> None:
    """Interactive slider in What-If Simulator and Acknowledge button in Anomalies must work."""
    at = AppTest.from_file("/Users/vishnu/.gemini/antigravity/scratch/campus_pulse/app.py", default_timeout=30)
    at.run()

    # Test simulator slider interaction
    at.sidebar.radio[0].set_value("🎛️ What-If Simulator").run()
    assert not at.exception
    at.slider[0].set_value(3.5).run()
    assert not at.exception
    assert at.session_state["sim_delta_c"] == 3.5

    # Test anomaly acknowledge button interaction
    at.sidebar.radio[0].set_value("🚨 Anomaly Detection").run()
    assert not at.exception
    initial_ack_len = len(at.session_state["acknowledged_alerts"])
    assert len(at.button) > 0
    at.button[0].click().run()
    assert not at.exception
    assert len(at.session_state["acknowledged_alerts"]) == initial_ack_len + 1
