# utils_dashboard.py
from __future__ import annotations
from pathlib import Path
from typing import Optional, List, Tuple, Dict
import re
import unicodedata
import streamlit as st
import numpy as np
import pandas as pd
from urllib.parse import quote, urlencode


# ------------------------------------------------------------------
# Project paths
# ------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent
RESULTS_DIR = PROJECT_ROOT  # adjust if your CSVs live elsewhere

# ------------------------------------------------------------------
# Small utilities
# ------------------------------------------------------------------
def _to_named_series(series_like, name: str) -> pd.Series:
    """Return a Series with .name, from Series/DataFrame/scalar."""
    if isinstance(series_like, pd.Series):
        s = series_like.copy(); s.name = name; return s
    if isinstance(series_like, pd.DataFrame):
        if "value" in series_like.columns:
            s = series_like["value"]
        else:
            num_cols = series_like.select_dtypes(include="number").columns
            s = series_like.iloc[:, 0] if len(num_cols) == 0 else series_like[num_cols[0]]
        s = s.copy(); s.name = name; return s
    try:
        val = float(series_like)
    except Exception:
        val = float("nan")
    return pd.Series([val], index=[0], name=name)

def add_metric(cols_list, prefix: str, seg: str, series_like):
    """Append a properly named Series into cols_list."""
    name = f"{prefix}_{seg}"
    s = _to_named_series(series_like, name)
    cols_list.append(s)

# ------------------------------------------------------------------
# Safe IO
# ------------------------------------------------------------------
def read_csv_safe(path: Path, **kwargs) -> Optional[pd.DataFrame]:
    if path is None:
        return None
    try:
        return pd.read_csv(path, **kwargs)
    except Exception:
        for enc in ("ISO-8859-1", "utf-8"):
            try:
                return pd.read_csv(path, encoding=enc, **kwargs)
            except Exception:
                pass
    return None

def read_json_safe(path: Path) -> Optional[dict]:
    if path is None:
        return None
    try:
        import json
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None

# ------------------------------------------------------------------
# Discovery helpers
# ------------------------------------------------------------------
def _switch_to_chat(chat_page_file: str, chat_page_label: str):
    """
    Try multiple ways to switch to the chat page so it works across Streamlit versions.
    - Prefer st.switch_page(file_path) when available
    - Otherwise use streamlit-extras' switch_page(label) if installed
    - If neither works, do nothing (user stays on page)
    """
    # 1) Newer Streamlit
    try:
        st.switch_page(chat_page_file)
        return
    except Exception:
        pass

    # 2) Fallback via streamlit-extras (pip install streamlit-extras)
    try:
        from streamlit_extras.switch_page_button import switch_page
        switch_page(chat_page_label)  # must match sidebar label
        return
    except Exception:
        pass
    # 3) Last resort: stay (no crash)

def add_floating_robot(page_file: str = "pages/06_Chat_Analyst.py", page_label: str = "Chat Analyst"):
    """
    Shows a floating robot button (bottom-right) that navigates to Chat Analyst.
    Uses a simple, reliable approach that actually works in Streamlit.
    """
    
    # Create a simple floating button using pure CSS and HTML
    # This approach uses a form submission which works reliably in Streamlit
    st.markdown(f"""
    <style>
      .fab-chat {{
        position: fixed;
        right: 24px;
        bottom: 24px;
        z-index: 100000;
      }}
      .fab-chat form {{
        margin: 0;
        padding: 0;
      }}
      .fab-chat button {{
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 64px; 
        height: 64px;
        border-radius: 20px;
        background: #f0f9ff;
        border: 2px solid #e0f2fe;
        box-shadow: 0 4px 20px rgba(56, 189, 248, 0.15), 0 2px 8px rgba(0, 0, 0, 0.05);
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        cursor: pointer;
        outline: none;
        font-size: 28px;
      }}
      .fab-chat button:hover {{
        transform: translateY(-2px);
        box-shadow: 0 8px 32px rgba(56, 189, 248, 0.2), 0 4px 16px rgba(0, 0, 0, 0.08);
        background: #e0f2fe;
        border-color: #bae6fd;
      }}
      .fab-chat button:active {{
        transform: translateY(-1px) scale(1.02);
      }}
      .fab-chat button:focus {{
        outline: 2px solid #38bdf8;
        outline-offset: 2px;
      }}
      @media (max-width: 640px) {{
        .fab-chat button {{ 
          width: 56px; 
          height: 56px;
          border-radius: 14px;
        }}
        .fab-chat button:before {{
          width: 24px;
          height: 24px;
        }}
      }}
    </style>

    <div class="fab-chat">
      <form action="#" method="get">
        <button type="submit" name="fab_clicked" value="true" title="Chat Analyst" aria-label="Chat Analyst">
          💬
        </button>
      </form>
    </div>
    """, unsafe_allow_html=True)
    
    # Check if the button was clicked via query parameters
    if st.query_params.get("fab_clicked") == "true":
        # Clear the parameter
        st.query_params.clear()
        # Navigate to the chat page
        try:
            st.switch_page(page_file)
        except Exception:
            try:
                from streamlit_extras.switch_page_button import switch_page
                switch_page(page_label)
            except Exception:
                st.error(f"Unable to navigate to {page_label}. Please use the sidebar navigation.")

