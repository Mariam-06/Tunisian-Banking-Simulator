# 01_TN_Impact_Simulator.py
from __future__ import annotations
import re
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
from pathlib import Path
import json
import glob

# keep RAG scenario in sync with the selected run
import rag

from utils_dashboard import add_floating_robot
from utils_dashboard import (
    discover_prefixes,
    list_replications,
    load_sim_results,
    load_agent_logs,
    normalize_logs,
    get_year_range_from_results,
    rebuild_timeseries_from_logs,
    list_governorates_from_logs,
    kpi_column,                  # compat
    seg_key,                     # compat
    normalize_governorate_column,
    governorate_options,         # compat
)

st.set_page_config(page_title="TN Impact Simulator", page_icon="📊", layout="wide")

# --------- Brand & Theme ---------
BRAND_PRIMARY = "#0A6B5B"
BRAND_SECONDARY = "#118a75"
BRAND_ACCENT = "#F4F9F7"
CARD_BG = "#FFFFFF"
GRADIENT_BG = "#FAFBFC"
ERROR_COLOR = "#EF4444"
SUCCESS_COLOR = "#10B981"
WARNING_COLOR = "#F59E0B"
INFO_COLOR = "#3B82F6"
NEUTRAL_COLOR = "#6B7280"

# --------- CSS ---------
st.markdown(
    f"""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
      .main {{ background: linear-gradient(135deg, {GRADIENT_BG} 0%, #ffffff 100%); }}
      .hero-section {{
        background: linear-gradient(135deg, {BRAND_PRIMARY} 0%, {BRAND_SECONDARY} 50%, #0d8068 100%);
        border-radius: 20px; padding: 40px 32px; margin-bottom: 32px; color: white;
        position: relative; overflow: hidden; box-shadow: 0 12px 32px rgba(10, 107, 91, 0.15);
      }}
      .hero-section::before {{
        content: ''; position: absolute; top: -50%; right: -15%; width: 30%; height: 200%;
        background: rgba(255,255,255,0.08); transform: rotate(12deg);
      }}
      .hero-content {{ position: relative; z-index: 2; }}
      .hero-title {{ font-family: 'Inter', sans-serif; font-size: 36px; font-weight: 800; margin: 0 0 12px 0; letter-spacing: -0.5px; }}
      .hero-subtitle {{ font-size: 16px; opacity: 0.9; margin: 0; line-height: 1.5; }}
      .status-badge {{
        display: inline-flex; align-items: center; gap: 6px; padding: 8px 16px;
        background: rgba(255,255,255,0.15); border-radius: 20px; font-size: 14px; font-weight: 600;
        margin-top: 16px; backdrop-filter: blur(10px);
      }}
      .kpi-card {{
        background: white; border-radius: 16px; padding: 24px 20px; box-shadow: 0 4px 20px rgba(0,0,0,0.08);
        border: 1px solid rgba(0,0,0,0.04); transition: all 0.3s ease; position: relative; overflow: hidden;
        height: 180px; display: flex; flex-direction: column; justify-content: space-between;
      }}
      .kpi-card:hover {{ transform: translateY(-4px); box-shadow: 0 8px 30px rgba(0,0,0,0.12); }}
      .kpi-card::before {{
        content: ''; position: absolute; top: 0; left: 0; right: 0; height: 4px;
        background: linear-gradient(90deg, {BRAND_PRIMARY}, {BRAND_SECONDARY});
      }}
      .kpi-header {{ display: flex; align-items: center; gap: 10px; margin-bottom: 16px; flex-shrink: 0; }}
      .kpi-icon {{ font-size: 24px; flex-shrink: 0; }}
      .kpi-title {{
        font-family: 'Inter', sans-serif; font-size: 15px; font-weight: 600; color: {NEUTRAL_COLOR};
        margin: 0; text-transform: uppercase; letter-spacing: 0.5px; line-height: 1.2;
      }}
      .kpi-value {{
        font-family: 'Inter', sans-serif; font-size: 36px; font-weight: 800; margin: 0; color: #1F2937;
        line-height: 1; flex-grow: 1; display: flex; align-items: center;
      }}
      .kpi-delta {{ font-size: 14px; font-weight: 600; margin: 0; display: flex; align-items: center; gap: 6px; flex-shrink: 0; padding-top: 8px; }}
      .kpi-delta.positive {{ color: {SUCCESS_COLOR}; }}
      .kpi-delta.negative {{ color: {ERROR_COLOR}; }}
      .kpi-delta.neutral {{ color: {NEUTRAL_COLOR}; }}
      .control-section {{
        background: white; border-radius: 16px; padding: 24px; margin: 24px 0;
        box-shadow: 0 4px 20px rgba(0,0,0,0.06); border: 1px solid rgba(0,0,0,0.04);
      }}
      .section-title {{
        font-family: 'Inter', sans-serif; font-size: 20px; font-weight: 700; color: #1F2937;
        margin: 0 0 20px 0; display: flex; align-items: center; gap: 12px; padding-bottom: 12px; border-bottom: 2px solid #F3F4F6;
      }}
      .section-icon {{ font-size: 24px; }}
      .download-card {{
        background: linear-gradient(135deg, #f8fafc 0%, #ffffff 100%);
        border: 1px solid rgba(0,0,0,0.06); border-radius: 12px; padding: 20px; text-align: center;
        transition: all 0.3s ease; height: 120px; display: flex; flex-direction: column; justify-content: center;
      }}
      .download-card:hover {{ transform: translateY(-2px); box-shadow: 0 6px 20px rgba(0,0,0,0.08); }}
      .download-title {{ font-weight: 600; color: #374151; margin: 0 0 8px 0; font-size: 14px; }}
      .download-subtitle {{ font-size: 12px; color: {NEUTRAL_COLOR}; margin: 0 0 16px 0; }}
      .chart-container, .logs-container {{
        background: white; border-radius: 16px; padding: 24px; margin: 24px 0;
        box-shadow: 0 4px 20px rgba(0,0,0,0.06); border: 1px solid rgba(0,0,0,0.04);
      }}
      .metric-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 20px; margin: 24px 0; }}
      .info-chip {{ display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px; background: rgba(59, 130, 246, 0.1); color: {INFO_COLOR}; border-radius: 12px; font-size: 12px; font-weight: 600; }}
      .warning-chip {{ display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px; background: rgba(245, 158, 11, 0.1); color: {WARNING_COLOR}; border-radius: 12px; font-size: 12px; font-weight: 600; }}
      .success-chip {{ display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px; background: rgba(16, 185, 129, 0.1); color: {SUCCESS_COLOR}; border-radius: 12px; font-size: 12px; font-weight: 600; }}
      .stSelectbox > div > div, .stMultiselect > div > div {{ border-radius: 12px; border: 1px solid rgba(0,0,0,0.1); }}
      .stButton > button {{
        background: linear-gradient(135deg, {BRAND_PRIMARY} 0%, {BRAND_SECONDARY} 100%);
        color: white; border-radius: 12px; border: none; padding: 12px 24px; font-weight: 600; transition: all 0.3s ease;
      }}
      .stButton > button:hover {{ transform: translateY(-2px); box-shadow: 0 6px 20px rgba(10, 107, 91, 0.3); }}
      .stDownloadButton > button {{
        background: linear-gradient(135deg, {SUCCESS_COLOR} 0%, #059669 100%);
        color: white; border-radius: 12px; border: none; padding: 12px 24px; font-weight: 600; transition: all 0.3s ease; width: 100%;
      }}
      .stDownloadButton > button:hover {{ transform: translateY(-2px); box-shadow: 0 6px 20px rgba(16, 185, 129, 0.3); }}
      .sidebar-section {{ background: white; border-radius: 12px; padding: 16px; margin: 16px 0; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }}
      .element-container div[data-testid="column"] {{ height: 100%; }}
      .element-container div[data-testid="column"] > div {{ height: 100%; }}
    </style>
    """,
    unsafe_allow_html=True,
)

