"""Central configuration, constants, and domain metadata for CampusPulse."""

APP_TITLE = "CampusPulse – Smart Campus Operations"
APP_SUBTITLE = "AI-Driven Campus Energy Intelligence & Anomaly Operations (Simulated Prototype)"

# Electricity tariff in INR per kWh
ELECTRICITY_RATE_INR_PER_KWH = 8.0

# Simulation defaults
DEFAULT_SEED = 42
DEFAULT_DAYS = 14
INTERVAL_MINUTES = 15
INTERVALS_PER_HOUR = 60 // INTERVAL_MINUTES
INTERVALS_PER_DAY = 24 * INTERVALS_PER_HOUR  # 96

# Baseline HVAC setpoint in Celsius
BASELINE_HVAC_SETPOINT_C = 22.0
MAX_SETPOINT_DELTA_C = 4.0

# Campus Zones
ZONES = [
    "Classrooms",
    "Laboratories",
    "Hostels",
    "Administration Blocks",
]

ZONE_METADATA = {
    "Classrooms": {
        "icon": "🏫",
        "capacity": 1800,
        "area_sqm": 14500,
        "hvac_share": 0.56,
        "base_load_kw": 28.0,
        "peak_load_kw": 165.0,
        "description": "Lecture halls, seminar rooms, and smart classrooms across Academic Blocks A–C.",
    },
    "Laboratories": {
        "icon": "🔬",
        "capacity": 650,
        "area_sqm": 9200,
        "hvac_share": 0.52,
        "base_load_kw": 48.0,
        "peak_load_kw": 210.0,
        "description": "Computing, electronics, robotics, and wet labs including Lab 3.",
    },
    "Hostels": {
        "icon": "🏢",
        "capacity": 2400,
        "area_sqm": 22000,
        "hvac_share": 0.45,
        "base_load_kw": 65.0,
        "peak_load_kw": 245.0,
        "description": "Student residential wings Hostels A, B, and C with evening/night peak demand.",
    },
    "Administration Blocks": {
        "icon": "🏛️",
        "capacity": 420,
        "area_sqm": 6800,
        "hvac_share": 0.60,
        "base_load_kw": 18.0,
        "peak_load_kw": 98.0,
        "description": "Deanery, admissions, central library offices, and server/admin suites.",
    },
}

# Equipment registry
EQUIPMENT_CATALOG = [
    {
        "equipment_id": "EQ-CH1",
        "name": "Chiller 1",
        "category": "Chillers",
        "zone": "Classrooms",
        "location": "Central HVAC Plant - Bay 1",
        "rated_current_a": 115.0,
        "normal_temp_c": 42.0,
        "rated_power_kw": 76.0,
    },
    {
        "equipment_id": "EQ-CH2",
        "name": "Chiller 2",
        "category": "Chillers",
        "zone": "Laboratories",
        "location": "Central HVAC Plant - Bay 2 (Chiller 2)",
        "rated_current_a": 118.0,
        "normal_temp_c": 43.0,
        "rated_power_kw": 78.0,
    },
    {
        "equipment_id": "EQ-AC1",
        "name": "Lab 3 HVAC AHU",
        "category": "AC",
        "zone": "Laboratories",
        "location": "Lab 3",
        "rated_current_a": 38.0,
        "normal_temp_c": 29.0,
        "rated_power_kw": 24.5,
    },
    {
        "equipment_id": "EQ-AC2",
        "name": "Hostel B Cooling Unit",
        "category": "AC",
        "zone": "Hostels",
        "location": "Hostel B",
        "rated_current_a": 46.0,
        "normal_temp_c": 31.0,
        "rated_power_kw": 29.0,
    },
    {
        "equipment_id": "EQ-AC3",
        "name": "Lecture Hall VRF-A",
        "category": "AC",
        "zone": "Classrooms",
        "location": "Academic Block A",
        "rated_current_a": 42.0,
        "normal_temp_c": 30.0,
        "rated_power_kw": 27.0,
    },
    {
        "equipment_id": "EQ-AC4",
        "name": "Admin Tower Chilled AHU",
        "category": "AC",
        "zone": "Administration Blocks",
        "location": "Admin Block Floor 2",
        "rated_current_a": 28.0,
        "normal_temp_c": 27.5,
        "rated_power_kw": 18.0,
    },
    {
        "equipment_id": "EQ-PM1",
        "name": "Primary Condenser Pump 1",
        "category": "Pumps",
        "zone": "Classrooms",
        "location": "Pump House North",
        "rated_current_a": 24.0,
        "normal_temp_c": 36.0,
        "rated_power_kw": 15.0,
    },
    {
        "equipment_id": "EQ-PM2",
        "name": "Hostel Booster Pump B",
        "category": "Pumps",
        "zone": "Hostels",
        "location": "Hostel B Utility Room",
        "rated_current_a": 21.0,
        "normal_temp_c": 35.0,
        "rated_power_kw": 13.5,
    },
    {
        "equipment_id": "EQ-LF1",
        "name": "Academic Block Lift 1",
        "category": "Lifts",
        "zone": "Classrooms",
        "location": "Academic Block A Core",
        "rated_current_a": 32.0,
        "normal_temp_c": 33.0,
        "rated_power_kw": 19.0,
    },
    {
        "equipment_id": "EQ-LF2",
        "name": "Admin Block Lift 2",
        "category": "Lifts",
        "zone": "Administration Blocks",
        "location": "Admin Tower Atrium",
        "rated_current_a": 26.0,
        "normal_temp_c": 32.0,
        "rated_power_kw": 16.0,
    },
]

# Required columns for CSV upload validation
REQUIRED_ENERGY_COLUMNS = [
    "timestamp",
    "zone",
    "energy_kwh",
    "hvac_kwh",
    "occupancy_count",
    "outdoor_temp_c",
]

# Color Palette (Clean modern light website theme)
COLORS = {
    "bg_dark": "#F9FAFB",
    "bg_card": "#FFFFFF",
    "cyan": "#0F766E",     # Primary teal accent
    "blue": "#334155",     # Neutral slate accent
    "indigo": "#7C3AED",   # Secondary violet accent
    "emerald": "#059669",  # Positive / savings
    "amber": "#D97706",    # Warning / simulation
    "rose": "#DC2626",     # Critical / anomaly
    "slate": "#6B7280",    # Muted text
    "text": "#111827",     # Primary dark text
}

ZONE_COLORS = {
    "Classrooms": "#0F766E",
    "Laboratories": "#7C3AED",
    "Hostels": "#D97706",
    "Administration Blocks": "#475569",
}