def add_floating_robot_alternative(page_file: str = "pages/06_Chat_Analyst.py", page_label: str = "Chat Analyst"):
    """
    Alternative floating robot using Streamlit's native button with a custom robot SVG.
    This creates a modern, professional-looking robot icon.
    """
    
    # Create a container positioned at the bottom right
    with st.container():
        # Use columns to position the button
        col1, col2 = st.columns([10, 1])
        
        with col2:
            # Create the button with custom styling
            if st.button("💬", key="floating_robot_btn", help="Open Chat Analyst", type="primary"):
                try:
                    st.switch_page(page_file)
                except Exception:
                    try:
                        from streamlit_extras.switch_page_button import switch_page
                        switch_page(page_label)
                    except Exception:
                        st.error(f"Unable to navigate to {page_label}. Please use the sidebar navigation.")
    
    # CSS to make it floating with a custom robot design
    st.markdown("""
    <style>
    /* Target the specific button's container */
    .stColumns > div:last-child {
        position: fixed !important;
        right: 24px !important;
        bottom: 24px !important;
        z-index: 100000 !important;
        width: auto !important;
    }
    
    /* Style the robot button */
    .stColumns > div:last-child button[title="Open Chat Analyst"] {
        width: 70px !important;
        height: 70px !important;
        border-radius: 20px !important;
        background: #f0f9ff !important;
        border: 2px solid #e0f2fe !important;
        font-size: 32px !important;
        color: #0284c7 !important;
        box-shadow: 0 6px 25px rgba(56, 189, 248, 0.15), 0 3px 10px rgba(0,0,0,0.05) !important;
        transition: all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1) !important;
    }
    
    .stColumns > div:last-child button[title="Open Chat Analyst"]:hover {
        transform: translateY(-3px) scale(1.05) !important;
        box-shadow: 0 10px 35px rgba(56, 189, 248, 0.2), 0 6px 16px rgba(0,0,0,0.08) !important;
        background: #e0f2fe !important;
        border-color: #bae6fd !important;
    }
    
    .stColumns > div:last-child button[title="Open Chat Analyst"]:active {
        transform: translateY(-2px) scale(1.05) !important;
    }
    
    @media (max-width: 640px) {
        .stColumns > div:last-child {
            right: 16px !important;
            bottom: 16px !important;
        }
        
        .stColumns > div:last-child button[title="Open Chat Analyst"] {
            width: 60px !important;
            height: 60px !important;
        }
        
        .stColumns > div:last-child button[title="Open Chat Analyst"]:before {
            font-size: 24px !important;
        }
    }
    </style>
    """, unsafe_allow_html=True)