# --------- Sidebar header ---------
st.sidebar.markdown(
    """
    <div style="text-align: center; padding: 20px 0;">
        <div style="font-size: 40px; margin-bottom: 12px;">📊</div>
        <h3 style="margin: 0; color: #0A6B5B; font-weight: 800;">Impact Simulator</h3>
        <p style="margin: 8px 0 0 0; color: #6B7280; font-size: 12px;">Tunisia Banking Analytics</p>
    </div>
    """,
    unsafe_allow_html=True
)
st.sidebar.markdown("---")

# ---------- helpers ----------
def load_logs_with_fallback(prefix: str):
    """Try exact prefix logs; if none, strip trailing rN_ and try base prefix."""
    def _try(pfx):
        df = load_agent_logs(pfx)
        return normalize_logs(df) if df is not None else None
    logs = _try(prefix)
    if logs is not None and not logs.empty:
        return logs
    m = re.match(r"^(.*)r\d+_$", prefix)  # e.g., "... - r2_" -> "... - "
    if m:
        base = m.group(1)
        logs = _try(base)
        if logs is not None and not logs.empty:
            return logs
    return None

def ensure_kpi_column(df: pd.DataFrame, kpi_col: str, logs_df: pd.DataFrame) -> pd.DataFrame:
    """If results df lacks a KPI, rebuild from logs and merge by year (no mutation)."""
    if df is None or df.empty or (kpi_col in df.columns):
        return df
    if logs_df is None or logs_df.empty:
        return df
    ts = rebuild_timeseries_from_logs(logs_df)
    if ts is None or ts.empty or kpi_col not in ts.columns:
        return df
    if "year" in df.columns:
        return df.merge(ts[["year", kpi_col]], on="year", how="left")
    return ts

