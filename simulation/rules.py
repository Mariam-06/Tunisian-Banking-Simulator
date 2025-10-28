# simulation/rules.py
"""
Behavioral rules for the AI Client Simulation.

This module provides compact, calibratable functions used by the model:
- DigitalSavings adoption probability (logistic)
- Churn hazard (logistic)
- Channel migration (Markov row with optional 'tilt' toward Mobile)
- Small helpers for event decay/spillover & safe configs

You can tune coefficients centrally here (CONFIG block) or via a tiny
calibration script that writes overrides to calib.json (optional).
"""

from __future__ import annotations
import json
from pathlib import Path
import numpy as np

# -------------------------------
# Tunable parameters (sane defaults)
# -------------------------------
CONFIG = {
    # Adoption coefficients (log-odds scale)
    "ADOPT_INTERCEPT": -1.50,           # base reluctance
    "ADOPT_DIGITAL_PREF": 0.80,         # agent prefers Mobile/Online
    "ADOPT_DIGITAL_MATURITY": 0.30,     # higher 'digital_maturity' helps
    "ADOPT_INCOME_LOG": 0.20,           # log-income effect
    "ADOPT_APR_COEF": 0.0020,           # +0.2% per +100 bps bonus
    "ADOPT_CAMPAIGN_COEF": 1.00,        # multiplies event campaign_uplift
    "ADOPT_PEER_COEF": 1.20,            # peer adoption (Bass-lite)

    # Churn coefficients (log-odds scale)
    "CHURN_INTERCEPT": -3.00,
    "CHURN_BRANCH_BIAS": 0.50,          # branch lovers churn more in digital era
    "CHURN_INFLATION_COEF": 0.30,       # per (inflation-6)/6 if >0
    "CHURN_TENURE_COEF": -0.25,         # tenure lowers churn
    "CHURN_DSAV_STICKINESS": -0.60,     # product reduces churn
    "CHURN_EVENT_DELTA_DEFAULT": 0.20,  # macro/competitor default bump (if event lacks delta)

    # Channel migration: baseline stay probabilities and small cross flows.
    "TRANSITIONS": {
        ("Branch", "Branch"): 0.90, ("Branch", "Online"): 0.07, ("Branch", "Mobile"): 0.03,
        ("Online", "Branch"): 0.04, ("Online", "Online"): 0.90, ("Online", "Mobile"): 0.06,
        ("Mobile", "Branch"): 0.03, ("Mobile", "Online"): 0.07, ("Mobile", "Mobile"): 0.90,
    },
    # Max yearly tilt mass moved from self-stay into "Mobile" during digital disruptions
    "MOBILE_TILT_MAX": 0.05,
}

# Optional override from calib.json (if present)
CALIB_PATH = Path("calib.json")
if CALIB_PATH.exists():
    try:
        cfg = json.loads(CALIB_PATH.read_text(encoding="utf-8"))
        CONFIG.update(cfg)
    except Exception:
        pass


# -------------------------------
# Helpers
# -------------------------------
def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + np.exp(-x))


def _safe(v, default):
    try:
        return float(v)
    except Exception:
        return default