def add_floating_robot_modern(page_file: str = "pages/06_Chat_Analyst.py", page_label: str = "Chat Analyst"):
    st.markdown(f"""
    <style>
      .fab-chat-modern {{
        position: fixed;
        right: 24px;
        bottom: 24px;
        z-index: 100000;
      }}
      .fab-chat-modern form {{
        margin: 0;
        padding: 0;
      }}
      .fab-chat-modern button {{
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 68px; 
        height: 68px;
        border-radius: 20px;
        background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 50%, #bae6fd 100%);
        border: none;
        box-shadow: 0 8px 32px rgba(56, 189, 248, 0.2), 0 4px 16px rgba(0, 0, 0, 0.06);
        transition: all 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275);
        cursor: pointer;
        outline: none;
        position: relative;
        overflow: hidden;
      }}
      .fab-chat-modern button:before {{
        content: '';
        position: absolute;
        top: 14px;
        left: 50%;
        transform: translateX(-50%);
        width: 20px;
        height: 16px;
        background: #38bdf8;
        border-radius: 4px;
        box-shadow: 0 2px 6px rgba(56, 189, 248, 0.3);
      }}
      .fab-chat-modern button:after {{
        content: '';
        position: absolute;
        top: 18px;
        left: 50%;
        transform: translateX(-50%);
        width: 12px;
        height: 3px;
        background: #0ea5e9;
        border-radius: 1.5px;
        box-shadow: -4px 0 0 #0ea5e9, 4px 0 0 #0ea5e9;
      }}
      .robot-body {{
        position: absolute;
        bottom: 12px;
        left: 50%;
        transform: translateX(-50%);
        width: 16px;
        height: 18px;
        background: #38bdf8;
        border-radius: 3px;
        box-shadow: 0 2px 6px rgba(56, 189, 248, 0.3);
      }}
      .robot-body:before {{
        content: '';
        position: absolute;
        top: 4px;
        left: 50%;
        transform: translateX(-50%);
        width: 8px;
        height: 2px;
        background: #0ea5e9;
        border-radius: 1px;
        box-shadow: 0 4px 0 #0ea5e9, 0 8px 0 #0ea5e9;
      }}
      .fab-chat-modern button:hover {{
        transform: translateY(-4px) scale(1.08);
        box-shadow: 0 12px 40px rgba(56, 189, 248, 0.25), 0 8px 20px rgba(0, 0, 0, 0.08);
        background: linear-gradient(135deg, #e0f2fe 0%, #bae6fd 50%, #7dd3fc 100%);
      }}
      .fab-chat-modern button:active {{
        transform: translateY(-2px) scale(1.04);
      }}
      @media (max-width: 640px) {{
        .fab-chat-modern button {{ 
          width: 60px; 
          height: 60px;
          border-radius: 16px;
        }}
      }}
    </style>

    <div class="fab-chat-modern">
      <form action="#" method="get">
        <button type="submit" name="fab_clicked" value="true" title="Open AI Assistant" aria-label="Open AI Assistant">
          <div class="robot-body"></div>
        </button>
      </form>
    </div>
    """, unsafe_allow_html=True)
    
    if st.query_params.get("fab_clicked") == "true":
        st.query_params.clear()
        try:
            st.switch_page(page_file)
        except Exception:
            try:
                from streamlit_extras.switch_page_button import switch_page
                switch_page(page_label)
            except Exception:
                st.error(f"Unable to navigate to {page_label}. Please use the sidebar navigation.")

def handle_fab_routing(chat_page_file: str = "pages/06_Chat_Analyst.py", chat_page_label: str = "Chat Analyst"):
    """URL-based routing for the floating action button."""
    query_params = st.query_params
    if "goto" in query_params:
        target_file = query_params["goto"]
        if target_file == chat_page_file:
            try:
                st.switch_page(chat_page_file)
            except Exception:
                st.query_params.clear()
                st.info(f"Please navigate to '{chat_page_label}' from the sidebar.")
    elif "page" in query_params:
        target_page = query_params["page"]
        if target_page == chat_page_label:
            try:
                st.switch_page(chat_page_file)
            except Exception:
                try:
                    from streamlit_extras.switch_page_button import switch_page
                    switch_page(chat_page_label)
                except Exception:
                    st.query_params.clear()
                    st.info(f"Please navigate to '{chat_page_label}' from the sidebar.")

def _latest_matching(patterns: List[str]) -> Optional[Path]:
    """Return newest file (by mtime) among the given glob patterns."""
    matches: List[Path] = []
    seen = set()
    for pat in patterns:
        for p in RESULTS_DIR.glob(pat):
            if p.is_file() and p not in seen:
                matches.append(p)
                seen.add(p)
    if not matches:
        return None
    return max(matches, key=lambda p: p.stat().st_mtime)

def discover_prefixes() -> List[str]:
    """
    Discover available output prefixes by scanning result files:
      - {prefix}sim_results_multi.csv
      - {prefix}rN_sim_results_*.csv
      - {prefix}sim_results_*.csv
    """
    prefixes: set[str] = set()

    for p in RESULTS_DIR.glob("*sim_results_multi.csv"):
        prefixes.add(p.name.replace("sim_results_multi.csv", ""))

    rx_rep = re.compile(r"^(.*)r\d+_sim_results_.*\.csv$")
    for p in RESULTS_DIR.glob("*r*_sim_results_*.csv"):
        m = rx_rep.match(p.name)
        if m:
            prefixes.add(m.group(1))

    rx_van = re.compile(r"^(.*)sim_results_.*\.csv$")
    for p in RESULTS_DIR.glob("*sim_results_*.csv"):
        if p.name.endswith("sim_results_multi.csv"):
            continue
        m = rx_van.match(p.name)
        if m:
            prefixes.add(m.group(1))

    return sorted(prefixes)