def _collapse_for_metric(df: pd.DataFrame, col: str, rep_choice: str) -> pd.DataFrame:
    if df is None or df.empty or col not in df.columns:
        return pd.DataFrame(columns=["year", "value"])
    d = df[["year", col] + (["replication"] if "replication" in df.columns else [])].dropna()
    if d.empty:
        return pd.DataFrame(columns=["year", "value"])
    if rep_choice == "Aggregate (multi)" and "replication" in d.columns:
        d = d.groupby("year", as_index=False)[col].mean()
    else:
        d = d[["year", col]]
    return d.rename(columns={col: "value"}).sort_values("year")

def _last_and_prev(df: pd.DataFrame, col: str, rep_choice: str):
    d = _collapse_for_metric(df, col, rep_choice)
    if d.empty:
        return (np.nan, np.nan)
    if len(d) == 1:
        return (float(d["value"].iloc[-1]), np.nan)
    return (float(d["value"].iloc[-1]), float(d["value"].iloc[-2]))

def _fmt_pct(x):
    try: return f"{100 * float(x):.1f}%"
    except Exception: return "—"

def _fmt_pp(x):
    try: return f"{100 * float(x):.1f} pp"
    except Exception: return "—"

def _fmt_tnd(x):
    try: return f"{float(x):,.0f} TND"
    except Exception: return "—"

def _fmt_number(x):
    try: return f"{float(x):,.0f}"
    except Exception: return "—"

def _active_counts_and_deltas(logs_df: pd.DataFrame, gov_pick):
    ret_cnt = corp_cnt = ret_delta = corp_delta = np.nan
    if logs_df is None or logs_df.empty or "year" not in logs_df.columns:
        return ret_cnt, corp_cnt, ret_delta, corp_delta

    df = logs_df.copy()
    if gov_pick:
        want = {str(g).upper() for g in gov_pick}
        df = df[df["governorate"].astype(str).str.upper().isin(want)]
    if df.empty:
        return ret_cnt, corp_cnt, ret_delta, corp_delta

    years = sorted([int(y) for y in df["year"].dropna().unique()])
    if not years:
        return ret_cnt, corp_cnt, ret_delta, corp_delta

    y_last = years[-1]
    y_prev = years[-2] if len(years) >= 2 else None

    d_last = df[(df["year"] == y_last) & (df["active"])]
    ret_cnt  = int((d_last["segment"].str.lower() == "retail").sum())
    corp_cnt = int((d_last["segment"].str.lower() == "corporate").sum())

    if y_prev is not None:
        d_prev = df[(df["year"] == y_prev) & (df["active"])]
        ret_prev  = int((d_prev["segment"].str.lower() == "retail").sum())
        corp_prev = int((d_prev["segment"].str.lower() == "corporate").sum())
        ret_delta  = ret_cnt  - ret_prev
        corp_delta = corp_cnt - corp_prev

    return ret_cnt, corp_cnt, ret_delta, corp_delta

# ---------- annual helpers (build YoY columns if missing) ----------
def _ensure_annual_series_inplace(df: pd.DataFrame, base_col: str, annual_col: str) -> None:
    """
    If `annual_col` not present, create it as YoY delta of `base_col` within each replication (if present),
    else across the whole series. Leaves df mutated (adds column when possible).
    """
    if df is None or df.empty or (annual_col in df.columns) or (base_col not in df.columns) or ("year" not in df.columns):
        return
    d = df[["year", base_col] + (["replication"] if "replication" in df.columns else [])].copy()
    # compute diff within each replication if available
    if "replication" in d.columns:
        d.sort_values(["replication", "year"], inplace=True)
        d[annual_col] = d.groupby("replication")[base_col].diff()
    else:
        d.sort_values(["year"], inplace=True)
        d[annual_col] = d[base_col].diff()
    df[annual_col] = d[annual_col]

def _kpi_col_for(client_type: str, annual: bool) -> str:
    seg = client_type.lower()
    if annual:
        return {
            "all": "annual_churn_rate_all",
            "retail": "annual_churn_rate_retail",
            "corporate": "annual_churn_rate_corp",
        }[seg]
    return {
        "all": "churn_rate_all",
        "retail": "churn_rate_retail",
        "corporate": "churn_rate_corp",
    }[seg]

def _kpi_col_map_for(client_type: str, annual: bool = False) -> dict:
    seg = client_type.lower()
    if annual:
        return {
            "mobile": {
                "all": "annual_mobile_usage_all",
                "retail": "annual_mobile_usage_retail",
                "corporate": "annual_mobile_usage_corp",
            }[seg],
            "credit": {
                "all": "annual_avg_credit_all",
                "retail": "annual_avg_credit_retail",
                "corporate": "annual_avg_credit_corp",
            }[seg],
        }
    return {
        "mobile": {
            "all": "mobile_usage_all",
            "retail": "mobile_usage_retail",
            "corporate": "mobile_usage_corp",
        }[seg],
        "credit": {
            "all": "avg_credit_all",
            "retail": "avg_credit_retail",
            "corporate": "avg_credit_corp",
        }[seg],
    }

