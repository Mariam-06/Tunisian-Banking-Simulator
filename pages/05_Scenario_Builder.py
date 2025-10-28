# pages/05_Scenario_Builder.py
from __future__ import annotations
import json, re
from pathlib import Path
import streamlit as st
from datetime import datetime
from utils_dashboard import add_floating_robot

SCEN_DIR = Path("scenarios")
SCEN_DIR.mkdir(exist_ok=True, parents=True)

st.set_page_config(
    page_title="Scenario Builder – Simulation",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("## 🏢 Scenario Builder")
st.caption("Design and save custom events that will feed directly into the simulation.")

# --- State ---
if "events" not in st.session_state:
    st.session_state.events = {}  # {year: [event dicts]}

def add_event(year: int, event: dict):
    evs = st.session_state.events.setdefault(str(year), [])
    evs.append(event)

# --- Input Form ---
with st.form("event_form"):
    year = st.number_input("📅 Year", min_value=2020, max_value=2030, value=2025, step=1)
    etype = st.selectbox(
        "🎯 Event Type",
        ["product_launch", "digital_push", "competitor_branch", "macro_shock", "price_change"],
        format_func=lambda x: {
            "product_launch": "🚀 Product Launch",
            "digital_push": "💻 Digital Push",
            "competitor_branch": "🏪 Competitor Branch",
            "macro_shock": "📊 Macro Shock",
            "price_change": "💰 Price Change"
        }[x]
    )

    extra = {}
    if etype == "product_launch":
        extra["product"] = st.text_input("Product Name", "DigitalSavings")
        extra["campaign_uplift"] = st.slider("Campaign Uplift", 0.0, 0.5, 0.05, 0.01)
        extra["apr_bonus_bps"] = st.number_input("APR Bonus (bps)", -500, 500, 25, 5)
    elif etype == "digital_push":
        extra["delta_dm"] = st.slider("Digital Maturity Boost", 0.0, 0.3, 0.05, 0.01)
    elif etype == "competitor_branch":
        extra["pull_strength"] = st.slider("Competitor Pull Strength", 0.0, 0.5, 0.15, 0.01)
    elif etype == "macro_shock":
        extra["sat_drop"] = st.slider("Satisfaction Drop", 0.0, 0.2, 0.03, 0.01)
        extra["rate_delta"] = st.slider("Policy Rate Δ (%)", -3.0, 3.0, 0.5, 0.1)
    elif etype == "price_change":
        extra["rate_delta"] = st.slider("Interest Rate Δ (%)", -2.0, 2.0, -0.2, 0.1)

    submitted = st.form_submit_button("✨ Add Event")
    if submitted:
        add_event(int(year), {"type": etype, **extra})
        st.success(f"Added {etype} for {year}")

# --- Timeline Preview ---
st.markdown("### 📈 Scenario Timeline")
if not st.session_state.events:
    st.info("No events yet. Add some above.")
else:
    for year in sorted(st.session_state.events.keys(), key=int):
        st.markdown(f"#### {year}")
        for ev in st.session_state.events[year]:
            st.json(ev, expanded=False)

# --- Save/Reset ---
col1, col2 = st.columns(2)
with col1:
    if st.button("💾 Save Scenario"):
        name = f"Scenario_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        out = SCEN_DIR / name
        out.write_text(json.dumps(st.session_state.events, indent=2), encoding="utf-8")
        st.success(f"Saved as `{name}`")
with col2:
    if st.button("🔄 Reset"):
        st.session_state.events = {}
        st.success("Cleared all events.")

# Floating chatbot access
add_floating_robot("pages/06_Chat_Analyst.py", "Chat Analyst")