# -------------------------------
# Adoption probability (DigitalSavings)
# -------------------------------
def adoption_prob_dsav(agent: dict, year: int, ctx: dict) -> float:
    """
    Compute probability to newly adopt DigitalSavings this year.

    agent: dict of attributes
      - channel_preference: 'Mobile'|'Online'|'Branch'
      - digital_maturity: 0..3 (optional)
      - income: numeric (optional)
      - products: ';'-joined string

    ctx: dict with event features for this agent & year:
      {
        "campaign_uplift": float,         # raw intensity (0..1-ish); multiplied by ADOPT_CAMPAIGN_COEF
        "apr_bonus_bps": float,           # e.g., 50 => +0.1 on logit if ADOPT_APR_COEF=0.002
        "peer_adoption": float,           # share (0..1) in this agent's (segment, governorate) last year
        "decay_factor": float,            # 1.0 (event year), then 0.6, 0.3, ...
      }

    Returns probability in [0,1].
    """
    # Once adopted, don't adopt again
    if "DigitalSavings" in str(agent.get("products", "")):
        return 0.0

    x = CONFIG["ADOPT_INTERCEPT"]

    if agent.get("channel_preference") in ("Mobile", "Online"):
        x += CONFIG["ADOPT_DIGITAL_PREF"]

    if _safe(agent.get("digital_maturity", 0), 0) >= 2:
        x += CONFIG["ADOPT_DIGITAL_MATURITY"]

    inc = _safe(agent.get("income", 0.0), 0.0)
    if inc > 0:
        x += CONFIG["ADOPT_INCOME_LOG"] * np.log1p(inc / 1000.0)

    # Event-driven levers
    apr_bps = _safe(ctx.get("apr_bonus_bps", 0.0), 0.0)
    x += CONFIG["ADOPT_APR_COEF"] * apr_bps

    camp = _safe(ctx.get("campaign_uplift", 0.0), 0.0) * _safe(ctx.get("decay_factor", 1.0), 1.0)
    x += CONFIG["ADOPT_CAMPAIGN_COEF"] * camp

    peer = _safe(ctx.get("peer_adoption", 0.0), 0.0)
    x += CONFIG["ADOPT_PEER_COEF"] * peer

    p = _sigmoid(x)
    # Optional minimum floors from event (rarely needed since we model log-odds)
    # p = max(p, _safe(ctx.get("min_takeup", 0.0), 0.0))
    return float(np.clip(p, 0.0, 1.0))


# -------------------------------
# Churn hazard (probability this year)
# -------------------------------
def churn_hazard(agent: dict, year: int, macro: dict, event_delta: float = 0.0) -> float:
    """
    Logistic hazard for churn. Sample with np.random.rand() < hazard.

    macro: dict with keys (if present): {"INFLATION": {year->value}, ...}
    event_delta: log-odds bump caused by macro_shock/competitor_branch in agent's cohort this year.
    """
    x = CONFIG["CHURN_INTERCEPT"]

    if agent.get("channel_preference") == "Branch":
        x += CONFIG["CHURN_BRANCH_BIAS"]

    infl = None
    try:
        infl = float(macro.get("INFLATION", {}).get(year))
    except Exception:
        infl = None
    if infl is not None and infl > 6.0:
        x += CONFIG["CHURN_INFLATION_COEF"] * ((infl - 6.0) / 6.0)

    tenure = _safe(agent.get("tenure_years", 0.0), 0.0)
    x += CONFIG["CHURN_TENURE_COEF"] * (min(5.0, max(0.0, tenure)) / 5.0)

    if "DigitalSavings" in str(agent.get("products", "")):
        x += CONFIG["CHURN_DSAV_STICKINESS"]

    x += _safe(event_delta, CONFIG["CHURN_EVENT_DELTA_DEFAULT"]) if event_delta else 0.0

    return float(np.clip(_sigmoid(x), 0.0, 1.0))


# -------------------------------
# Channel migration (Markov with tilt toward Mobile)
# -------------------------------
def next_channel(curr: str, seg: str, tilt_mobile: float = 0.0) -> str:
    """
    Given current channel, sample next channel.
    tilt_mobile: 0..MOBILE_TILT_MAX mass moved from 'stay' to 'Mobile' when disruption occurs.
    """
    T = CONFIG["TRANSITIONS"]
    row = {k2: v for (k1, k2), v in T.items() if k1 == curr}
    if not row:
        return curr or "Branch"

    if tilt_mobile and "Mobile" in row:
        # take from self-stay (curr->curr) and move into Mobile
        give = min(CONFIG["MOBILE_TILT_MAX"], max(0.0, float(tilt_mobile)))
        stay = row.get(curr, 0.0)
        moved = min(give, stay)
        row[curr] = max(0.0, stay - moved)
        row["Mobile"] = row.get("Mobile", 0.0) + moved

    ks = list(row.keys())
    ps = np.array([row[k] for k in ks], dtype=float)
    ps = ps / ps.sum() if ps.sum() > 0 else np.ones_like(ps) / len(ps)
    return str(np.random.choice(ks, p=ps))