def create_kpi_card(title: str, value: str, delta: float, icon: str, is_percentage: bool = False, inverse_good: bool = False):
    if np.isnan(delta):
        delta_html = ""
    else:
        if is_percentage:
            delta_text = f"{'+' if delta > 0 else ''}{(100*delta):.1f} pp vs prev year"
        else:
            delta_text = f"{'+' if delta > 0 else ''}{delta:,.0f} vs prev year"
        is_good = (delta < 0) if inverse_good else (delta >= 0)
        arrow = "↗" if delta > 0 else "↘"
        delta_class = "positive" if is_good else "negative"
        delta_html = f'<p class="kpi-delta {delta_class}"><span>{arrow}</span>{delta_text}</p>'
    return f"""
    <div class="kpi-card">
        <div class="kpi-header">
            <span class="kpi-icon">{icon}</span>
            <h3 class="kpi-title">{title}</h3>
        </div>
        <div class="kpi-value">{value}</div>
        {delta_html}
    </div>
    """

# ---------- scenario sync helpers ----------
def _guess_related_files(prefix: str) -> list[str]:
    pats = [
        f"{prefix}sim_results_*.csv",
        f"{prefix}sim_results_multi.csv",
        f"{prefix}agent_logs_*.csv",
        f"{prefix}run_meta_*.json",
    ]
    files = []
    for pat in pats:
        files.extend(glob.glob(pat))
    return files[:8]

def _scenario_key_from_prefix(prefix: str) -> str:
    p = (prefix or "").lower()
    if "branch competition" in p: return "branch_competition_macro"
    if "inflation" in p:         return "inflation_shock"
    if "price war" in p:         return "price_war"
    return "baseline"

def _switch_rag_scenario(key: str):
    if key == "branch_competition_macro":
        rag.switch_to_branch_competition()
    elif key == "inflation_shock":
        rag.switch_to_inflation_shock()
    elif key == "price_war":
        rag.switch_to_price_war()
    else:
        rag.switch_to_baseline()

def _sync_chatbot_context(prefix: str):
    key = _scenario_key_from_prefix(prefix)
    _switch_rag_scenario(key)

    ctx_file = Path(".rag/current_context.json")
    try:
        data = json.loads(ctx_file.read_text(encoding="utf-8"))
    except Exception:
        data = {}

    legacy = data.get("legacy_context", {})
    legacy["current_prefix"] = prefix or ""
    legacy["preferred_files"] = _guess_related_files(prefix)
    data["legacy_context"] = legacy

    ctx_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

# ---------- choose run & view ----------
prefixes = discover_prefixes()
if not prefixes:
    st.sidebar.error("❌ No simulation outputs found.")
    st.stop()

st.sidebar.markdown("### 🎯 **Simulation Selection**")
default_prefix = prefixes[-1]
chosen_prefix = st.sidebar.selectbox(
    "Results Prefix",
    prefixes,
    index=prefixes.index(default_prefix),
    help="Select the simulation run to explore."
)
_sync_chatbot_context(chosen_prefix)

reps = list_replications(chosen_prefix)
rep_options = ["Aggregate (multi)"] + [f"r{r}" for r in reps] if reps else ["Aggregate (multi)"]
rep_choice = st.sidebar.selectbox(
    "Replication View",
    rep_options,
    index=0,
    help="View aggregate or specific replication."
)
replication_arg = None if rep_choice == "Aggregate (multi)" else rep_choice.replace("r", "")

# ---------- load data ----------
with st.spinner("🔄 Loading simulation data..."):
    res_df = load_sim_results(chosen_prefix, prefer_agg=True, replication=replication_arg)
if res_df is None or res_df.empty:
    st.error("❌ Failed to load results. Please check the selected prefix.")
    st.stop()

year_range = get_year_range_from_results(res_df)
year_hint = f"{year_range[0]}–{year_range[1]}" if year_range else "—"

# logs for filters / counts (with fallback)
logs_df = load_logs_with_fallback(chosen_prefix)
if logs_df is not None and not logs_df.empty:
    logs_df = logs_df.copy()
    normalize_governorate_column(logs_df)

# ---------- governorate filter ----------
st.sidebar.markdown("### 🏪 **Geographic Filter**")
gov_opts = list_governorates_from_logs(logs_df) if logs_df is not None else []
gov_pick = st.sidebar.multiselect(
    "Governorates (Optional)",
    gov_opts,
    default=[],
    help="Filter results by specific governorates."
)

# apply governorate filter via agent logs -> rebuild time series
if gov_pick and (logs_df is not None):
    with st.spinner("🔄 Applying governorate filter..."):
        res_gov = rebuild_timeseries_from_logs(logs_df, gov_pick)
    if res_gov is not None and not res_gov.empty:
        res_df = res_gov