def list_replications(prefix: str) -> List[str]:
    """Detect available replications for a prefix."""
    reps: set[str] = set()
    rx_new = re.compile(rf"^{re.escape(prefix)}r(\d+)_sim_results_.*\.csv$")
    for p in RESULTS_DIR.glob(f"{prefix}r*_sim_results_*.csv"):
        m = rx_new.match(p.name)
        if m:
            reps.add(m.group(1))

    rx_old = re.compile(rf"^{re.escape(prefix)}sim_results_rep(\d+)_.*\.csv$")
    for p in RESULTS_DIR.glob(f"{prefix}sim_results_rep*_*.csv"):
        m = rx_old.match(p.name)
        if m:
            reps.add(m.group(1))

    return sorted(reps, key=lambda x: int(x))

# ------------------------------------------------------------------
# Loaders
# ------------------------------------------------------------------
def load_sim_results(prefix: str, prefer_agg: bool = True, replication: Optional[str] = None) -> Optional[pd.DataFrame]:
    patterns: List[str] = []
    if replication is not None:
        r = str(replication)
        patterns += [
            f"{prefix}r{r}_sim_results_*.csv",
            f"{prefix}sim_results_rep{r}_*.csv",
        ]
    else:
        if prefer_agg:
            patterns += [
                f"{prefix}sim_results_multi.csv",
                f"{prefix}sim_results_agg_*.csv",
            ]
        patterns += [f"{prefix}sim_results_*.csv"]

    p = _latest_matching(patterns)
    return read_csv_safe(p) if p else None

def load_agent_logs(prefix: str, replication: Optional[str] = None) -> Optional[pd.DataFrame]:
    patterns: List[str] = []
    if replication is not None:
        r = str(replication)
        patterns += [
            f"{prefix}r{r}_agent_logs_*.csv",
            f"{prefix}agent_logs_rep{r}_*.csv",
        ]
    patterns += [
        f"{prefix}agent_logs_*.csv",
        f"{prefix}r0_agent_logs_*.csv",
    ]
    p = _latest_matching(patterns)
    return read_csv_safe(p, low_memory=False) if p else None

def load_run_meta(prefix: str, replication: Optional[str] = None) -> Optional[dict]:
    patterns: List[str] = []
    if replication is not None:
        r = str(replication)
        patterns += [f"{prefix}r{r}_run_meta_*.json"]
    patterns += [f"{prefix}run_meta_*.json"]
    p = _latest_matching(patterns)
    return read_json_safe(p) if p else None

# ------------------------------------------------------------------
# Normalization & transforms
# ------------------------------------------------------------------

# Canonical governorate names (UPPERCASE, spaces, no accents)
CANON_GOVS = {
    "TUNIS","ARIANA","BEN AROUS","MANOUBA","NABEUL","ZAGHOUAN","BIZERTE","BEJA",
    "JENDOUBA","KEF","SILIANA","SOUSSE","MONASTIR","MAHDIA","SFAX","KAIROUAN",
    "KASSERINE","SIDI BOUZID","GABES","MEDENINE","TATAOUINE","GAFSA","TOZEUR","KEBILI"
}
ALIASES = {
    "BENAROUS":"BEN AROUS","BEN_AROUS":"BEN AROUS","BEN-AROUS":"BEN AROUS",
    "SIDI_BOUZID":"SIDI BOUZID","SIDI-BOUZID":"SIDI BOUZID","SIDI BOU ZID":"SIDI BOUZID",
    "EL KEF":"KEF","LE KEF":"KEF","MEDNINE":"MEDENINE",
}

def _strip_accents(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))

