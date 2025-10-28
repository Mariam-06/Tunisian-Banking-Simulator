# ui_scenario_lab.py
from __future__ import annotations
import subprocess
from pathlib import Path

import streamlit as st

from utils_dashboard import discover_prefixes

st.set_page_config(page_title="Scenario Lab", page_icon="🧪", layout="wide")
st.title("🧪 Scenario Lab")

st.caption("Launch `run.py` with dev-friendly defaults and refresh results.")

# Inputs
scenario = st.text_input("Scenario JSON path", "scenarios/scenarios_none.json")
out_prefix = st.text_input("Out prefix", "DEV_ROBUST_")
years = st.number_input("Years", min_value=1, max_value=30, value=5, step=1)
replications = st.number_input("Replications", min_value=1, max_value=20, value=3, step=1)
start_year = st.number_input("Start year", min_value=1980, max_value=2100, value=2020, step=1)
seed = st.number_input("Seed (base)", min_value=0, max_value=10_000, value=2025, step=1)
fast_mc_n = st.number_input("FAST_MC_N (cap inner MC loops)", min_value=1, max_value=500, value=80, step=1)

doctors_csv = st.text_input("Retail CSV (doctors)", "data/synthetic_doctors_dev.csv")
corp_csv = st.text_input("Corporate CSV", "data/synthetic_corporate_aug_dev.csv")

run_btn = st.button("Run simulation")

if run_btn:
    env = {"FAST_MC_N": str(int(fast_mc_n))}
    cmd = [
        "python", "run.py",
        "--scenario", scenario,
        "--corp_csv", corp_csv,
        "--doctors_csv", doctors_csv,
        "--years", str(int(years)),
        "--start_year", str(int(start_year)),
        "--seed", str(int(seed)),
        "--replications", str(int(replications)),
        "--out_prefix", out_prefix,
    ]
    st.code(" ".join(cmd), language="bash")
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
        st.subheader("stdout")
        st.code(proc.stdout or "(no output)")
        st.subheader("stderr")
        st.code(proc.stderr or "(no errors)")
        if proc.returncode == 0:
            st.success("Run completed.")
        else:
            st.error(f"Run exited with code {proc.returncode}.")
    except Exception as e:
        st.exception(e)

st.divider()
st.subheader("Detected prefixes")
st.write(discover_prefixes() or "(none)")