st.sidebar.markdown("### ℹ️ **System Status**")
st.sidebar.success("✅ Data loaded successfully")
st.sidebar.info(f"🕒 Last updated: {datetime.now().strftime('%H:%M')}")

# ---------- Hero Section ----------
gov_text = f"{len(gov_pick)} selected" if gov_pick else "All governorates"
st.markdown(
    f"""
    <div class="hero-section">
        <div class="hero-content">
            <div style="display: flex; align-items: center; gap: 16px; margin-bottom: 16px;">
                <div style="font-size: 48px;">📊</div>
                <div>
                    <h1 class="hero-title">Tunisia Impact Simulator</h1>
                    <p class="hero-subtitle">Advanced banking sector simulation analysis and insights</p>
                </div>
            </div>
            <div style="display: flex; gap: 16px; flex-wrap: wrap; align-items: center;">
                <span class="status-badge"><span>📋</span><strong>{chosen_prefix}</strong></span>
                <span class="status-badge"><span>👁️</span>{rep_choice}</span>
                <span class="status-badge"><span>📅</span>{year_hint}</span>
                <span class="status-badge"><span>🏪</span>{gov_text}</span>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------- Data Downloads ----------
st.markdown(
    """
    <div class="section-title">
        <span class="section-icon">⬇️</span>
        Data Export
    </div>
    """,
    unsafe_allow_html=True
)

c_dl1, c_dl2 = st.columns(2)
with c_dl1:
    st.markdown(
        """
        <div class="download-card">
            <h4 class="download-title">📊 Results Dataset</h4>
            <p class="download-subtitle">Complete KPI time series data</p>
        </div>
        """,
        unsafe_allow_html=True
    )
    st.download_button(
        "Download Results CSV",
        data=res_df.to_csv(index=False).encode("utf-8"),
        file_name=f"results_{chosen_prefix}_{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv",
        use_container_width=True,
    )

with c_dl2:
    if logs_df is not None and not logs_df.empty:
        st.markdown(
            """
            <div class="download-card">
                <h4 class="download-title">🤖 Agent Logs</h4>
                <p class="download-subtitle">Individual agent behavior data</p>
            </div>
            """,
            unsafe_allow_html=True
        )
        st.download_button(
            "Download Agent Logs CSV",
            data=logs_df.to_csv(index=False).encode("utf-8"),
            file_name=f"agent_logs_{chosen_prefix}_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    else:
        st.markdown(
            """
            <div class="download-card">
                <h4 class="download-title">🤖 Agent Logs</h4>
                <p class="download-subtitle">No agent logs available</p>
            </div>
            """,
            unsafe_allow_html=True
        )
        st.markdown('<span class="warning-chip">⚠️ No Data Available</span>', unsafe_allow_html=True)

# =============== Configuration Controls ===============
st.markdown(
    """
    <div class="control-section">
        <div class="section-title">
            <span class="section-icon">⚙️</span>
            Analysis Configuration
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

ctl1, ctl2 = st.columns(2)
with ctl1:
    client_type = st.selectbox("👥 Client Segment", ["All", "Retail", "Corporate"], index=0,
                               help="Filter analysis by client segment.")
with ctl2:
    # NEW: this mode now applies to all KPIs (churn, mobile, credit)
    metric_mode = st.selectbox("📈 Metric Mode", ["Cumulative", "Annual"], index=0,
                               help="Switch cards & charts between levels and annual changes for all KPIs.")
annual = (metric_mode == "Annual")

# If annual series are missing, build them (YoY diff) from levels
for base, annual_name in [
    ("mobile_usage_all",     "annual_mobile_usage_all"),
    ("mobile_usage_retail",  "annual_mobile_usage_retail"),
    ("mobile_usage_corp",    "annual_mobile_usage_corp"),
    ("avg_credit_all",       "annual_avg_credit_all"),
    ("avg_credit_retail",    "annual_avg_credit_retail"),
    ("avg_credit_corp",      "annual_avg_credit_corp"),
]:
    _ensure_annual_series_inplace(res_df, base, annual_name)

# ======================= KPI Cards ==========================
st.markdown(
    """
    <div class="section-title">
        <span class="section-icon">📊</span>
        Key Performance Indicators
    </div>
    """,
    unsafe_allow_html=True
)

kpi_cols = st.columns(3, gap="medium")

# --- CHURN ---
churn_col = _kpi_col_for(client_type, annual=annual)  # annual or cumulative
res_df = ensure_kpi_column(res_df, churn_col, logs_df)
last_val, prev_val = _last_and_prev(res_df, churn_col, rep_choice)
delta_val = (last_val - prev_val) if not pd.isna(prev_val) else np.nan
with kpi_cols[0]:
    churn_card = create_kpi_card(
        f"{'Annual ' if annual else ''}Churn — {client_type}",
        _fmt_pct(last_val),  # rate either way
        delta_val,
        "📉",
        is_percentage=True,
        inverse_good=True
    )
    st.markdown(churn_card, unsafe_allow_html=True)

# --- MOBILE USAGE ---
kmap = _kpi_col_map_for(client_type, annual=annual)
mobile_col = kmap["mobile"]
res_df = ensure_kpi_column(res_df, mobile_col, logs_df)
m_last, m_prev = _last_and_prev(res_df, mobile_col, rep_choice)
m_delta = (m_last - m_prev) if not pd.isna(m_prev) else np.nan
with kpi_cols[1]:
    mobile_value_str = _fmt_pct(m_last) if not annual else _fmt_pp(m_last)
    mobile_card = create_kpi_card(
        f"{'Annual ' if annual else ''}Mobile Usage — {client_type}",
        mobile_value_str,
        m_delta,
        "📱",
        is_percentage=True,   # show delta as pp
        inverse_good=False
    )
    st.markdown(mobile_card, unsafe_allow_html=True)

# --- AVERAGE CREDIT ---
credit_col = kmap["credit"]
res_df = ensure_kpi_column(res_df, credit_col, logs_df)
c_last, c_prev = _last_and_prev(res_df, credit_col, rep_choice)
c_delta = (c_last - c_prev) if not pd.isna(c_prev) else np.nan
with kpi_cols[2]:
    credit_value_str = _fmt_tnd(c_last)  # even in annual mode, the value is a TND delta number; we still format TND
    credit_card = create_kpi_card(
        f"{'Annual ' if annual else ''}Avg Credit — {client_type}",
        credit_value_str,
        c_delta,
        "💳",
        is_percentage=False,
        inverse_good=False
    )
    st.markdown(credit_card, unsafe_allow_html=True)

# ================= Client Population Analytics =================
st.markdown(
    """
    <div class="section-title">
        <span class="section-icon">👥</span>
       Active Client Population (Latest Year)
    </div>
    """,
    unsafe_allow_html=True
)

ret_cnt, corp_cnt, ret_delta, corp_delta = _active_counts_and_deltas(logs_df, gov_pick)
cnt_cols = st.columns(3, gap="medium")

if client_type == "All":
    total_cnt = ret_cnt + corp_cnt if not (pd.isna(ret_cnt) or pd.isna(corp_cnt)) else np.nan
    total_delta = ret_delta + corp_delta if not (pd.isna(ret_delta) or pd.isna(corp_delta)) else np.nan
    with cnt_cols[0]:
        st.markdown(create_kpi_card("Total Active Clients", _fmt_number(total_cnt), total_delta, "👥", is_percentage=False), unsafe_allow_html=True)
    with cnt_cols[1]:
        st.markdown(create_kpi_card("Retail Clients", _fmt_number(ret_cnt), ret_delta, "🛒", is_percentage=False), unsafe_allow_html=True)
    with cnt_cols[2]:
        st.markdown(create_kpi_card("Corporate Clients", _fmt_number(corp_cnt), corp_delta, "🏢", is_percentage=False), unsafe_allow_html=True)
elif client_type == "Retail":
    with cnt_cols[1]:
        st.markdown(create_kpi_card("Retail Clients", _fmt_number(ret_cnt), ret_delta, "🛒", is_percentage=False), unsafe_allow_html=True)
elif client_type == "Corporate":
    with cnt_cols[1]:
        st.markdown(create_kpi_card("Corporate Clients", _fmt_number(corp_cnt), corp_delta, "🏢", is_percentage=False), unsafe_allow_html=True)

# ---------- KPI Visualization ----------
st.markdown(
    """
    <div class="chart-container">
        <div class="section-title">
            <span class="section-icon">📈</span>
            KPI Trend Analysis
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

KPI_OPTIONS = {
    # Churn (levels & annual)
    "📉 Churn — All Segments": "churn_rate_all",
    "📉 Churn — Retail Only": "churn_rate_retail",
    "📉 Churn — Corporate Only": "churn_rate_corp",
    "📅 Annual Churn — All Segments": "annual_churn_rate_all",
    "📅 Annual Churn — Retail Only": "annual_churn_rate_retail",
    "📅 Annual Churn — Corporate Only": "annual_churn_rate_corp",

    # Mobile (levels & annual)
    "📱 Mobile Usage — All Segments": "mobile_usage_all",
    "📱 Mobile Usage — Retail Only": "mobile_usage_retail",
    "📱 Mobile Usage — Corporate Only": "mobile_usage_corp",
    "📅 Annual Mobile Usage — All Segments": "annual_mobile_usage_all",
    "📅 Annual Mobile Usage — Retail Only": "annual_mobile_usage_retail",
    "📅 Annual Mobile Usage — Corporate Only": "annual_mobile_usage_corp",

    # Credit (levels & annual)
    "💳 Average Credit — All Segments": "avg_credit_all",
    "💳 Average Credit — Retail Only": "avg_credit_retail",
    "💳 Average Credit — Corporate Only": "avg_credit_corp",
    "📅 Annual Avg Credit — All Segments": "annual_avg_credit_all",
    "📅 Annual Avg Credit — Retail Only": "annual_avg_credit_retail",
    "📅 Annual Avg Credit — Corporate Only": "annual_avg_credit_corp",
}

# make sure annual columns exist if user picks them in the chart menu
for key in list(KPI_OPTIONS.values()):
    if key.startswith("annual_mobile_usage"):
        base = key.replace("annual_", "")
        _ensure_annual_series_inplace(res_df, base, key)
    if key.startswith("annual_avg_credit"):
        base = key.replace("annual_", "")
        _ensure_annual_series_inplace(res_df, base, key)

chart_col1, chart_col2 = st.columns([2, 1])
with chart_col1:
    kpi_label = st.selectbox("📊 Select KPI to Visualize", list(KPI_OPTIONS.keys()),
                             help="Choose a metric to visualize over time.")
with chart_col2:
    show_band = False
    if "replication" in res_df.columns and (rep_choice == "Aggregate (multi)"):
        show_band = st.checkbox("📊 Show Variability Band", value=True,
                                help="Display mean ± 1 standard deviation across replications.")

kpi_col = KPI_OPTIONS[kpi_label]
res_df = ensure_kpi_column(res_df, kpi_col, logs_df)

if show_band and "replication" in res_df.columns:
    grp = res_df[["year", "replication", kpi_col]].dropna().groupby("year")[kpi_col]
    mean = grp.mean().reset_index(name="mean")
    std = grp.std(ddof=1).fillna(0).reset_index(name="std")
    band = mean.merge(std, on="year")
    if not band.empty:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=band["year"], y=band["mean"], mode="lines+markers", name="Mean",
                                 line=dict(color=BRAND_PRIMARY, width=3), marker=dict(size=8)))
        fig.add_trace(go.Scatter(x=pd.concat([band["year"], band["year"][::-1]]),
                                 y=pd.concat([band["mean"] + band["std"], (band["mean"] - band["std"])[::-1]]),
                                 fill='toself', name="±1 std", line=dict(width=0), opacity=0.2,
                                 fillcolor=BRAND_PRIMARY, hoverinfo="skip"))
        if "credit" in kpi_col:
            fig.update_yaxes(tickformat=",.0f")
        else:
            fig.update_yaxes(tickformat=".1%")
        fig.update_layout(title=f"{kpi_label} - Trend with Variability Band",
                          xaxis_title="Year", yaxis_title=kpi_label.split(" — ")[0],
                          template="plotly_white", showlegend=True, height=500, hovermode='x unified')
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("⚠️ No data available for variability band visualization")
else:
    if kpi_col not in res_df.columns:
        st.warning("⚠️ Selected KPI not available in results or logs.")
    else:
        plot_df = res_df[["year", kpi_col]].dropna().copy()
        if not plot_df.empty:
            plot_df.rename(columns={kpi_col: "value"}, inplace=True)
            plot_df["Series"] = chosen_prefix if replication_arg is None else f"{chosen_prefix} ({rep_choice})"
            fig = px.line(plot_df, x="year", y="value", color="Series", markers=True,
                          color_discrete_sequence=[BRAND_PRIMARY])
            if "credit" in kpi_col:
                fig.update_yaxes(tickformat=",.0f")
            else:
                fig.update_yaxes(tickformat=".1%")
            fig.update_layout(title=f"{kpi_label} - Time Series Analysis",
                              xaxis_title="Year", yaxis_title=kpi_label.split(" — ")[0],
                              template="plotly_white", showlegend=False, height=500, hovermode='x')
            fig.update_traces(line=dict(width=3), marker=dict(size=8))
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("⚠️ No data available for the selected KPI")

# ---------- Agent Analytics ----------
st.markdown(
    """
    <div class="logs-container">
        <div class="section-title">
            <span class="section-icon">🤖</span>
            Agent Behavior Analysis
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

if logs_df is None or logs_df.empty:
    st.markdown(
        """
        <div style="text-align: center; padding: 48px; background: #f8fafc; border-radius: 12px; border: 2px dashed #e5e7eb;">
            <div style="font-size: 48px; margin-bottom: 16px;">🤖</div>
            <h3 style="color: #6b7280; margin-bottom: 8px;">No Agent Logs Available</h3>
            <p style="color: #9ca3af; margin: 0;">Agent logs are typically only generated for r0 runs</p>
        </div>
        """,
        unsafe_allow_html=True
    )
else:
    yr_list = sorted([int(y) for y in logs_df["year"].dropna().unique()])
    agent_col1, agent_col2, agent_col3 = st.columns(3)
    with agent_col1:
        seg = st.selectbox("🎯 Agent Segment", ["all", "retail", "corporate"], index=0, help="Filter agents by business segment.")
    with agent_col2:
        year_pick = st.selectbox("📅 Analysis Year", yr_list, index=len(yr_list) - 1, help="Select year for detailed agent analysis.")
    with agent_col3:
        sample_size = st.selectbox("📊 Sample Size", [50, 100, 200, 500, "All"], index=2, help="Number of agents to display in the sample.")
    filt = logs_df.copy()
    if seg != "all":
        filt = filt[filt["segment"] == seg]
    filt = filt[filt["year"] == year_pick]
    if not filt.empty:
        st.markdown("#### 📈 **Agent Population Summary**")
        summary_cols = st.columns(4)
        with summary_cols[0]:
            total_agents = len(filt); st.metric("Total Agents", f"{total_agents:,}")
        with summary_cols[1]:
            active_agents = filt["active"].sum()
            active_pct = (active_agents / total_agents * 100) if total_agents > 0 else 0
            st.metric("Active Agents", f"{active_agents:,}", f"{active_pct:.1f}%")
        with summary_cols[2]:
            if "mobile_user" in filt.columns:
                mobile_users = filt["mobile_user"].sum()
                mobile_pct = (mobile_users / total_agents * 100) if total_agents > 0 else 0
                st.metric("Mobile Users", f"{mobile_users:,}", f"{mobile_pct:.1f}%")
        with summary_cols[3]:
            if "avg_credit" in filt.columns:
                avg_credit = filt["avg_credit"].mean()
                st.metric("Avg Credit", f"{avg_credit:,.0f} TND")
        st.markdown("---")
        st.markdown("#### 🔍 **Agent Sample Data**")
        if sample_size == "All":
            display_df = filt
        else:
            display_df = filt.sample(min(sample_size, len(filt)), random_state=42) if len(filt) > sample_size else filt
        st.dataframe(
            display_df,
            use_container_width=True,
            height=400,
            column_config={
                "agent_id": st.column_config.TextColumn("Agent ID", width="small"),
                "governorate": st.column_config.TextColumn("Governorate", width="medium"),
                "segment": st.column_config.TextColumn("Segment", width="small"),
                "active": st.column_config.CheckboxColumn("Active"),
                "mobile_user": st.column_config.CheckboxColumn("Mobile"),
                "avg_credit": st.column_config.NumberColumn("Credit (TND)", format="%.0f"),
            }
        )
        if len(display_df) > 0:
            st.markdown("#### 💡 **Quick Insights**")
            insights_cols = st.columns(2)
            with insights_cols[0]:
                if seg == "all":
                    retail_pct = (filt["segment"] == "retail").mean() * 100
                    st.markdown(f'<span class="info-chip">🛒 {retail_pct:.1f}% Retail Clients</span>', unsafe_allow_html=True)
                churn_rate = (1 - filt["active"].mean()) * 100
                chip_class = "success-chip" if churn_rate < 10 else "warning-chip" if churn_rate < 20 else "error-chip"
                st.markdown(f'<span class="{chip_class}">📉 {churn_rate:.1f}% Churn Rate</span>', unsafe_allow_html=True)
            with insights_cols[1]:
                if "mobile_user" in filt.columns:
                    mobile_adoption = filt["mobile_user"].mean() * 100
                    chip_class = "success-chip" if mobile_adoption > 70 else "warning-chip"
                    st.markdown(f'<span class="{chip_class}">📱 {mobile_adoption:.1f}% Mobile Adoption</span>', unsafe_allow_html=True)
                unique_gov = filt["governorate"].nunique()
                st.markdown(f'<span class="info-chip">🏪 {unique_gov} Governorates</span>', unsafe_allow_html=True)
    else:
        st.warning("⚠️ No agent data found for the selected filters.")

# ---------- Footer ----------
st.markdown("<br><br>", unsafe_allow_html=True)
st.markdown(
    f"""
    <div style="background: white; border-radius: 12px; padding: 20px; text-align: center; margin-top: 32px; border: 1px solid rgba(0,0,0,0.04);">
        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap;">
            <div style="display: flex; align-items: center; gap: 12px;">
                <span style="font-size: 24px;">📊</span>
                <span style="color: #6b7280; font-size: 14px; font-weight: 500;">
                    Tunisia Impact Simulator • Powered by Advanced Analytics
                </span>
            </div>
            <div style="display: flex; gap: 16px; align-items: center;">
                <span style="color: #9ca3af; font-size: 12px;">
                    Data processed: {datetime.now().strftime('%Y-%m-%d %H:%M')}
                </span>
                <span style="color: #9ca3af; font-size: 12px;">
                    🇹🇳 Tunisia Market Focus
                </span>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

# keep your chatbot FAB exactly as you had it
add_floating_robot("pages/06_Chat_Analyst.py", "Chat Analyst")