def normalize_governorate(x) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "(UNKNOWN)"
    t = _strip_accents(str(x)).upper()
    t = re.sub(r"[\W_]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"^(GOUVERNORAT|GOVERNORATE)\s+", "", t)
    t = ALIASES.get(t, t)
    return t if t in CANON_GOVS else t

def normalize_governorate_column(df: pd.DataFrame) -> pd.DataFrame:
    """Create/overwrite a unified 'governorate' column (in-place) and return df."""
    if "governorate" in df.columns:
        base = "governorate"
    elif "GOUVERNORAT" in df.columns:
        base = "GOUVERNORAT"
    else:
        base = None
    if base is None:
        df["governorate"] = "(UNKNOWN)"
    else:
        df["governorate"] = df[base].map(normalize_governorate)
    return df

def governorate_options(logs_df: pd.DataFrame) -> List[str]:
    """Use normalized names for the governorate multiselect."""
    if "governorate" not in logs_df.columns:
        normalize_governorate_column(logs_df)
    return sorted(g for g in logs_df["governorate"].dropna().unique() if g != "(UNKNOWN)")

def normalize_logs(df: Optional[pd.DataFrame]) -> Optional[pd.DataFrame]:
    """Make log columns consistent and normalized."""
    if df is None or df.empty:
        return df
    required = [
        "agent_id", "year", "segment", "governorate",
        "channel_mobile_share", "credit_need", "churned",
        "products", "active", "satisfaction", "digital_maturity",
    ]
    lower = {c.lower(): c for c in df.columns}
    for col in required:
        if col not in df.columns:
            if col.lower() in lower:
                df.rename(columns={lower[col.lower()]: col}, inplace=True)
            else:
                df[col] = np.nan if col not in ("churned", "active") else False
    normalize_governorate_column(df)
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    df["segment"] = df["segment"].astype(str).str.lower()
    df["active"] = df["active"].astype(bool)
    df["churned"] = df["churned"].astype(bool)
    return df

def ensure_columns(df: Optional[pd.DataFrame], columns: List[str]) -> Optional[pd.DataFrame]:
    if df is None:
        return None
    for c in columns:
        if c not in df.columns:
            df[c] = np.nan
    return df

def get_year_range_from_results(df: Optional[pd.DataFrame]) -> Optional[Tuple[int, int]]:
    if df is None or df.empty or "year" not in df.columns:
        return None
    years = pd.to_numeric(df["year"], errors="coerce").dropna().astype(int)
    if years.empty:
        return None
    return int(years.min()), int(years.max())

# ------------------------------------------------------------------
# KPI helpers: “All / Retail / Corporate”
# ------------------------------------------------------------------
def seg_key(label: str) -> str:
    """UI label → suffix used in KPI columns."""
    m = {"All": "all", "Retail": "retail", "Corporate": "corp",
         "all": "all", "retail": "retail", "corporate": "corp"}
    return m.get(str(label), "all")

def kpi_column(base: str, seg_label: str) -> str:
    """Build a KPI column name like 'annual_churn_rate_all'."""
    return f"{base}_{seg_key(seg_label)}"

# ------------------------------------------------------------------
# Annual churn from logs (no rerun needed)
# ------------------------------------------------------------------
def annual_churn_series_from_logs(dfx: pd.DataFrame) -> pd.Series:
    """
    Annual churn rate = (first-time churns in year y) / (not-yet-churned at start of year y).
    Assumes dfx has columns: agent_id, year, churned (bool/int).
    """
    if dfx.empty:
        return pd.Series(dtype=float)

    d = dfx[["agent_id", "year", "churned"]].copy()
    d["year"] = d["year"].astype(int)
    d["churned"] = d["churned"].astype(bool)

    d = d.sort_values(["agent_id", "year"])
    d["prev_churned"] = d.groupby("agent_id")["churned"].shift(fill_value=False)
    d["new_churn"] = d["churned"] & (~d["prev_churned"])

    num = d.groupby("year")["new_churn"].sum().astype(float)
    den = d.groupby("year")["prev_churned"].apply(lambda s: float((~s).sum()))
    rate = num / den.replace(0.0, np.nan)
    rate.name = "annual_churn_rate"
    return rate

# ------------------------------------------------------------------
# Rebuild per-year KPI time series from logs (governorate-aware)
# ------------------------------------------------------------------
def rebuild_timeseries_from_logs(logs_df: pd.DataFrame, governorate_pick=None) -> pd.DataFrame:
    """
    Build per-year KPI time series from agent logs.
    Returns a DataFrame with a 'year' column and KPI columns:
      - churn_rate_{all|retail|corp}         (per-year mean of churned flag = cumulative share)
      - avg_credit_{all|retail|corp}        (per-year mean credit_need among non-churned)
      - mobile_usage_{all|retail|corp}      (per-year mean channel_mobile_share)
      - annual_churn_rate_{all|retail|corp} (true annual churn from first-time churns)
      - annual_avg_credit_{all|retail|corp} (YoY Δ of avg_credit)
      - annual_mobile_usage_{all|retail|corp} (YoY Δ of mobile_usage)
    """
    df = logs_df.copy()
    normalize_governorate_column(df)

    # Governorate filter (accepts single or multi)
    if governorate_pick:
        if isinstance(governorate_pick, (list, tuple, set)):
            sel = {normalize_governorate(g) for g in governorate_pick}
            df = df[df["governorate"].isin(sel)]
        else:
            df = df[df["governorate"] == normalize_governorate(governorate_pick)]

    # Empty skeleton if no rows
    if df.empty:
        cols = [
            "year",
            "churn_rate_all","avg_credit_all","mobile_usage_all",
            "churn_rate_retail","avg_credit_retail","mobile_usage_retail",
            "churn_rate_corp","avg_credit_corp","mobile_usage_corp",
            "annual_churn_rate_all","annual_churn_rate_retail","annual_churn_rate_corp",
            "annual_avg_credit_all","annual_avg_credit_retail","annual_avg_credit_corp",
            "annual_mobile_usage_all","annual_mobile_usage_retail","annual_mobile_usage_corp",
        ]
        return pd.DataFrame({c: pd.Series(dtype=float) for c in cols}).assign(year=pd.Series(dtype=int))

    # Types
    df["year"] = df["year"].astype(int)
    df = df.sort_values("year")
    df["churned"] = df["churned"].astype(bool)
    df["products"] = df.get("products", "").astype(str).fillna("")

    def seg_df(seg: str | None):
        if seg in (None, "all"):
            return df
        return df[df["segment"].str.lower() == seg]

    # Per-year means (single-bracket groupby → Series)
    def churn_series(dfx):         return dfx.groupby("year")["churned"].mean()
    def avg_credit_series(dfx):    return dfx.loc[~dfx["churned"]].groupby("year")["credit_need"].mean()
    def mobile_usage_series(dfx):  return dfx.groupby("year")["channel_mobile_share"].mean()

    cols_series = []
    # ALL
    add_metric(cols_series, "churn_rate", "all",    churn_series(seg_df("all")))
    add_metric(cols_series, "avg_credit", "all",    avg_credit_series(seg_df("all")))
    add_metric(cols_series, "mobile_usage", "all",  mobile_usage_series(seg_df("all")))
    # RETAIL
    add_metric(cols_series, "churn_rate", "retail", churn_series(seg_df("retail")))
    add_metric(cols_series, "avg_credit", "retail", avg_credit_series(seg_df("retail")))
    add_metric(cols_series, "mobile_usage","retail",mobile_usage_series(seg_df("retail")))
    # CORP
    add_metric(cols_series, "churn_rate", "corp",   churn_series(seg_df("corporate")))
    add_metric(cols_series, "avg_credit", "corp",   avg_credit_series(seg_df("corporate")))
    add_metric(cols_series, "mobile_usage","corp",  mobile_usage_series(seg_df("corporate")))
    # Annual churn (true annual, not delta)
    add_metric(cols_series, "annual_churn_rate", "all",    annual_churn_series_from_logs(seg_df("all")))
    add_metric(cols_series, "annual_churn_rate", "retail", annual_churn_series_from_logs(seg_df("retail")))
    add_metric(cols_series, "annual_churn_rate", "corp",   annual_churn_series_from_logs(seg_df("corporate")))

    out = pd.concat(cols_series, axis=1)
    out.index = out.index.astype(int)
    out.index.name = "year"
    out = out.sort_index().astype(float)

    # ---- NEW: "annual_*" for non-event KPIs as YoY deltas (no re-sim needed) ----
    for seg in ("all", "retail", "corp"):
        # YoY absolute change in avg_credit and mobile_usage
        if f"avg_credit_{seg}" in out.columns:
            out[f"annual_avg_credit_{seg}"] = out[f"avg_credit_{seg}"].diff()
        else:
            out[f"annual_avg_credit_{seg}"] = np.nan

        if f"mobile_usage_{seg}" in out.columns:
            out[f"annual_mobile_usage_{seg}"] = out[f"mobile_usage_{seg}"].diff()
        else:
            out[f"annual_mobile_usage_{seg}"] = np.nan

    # Forward-fill for readability (keeps first row NaN where appropriate)
    out = out.fillna(method="ffill")

    return out.reset_index()

# ------------------------------------------------------------------
# Governorate lists for UI
# ------------------------------------------------------------------
def list_governorates_from_logs(logs: Optional[pd.DataFrame]) -> List[str]:
    if logs is None or logs.empty:
        return []
    normalize_governorate_column(logs)
    return sorted([str(x) for x in logs["governorate"].dropna().unique() if x != "(UNKNOWN)"])
