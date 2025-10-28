from __future__ import annotations
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from pathlib import Path
import json

import glob
from utils_dashboard import add_floating_robot

from utils_dashboard import (
    discover_prefixes,
    list_replications,
    load_sim_results,
    get_year_range_from_results,
    load_agent_logs,
    normalize_logs,
    rebuild_timeseries_from_logs,
    list_governorates_from_logs,
    kpi_column,
    seg_key,
    normalize_governorate_column,
    governorate_options,
)

# Page Configuration
st.set_page_config(
    page_title="Analytics Dashboard | Compare to Baseline",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Professional Color Palette
COLORS = {
    'primary': '#0A6B5B',
    'secondary': '#059669',
    'accent': '#DC2626',
    'neutral': '#6B7280',
    'background': '#F8FAFC',
    'card': '#FFFFFF',
    'border': '#E5E7EB',
    'text_primary': '#111827',
    'text_secondary': '#6B7280'
}

# Custom CSS for Professional Styling
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
    .stApp {{
        background: linear-gradient(135deg, {COLORS['background']} 0%, #ffffff 100%);
        font-family: 'Inter', sans-serif;
    }}
    .main-header {{
        background: linear-gradient(90deg, {COLORS['primary']} 0%, #10B981 100%);
        padding: 2rem 0;
        border-radius: 0 0 20px 20px;
        margin: -1rem -1rem 2rem -1rem;
        box-shadow: 0 4px 20px rgba(30, 64, 175, 0.1);
    }}
    .header-content {{ color: white; text-align: center; padding: 0 2rem; }}
    .header-title {{ font-size: 2.5rem; font-weight: 700; margin: 0; text-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
    .header-subtitle {{ font-size: 1.1rem; opacity: 0.9; margin: 0.5rem 0 0 0; font-weight: 400; }}
    .metric-card {{
        background: {COLORS['card']};
        border: 1px solid {COLORS['border']};
        border-radius: 16px;
        padding: 1.5rem;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
        transition: all 0.3s ease;
        margin: 1rem 0;
    }}
    .metric-card:hover {{ transform: translateY(-2px); box-shadow: 0 8px 24px rgba(0, 0, 0, 0.1); }}
    .metric-card h3 {{ font-size: 1.1rem; color: {COLORS['text_secondary']}; margin: 0 0 0.5rem 0; font-weight: 500; }}
    .metric-card h1 {{ font-size: 2rem; color: {COLORS['text_primary']}; margin: 0 0 0.5rem 0; font-weight: 700; }}
    .metric-card .delta {{ font-size: 1rem; font-weight: 500; }}
    .selection-card {{
        background: {COLORS['card']};
        border: 2px solid {COLORS['border']};
        border-radius: 12px;
        padding: 1.25rem;
        margin: 1rem 0;
        position: relative; overflow: hidden;
    }}
    .selection-card::before {{
        content: '';
        position: absolute; top: 0; left: 0; right: 0; height: 4px;
        background: linear-gradient(90deg, {COLORS['primary']}, {COLORS['secondary']});
    }}
    .chart-title-card {{
        background: {COLORS['card']};
        border: 1px solid {COLORS['border']};
        border-radius: 12px;
        padding: 0.75rem 1rem;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.05);
        margin-bottom: 0.5rem; min-height: 80px;
        display: flex; flex-direction: column; justify-content: center;
    }}
    .chart-title-card h3 {{ font-size: 1.25rem; color: {COLORS['text_primary']}; margin: 0; font-weight: 600; }}
    .chart-title-card p {{ font-size: 0.875rem; color: {COLORS['text_secondary']}; margin: 0.25rem 0 0 0; }}
    .section-header {{
        display: flex; align-items: center; gap: 0.5rem;
        margin: 2rem 0 1rem 0; padding-bottom: 0.5rem; border-bottom: 2px solid {COLORS['border']};
    }}
    .section-title {{ font-size: 1.5rem; font-weight: 600; color: {COLORS['text_primary']}; margin: 0; }}
    .stSelectbox > div > div {{ border-radius: 8px; border: 2px solid {COLORS['border']}; transition: border-color 0.3s ease; }}
    .stSelectbox > div > div:focus-within {{ border-color: {COLORS['primary']}; box-shadow: 0 0 0 3px rgba(30, 64, 175, 0.1); }}
    .stMultiselect > div > div {{ border-radius: 8px; border: 2px solid {COLORS['border']}; }}
    .summary-table {{
        background: {COLORS['card']};
        border-radius: 12px; padding: 1.5rem;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
        border: 1px solid {COLORS['border']};
    }}
    .status-positive {{ color: {COLORS['secondary']}; font-weight: 600; }}
    .status-negative {{ color: {COLORS['accent']}; font-weight: 600; }}
    .status-neutral {{ color: {COLORS['neutral']}; font-weight: 600; }}
    .info-card {{
        background: linear-gradient(135deg, {COLORS['primary']}15, {COLORS['secondary']}10);
        border: 1px solid {COLORS['primary']}30; border-radius: 12px; padding: 1rem; margin: 1rem 0;
    }}
    .footer {{
        text-align: center; padding: 2rem 0 1rem 0;
        color: {COLORS['text_secondary']}; border-top: 1px solid {COLORS['border']}; margin-top: 3rem;
    }}
    .stDeployButton {{ display: none; }}
    #MainMenu {{ visibility: hidden; }} footer {{ visibility: hidden; }}
</style>
""", unsafe_allow_html=True)

# Header
st.markdown("""
<div class="main-header">
    <div class="header-content">
        <h1 class="header-title">📊 Analytics Dashboard</h1>
        <p class="header-subtitle">Compare Experiment vs Baseline Performance</p>
    </div>
</div>
""", unsafe_allow_html=True)

# Discover available simulations
prefixes = discover_prefixes()
if len(prefixes) < 2:
    st.error("⚠️ **Insufficient Data**: At least two simulation runs are required for comparison analysis.")
    st.info("💡 **Tip**: Ensure you have both experiment and baseline simulation data available.")
    st.stop()

# ---- helper: build annual (YoY) series if missing (no batch reruns) ----
def _ensure_annual_series_inplace(df: pd.DataFrame, base_col: str, annual_col: str) -> None:
    """
    If `annual_col` not present, create it as YoY diff of `base_col` within each replication (if present),
    else overall. Mutates df to add the column.
    """
    if df is None or df.empty or annual_col in df.columns or base_col not in df.columns or "year" not in df.columns:
        return
    d = df[["year", base_col] + (["replication"] if "replication" in df.columns else [])].copy()
    if "replication" in d.columns:
        d.sort_values(["replication", "year"], inplace=True)
        d[annual_col] = d.groupby("replication")[base_col].diff()
    else:
        d.sort_values(["year"], inplace=True)
        d[annual_col] = d[base_col].diff()
    df[annual_col] = d[annual_col]

# Selection Section
st.markdown('<div class="section-header"><h2 class="section-title">🔧 Configuration</h2></div>', unsafe_allow_html=True)
col1, col2, col3 = st.columns(3, gap="medium")

with col1:
    st.markdown("""<div class="selection-card"><h3>🧪 Experiment Setup</h3><p>Select the experimental simulation to analyze</p></div>""", unsafe_allow_html=True)
    exp_prefix = st.selectbox("Select Experiment Run", prefixes, index=len(prefixes) - 1, key="exp_prefix")
    exp_reps = list_replications(exp_prefix)
    exp_options = ["📈 Aggregate (multi-replication)"] + [f"📊 Replication {r}" for r in exp_reps] if exp_reps else ["📈 Aggregate (multi-replication)"]
    exp_view = st.selectbox("Analysis View", exp_options, index=0, key="exp_view")

with col2:
    st.markdown("""<div class="selection-card"><h3>📊 Baseline Setup</h3><p>Select the baseline simulation for comparison</p></div>""", unsafe_allow_html=True)
    base_prefix = st.selectbox("Select Baseline Run", prefixes, index=max(0, len(prefixes) - 2), key="base_prefix")
    base_reps = list_replications(base_prefix)
    base_options = ["📈 Aggregate (multi-replication)"] + [f"📊 Replication {r}" for r in base_reps] if base_reps else ["📈 Aggregate (multi-replication)"]
    base_view = st.selectbox("Analysis View", base_options, index=0, key="base_view")

with col3:
    st.markdown("""<div class="selection-card"><h3>📈 KPI Selection</h3><p>Select the metric and segment to analyze</p></div>""", unsafe_allow_html=True)
    metric_type = st.selectbox(
        "Metric Type",
        [
            "Churn Rate",
            "Annual Churn Rate",
            "Mobile Usage",
            "Annual Mobile Usage",       # NEW
            "Average Credit",
            "Annual Average Credit"      # NEW
        ],
        help="Choose the key performance indicator type"
    )
    segment = st.selectbox("Segment", ["All Customers", "Retail", "Corporate"], help="Choose the customer segment")

# KPI Mapping
col_map = {
    "Churn Rate": "churn_rate",
    "Annual Churn Rate": "annual_churn_rate",
    "Mobile Usage": "mobile_usage",
    "Annual Mobile Usage": "annual_mobile_usage",       # NEW
    "Average Credit": "avg_credit",
    "Annual Average Credit": "annual_avg_credit",       # NEW
}
seg_map = {"All Customers": "all", "Retail": "retail", "Corporate": "corp"}
col = f"{col_map[metric_type]}_{seg_map[segment]}"
kpi = f"{metric_type} ({segment})"

# Extract replication numbers
exp_rep = None if "Aggregate" in exp_view else exp_view.split()[-1]
base_rep = None if "Aggregate" in base_view else base_view.split()[-1]

# Load results
with st.spinner("🔄 Loading simulation data..."):
    exp = load_sim_results(exp_prefix, prefer_agg=True, replication=exp_rep)
    base = load_sim_results(base_prefix, prefer_agg=True, replication=base_rep)

if exp is None or base is None or exp.empty or base.empty:
    st.error("❌ **Data Loading Error**: Failed to load one or both datasets.")
    st.info("🔍 **Troubleshooting**: Verify that the simulation files exist and are properly formatted.")
    st.stop()

# Load logs for additional processing
logs_e = normalize_logs(load_agent_logs(exp_prefix))
logs_b = normalize_logs(load_agent_logs(base_prefix))
if logs_e is not None: normalize_governorate_column(logs_e)
if logs_b is not None: normalize_governorate_column(logs_b)

def write_chat_context(current_prefix: str | None, preferred_files: list[str] | None = None):
    ctx_dir = Path(".rag"); ctx_dir.mkdir(parents=True, exist_ok=True)
    payload = {"current_prefix": current_prefix or "", "preferred_files": preferred_files or []}
    (ctx_dir / "current_context.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

def _pref_files(prefix):
    pats = [f"{prefix}sim_results_*.csv", f"{prefix}sim_results_multi.csv", f"{prefix}agent_logs_*.csv", f"{prefix}run_meta_*.json"]
    files = []; [files.extend(glob.glob(p)) for p in pats]; return files[:8]

# Context for chat


def ensure_kpi(df: pd.DataFrame, colname: str, logs_df: pd.DataFrame) -> pd.DataFrame:
    """Ensure KPI column exists; if not, rebuild from logs (levels/annual churn only)."""
    if df is None or df.empty or colname in df.columns:
        return df
    if logs_df is None or logs_df.empty:
        return df
    ts = rebuild_timeseries_from_logs(logs_df)
    if ts is not None and not ts.empty and colname in ts.columns:
        if "year" in df.columns:
            return df.merge(ts[["year", colname]], on="year", how="left")
        return ts
    return df

def collapsed(df_in: pd.DataFrame, colname: str) -> pd.DataFrame:
    """Collapse multiple replications into single time series"""
    if df_in is None or df_in.empty or colname not in df_in.columns:
        return pd.DataFrame(columns=["year", colname])
    if "replication" in df_in.columns:
        g = df_in[["year", "replication", colname]].dropna().groupby("year")[colname].mean()
        return g.reset_index()
    return df_in[["year", colname]].dropna().copy()

# --- Build annual Mobile/Credit columns on the fly if user selected them ---
# Levels exist in most outputs as: mobile_usage_* and avg_credit_*.
# We synthesize annual_* as YoY diffs (pp for mobile %, TND for credit).
for df in (exp, base):
    for base_col, annual_col in [
        ("mobile_usage_all",    "annual_mobile_usage_all"),
        ("mobile_usage_retail", "annual_mobile_usage_retail"),
        ("mobile_usage_corp",   "annual_mobile_usage_corp"),
        ("avg_credit_all",      "annual_avg_credit_all"),
        ("avg_credit_retail",   "annual_avg_credit_retail"),
        ("avg_credit_corp",     "annual_avg_credit_corp"),
    ]:
        _ensure_annual_series_inplace(df, base_col, annual_col)

# Governorate filtering
govs = sorted(set(list_governorates_from_logs(logs_e) + list_governorates_from_logs(logs_b)))
if govs:
    st.markdown('<div class="section-header"><h2 class="section-title">🗺️ Geographic Filter</h2></div>', unsafe_allow_html=True)
    st.markdown('<div class="info-card"><p>Filter analysis by specific governorates. Leave empty to include all regions.</p></div>', unsafe_allow_html=True)
    pick = st.multiselect("Select Governorates", govs, default=[])
    if pick:
        with st.spinner(f"🔄 Applying geographic filter for {len(pick)} governorates..."):
            e_g = rebuild_timeseries_from_logs(logs_e, pick) if logs_e is not None else None
            b_g = rebuild_timeseries_from_logs(logs_b, pick) if logs_b is not None else None
        if e_g is not None and not e_g.empty: exp = e_g
        if b_g is not None and not b_g.empty: base = b_g
        # After replacing with logs-built series, synthesize annuals again for mobile/credit:
        for df in (exp, base):
            for base_col, annual_col in [
                ("mobile_usage_all",    "annual_mobile_usage_all"),
                ("mobile_usage_retail", "annual_mobile_usage_retail"),
                ("mobile_usage_corp",   "annual_mobile_usage_corp"),
                ("avg_credit_all",      "annual_avg_credit_all"),
                ("avg_credit_retail",   "annual_avg_credit_retail"),
                ("avg_credit_corp",     "annual_avg_credit_corp"),
            ]:
                _ensure_annual_series_inplace(df, base_col, annual_col)
        st.success(f"✅ **Filter Applied**: Analysis restricted to {', '.join(pick)}")

# Display year ranges
ey = get_year_range_from_results(exp)
by = get_year_range_from_results(base)
if ey and by:
    st.markdown(f"""
    <div class="info-card">
      <div style="display: flex; justify-content: space-around;">
        <div><h4 style="color: {COLORS['primary']};">🧪 Experiment Period</h4><p>{ey[0]} — {ey[1]}</p></div>
        <div><h4 style="color: {COLORS['accent']};">📊 Baseline Period</h4><p>{by[0]} — {by[1]}</p></div>
      </div>
    </div>
    """, unsafe_allow_html=True)

# Ensure KPI availability (will fill from logs for churn/annual churn if needed)
exp = ensure_kpi(exp, col, logs_e)
base = ensure_kpi(base, col, logs_b)

if col not in exp.columns or col not in base.columns:
    st.warning(f"⚠️ **Data Unavailable**: The selected KPI '{kpi}' is not available in one or both datasets.")
    st.info("💡 **Suggestion**: Try selecting a different KPI or check your data sources.")
    st.stop()

# Prepare comparison data
E = collapsed(exp, col).rename(columns={col: "exp"})
B = collapsed(base, col).rename(columns={col: "base"})
M = pd.merge(E, B, on="year", how="inner")

if M.empty:
    st.warning("⚠️ **No Overlap**: No overlapping years found between experiment and baseline data.")
    st.info("🔍 **Check**: Verify that both datasets cover similar time periods.")
    st.stop()

M["delta"] = M["exp"] - M["base"]
M["delta_pct"] = ((M["exp"] - M["base"]) / M["base"] * 100).fillna(0)

# Visualization Section
st.markdown('<div class="section-header"><h2 class="section-title">📊 Comparative Analysis</h2></div>', unsafe_allow_html=True)
col_viz1, col_viz2 = st.columns(2, gap="large")

with col_viz1:
    st.markdown(f"""
        <div class="chart-title-card">
          <h3>{kpi} Comparison</h3>
          <p>Experiment vs Baseline</p>
        </div>
    """, unsafe_allow_html=True)

    fig1 = go.Figure()
    fig1.add_trace(go.Scatter(x=M['year'], y=M['exp'], mode='lines+markers', name='Experiment',
                              line=dict(color=COLORS['primary'], width=3),
                              marker=dict(size=8, color=COLORS['primary']),
                              hovertemplate='<b>Experiment</b><br>Year: %{x}<br>Value: %{y}<extra></extra>'))
    fig1.add_trace(go.Scatter(x=M['year'], y=M['base'], mode='lines+markers', name='Baseline',
                              line=dict(color=COLORS['accent'], width=3, dash='dash'),
                              marker=dict(size=8, color=COLORS['accent']),
                              hovertemplate='<b>Baseline</b><br>Year: %{x}<br>Value: %{y}<extra></extra>'))

    fig1.update_layout(
        title={'text': f"<b>{kpi} Comparison</b>", 'x': 0.5, 'xanchor': 'center', 'font': {'size': 16, 'color': COLORS['text_primary']}},
        xaxis_title="Year",
        yaxis_title=kpi.split('(')[0].strip(),
        template="plotly_white",
        hovermode='x unified',
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )

    # Y-axis formatting:
    # - churn/mobile (levels or annual) → percentage scale
    # - credit (levels or annual) → number (TND)
    if "credit" in col.lower():
        fig1.update_yaxes(tickformat=",.0f")
    else:
        fig1.update_yaxes(tickformat=".1%")  # shows pp visually for annual mobile since values are deltas in proportion

    st.plotly_chart(fig1, use_container_width=True)

with col_viz2:
    st.markdown("""
        <div class="chart-title-card">
          <h3>Performance Delta</h3>
          <p>Experiment – Baseline</p>
        </div>
    """, unsafe_allow_html=True)

    colors = [COLORS['secondary'] if x >= 0 else COLORS['accent'] for x in M['delta']]
    fig2 = go.Figure(data=[go.Bar(x=M['year'], y=M['delta'], marker_color=colors,
                                  hovertemplate='<b>Delta</b><br>Year: %{x}<br>Difference: %{y}<extra></extra>', name='Delta')])
    fig2.update_layout(
        title={'text': f"<b>Performance Delta</b><br><sub>Experiment - Baseline</sub>", 'x': 0.5, 'xanchor': 'center', 'font': {'size': 16, 'color': COLORS['text_primary']}},
        xaxis_title="Year",
        yaxis_title="Delta",
        template="plotly_white",
        showlegend=False
    )
    fig2.add_hline(y=0, line_dash="dot", line_color=COLORS['neutral'], opacity=0.5)

    if "credit" in col.lower():
        fig2.update_yaxes(tickformat=",.0f")
    else:
        fig2.update_yaxes(tickformat=".1%")

    st.plotly_chart(fig2, use_container_width=True)

# Summary Section
st.markdown('<div class="section-header"><h2 class="section-title">📋 Executive Summary</h2></div>', unsafe_allow_html=True)

row = M.sort_values("year").iloc[-1]
if "credit" in col.lower():
    fmt_val = lambda v: f"{v:,.0f}"
else:
    fmt_val = lambda v: f"{v*100:.1f}%"

delta_value = row["delta"]
if abs(delta_value) < 0.001:
    status_class = "status-neutral"; status_icon = "🔄"; status_text = "Neutral"
elif "churn" in col.lower():
    status_class = "status-positive" if delta_value < 0 else "status-negative"
    status_icon = "📉" if delta_value < 0 else "📈"
    status_text = "Improved" if delta_value < 0 else "Declined"
else:
    status_class = "status-positive" if delta_value > 0 else "status-negative"
    status_icon = "📈" if delta_value > 0 else "📉"
    status_text = "Improved" if delta_value > 0 else "Declined"

col_sum1, col_sum2, col_sum3, col_sum4 = st.columns(4)
with col_sum1:
    st.markdown(f"""<div class="metric-card"><h3>📅 Analysis Year</h3><h1>{int(row['year'])}</h1></div>""", unsafe_allow_html=True)
with col_sum2:
    st.markdown(f"""<div class="metric-card"><h3>📊 Baseline</h3><h1>{fmt_val(row['base'])}</h1></div>""", unsafe_allow_html=True)
with col_sum3:
    st.markdown(f"""<div class="metric-card"><h3>🧪 Experiment</h3><h1>{fmt_val(row['exp'])}</h1></div>""", unsafe_allow_html=True)
with col_sum4:
    st.markdown(f"""<div class="metric-card"><h3>{status_icon} Performance</h3><h1 class="{status_class}">{("+" if row["delta"] >= 0 else "") + fmt_val(row["delta"])}</h1><p class="{status_class}">{status_text}</p></div>""", unsafe_allow_html=True)

# Detailed Statistics
if len(M) > 1:
    st.markdown('<div class="section-header"><h2 class="section-title">📊 Statistical Analysis</h2></div>', unsafe_allow_html=True)
    col_stat1, col_stat2, col_stat3 = st.columns(3)
    with col_stat1:
        avg_delta = M['delta'].mean()
        st.markdown(f"""<div class="metric-card"><h3>📈 Average Delta</h3><h1>{fmt_val(avg_delta)}</h1></div>""", unsafe_allow_html=True)
    with col_stat2:
        max_delta = M['delta'].max()
        st.markdown(f"""<div class="metric-card"><h3>📊 Max Improvement</h3><h1>{fmt_val(max_delta)}</h1></div>""", unsafe_allow_html=True)
    with col_stat3:
        std_delta = M['delta'].std()
        st.markdown(f"""<div class="metric-card"><h3>📉 Volatility (Std Dev)</h3><h1>{fmt_val(std_delta)}</h1></div>""", unsafe_allow_html=True)

# Footer
st.markdown("""
<div class="footer">
    <p><strong>Analytics Dashboard</strong> • Powered by Streamlit & Plotly</p>
    <p>Professional data visualization and comparative analysis platform</p>
</div>
""", unsafe_allow_html=True)

# keep your chatbot FAB exactly as before
add_floating_robot("pages/06_Chat_Analyst.py", "Chat Analyst")
