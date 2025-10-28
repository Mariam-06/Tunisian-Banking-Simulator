import argparse
import json
import math
import os
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

try:
    import yaml  # optional, only if you pass --mapping YAML
except Exception:
    yaml = None


# ------------------------- Configs / Mappings -------------------------

GOV_MAP = {
    # normalize to UPPERCASE with underscores removed
    "TUNIS": "TUNIS",
    "ARIANA": "ARIANA",
    "BEN AROUS": "BEN_AROUS",
    "BEN_AROUS": "BEN_AROUS",
    "MANOUBA": "MANOUBA",
    "NABEUL": "NABEUL",
    "ZAGHOUAN": "ZAGHOUAN",
    "BIZERTE": "BIZERTE",
    "BEJA": "BEJA",
    "JENDOUBA": "JENDOUBA",
    "KEF": "KEF",
    "SILIANA": "SILIANA",
    "SOUSSE": "SOUSSE",
    "MONASTIR": "MONASTIR",
    "MAHDIA": "MAHDIA",
    "SFAX": "SFAX",
    "KAIROUAN": "KAIROUAN",
    "KASSERINE": "KASSERINE",
    "SIDI BOUZID": "SIDI_BOUZID",
    "SIDI_BOUZID": "SIDI_BOUZID",
    "GAFSA": "GAFSA",
    "TOZEUR": "TOZEUR",
    "KEBILI": "KEBILI",
    "GABES": "GABES",
    "MEDENINE": "MEDENINE",
    "TATAOUINE": "TATAOUINE",
}

SECTOR_MAP = {
    # coarse buckets for corporate behavior knobs
    "MANUFACTURING": "Manufacturing",
    "CONSTRUCTION": "Construction",
    "RETAIL": "Trade",
    "WHOLESALE": "Trade",
    "TRADE": "Trade",
    "SERVICES": "Services",
    "TRANSPORT": "Services",
    "HOSPITALITY": "Services",
    "AGRICULTURE": "Agriculture",
    "MINING": "Industry",
    "ENERGY": "Industry",
    "ICT": "ICT",
    "FINANCE": "Finance",
    "HEALTH": "Services",
    "EDUCATION": "Services",
}

SIZE_RULES = [
    ("Micro", 0, 9),
    ("Small", 10, 49),
    ("Medium", 50, 249),
    ("Large", 250, 1000000),
]

DEFAULT_COLUMNS = {
    # WBES probable columns → internal keys; override via --mapping if needed
    "region": ["region", "governorate", "gov", "gouvernorat", "a2b", "a2"],
    "sector": ["sector", "industry", "secteur"],
    "employees": ["employees", "num_employees", "l1"],
    # Access to finance / credit line
    "credit_line": ["has_credit_line", "credit_line", "d1", "c9"],
    # Exporter flag
    "exporter": ["exporter", "is_exporter", "d3"],
    # Digital proxies
    "uses_internet": ["uses_internet", "ict_use", "m1"],
    "has_website": ["has_website", "m2"],
    "uses_mobile_money": ["uses_mobile_money", "m3"],
    # Relationship/quality proxies (will be rescaled)
    "relationship_depth": ["relationship_depth", "bank_meetings_per_year", "rm_visits"],
    "payment_delay_days": ["payment_delay_days", "avg_payment_delay", "d4"],
}

OUTPUT_COLUMNS = [
    "SEGMENT", "GOUVERNORAT", "SECTOR", "SIZE_BAND", "employees",
    "liquidity_ratio", "credit_need", "credit_line", "exporter",
    "digital_maturity", "price_elasticity", "svc_quality_sensitivity",
    "relationship_depth", "regional_presence", "channel_preference",
    "loyalty_score", "trust",
]

# Base credit need anchors (TND) by size band × sector (can be tuned)
CREDIT_NEED_BASE = {
    "Micro":   {"Trade": 40000, "Services": 50000, "Manufacturing": 70000, "Construction": 80000, "Agriculture": 35000, "ICT": 60000, "Finance": 120000, "Industry": 90000},
    "Small":   {"Trade": 90000, "Services": 110000, "Manufacturing": 150000, "Construction": 170000, "Agriculture": 80000,  "ICT": 140000, "Finance": 250000, "Industry": 180000},
    "Medium":  {"Trade": 250000,"Services": 280000, "Manufacturing": 400000, "Construction": 450000, "Agriculture": 220000, "ICT": 360000, "Finance": 700000, "Industry": 500000},
    "Large":   {"Trade": 700000,"Services": 800000, "Manufacturing":1200000, "Construction":1400000, "Agriculture": 600000, "ICT":1000000, "Finance": 2500000,"Industry":1500000},
}


# ------------------------- Utilities -------------------------

def _first_present(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
        # case-insensitive match
        for col in df.columns:
            if col.lower().strip() == c.lower().strip():
                return col
    return None


def normalize_governorate(val: str) -> Optional[str]:
    if pd.isna(val):
        return None
    s = str(val).upper().strip().replace("-", " ").replace("’", "'")
    s = " ".join(s.split())
    return GOV_MAP.get(s, s.replace(" ", "_"))


def normalize_sector(val: str) -> str:
    if pd.isna(val):
        return "Services"
    s = str(val).upper()
    for k, v in SECTOR_MAP.items():
        if k in s:
            return v
    # fall back
    return "Services"


def size_band_from_employees(n: float) -> str:
    n = 0 if pd.isna(n) else float(n)
    for label, lo, hi in SIZE_RULES:
        if lo <= n <= hi:
            return label
    return "Small"


def clip01(x):
    return float(np.clip(x, 0.0, 1.0))


def empirical01(series: pd.Series, default=0.5) -> float:
    if series is None or series.dropna().empty:
        return default
    # sample an observed value and add mild noise
    v = float(np.random.choice(series.dropna().values))
    return clip01(v)


def binarize(series: pd.Series, true_values=(1, "1", True, "TRUE", "Yes", "YES", "Y")) -> int:
    if series is None or series.dropna().empty:
        return 0
    val = np.random.choice(series.dropna().values)
    if isinstance(val, str):
        return int(val.strip() in true_values)
    if isinstance(val, (bool, np.bool_)):
        return int(val)
    try:
        return int(float(val) > 0.5)
    except Exception:
        return 0


def jitter(x, pct=0.15):
    return float(max(0.0, x * (1 + np.random.normal(0, pct))))


# ------------------------- Loaders -------------------------

def load_wbes(path: str, mapping: Optional[Dict[str, List[str]]] = None) -> pd.DataFrame:
    if not os.path.exists(path):
        raise FileNotFoundError(f"WBES file not found: {path}")
    df = pd.read_csv(path)
    cols = {k: (mapping.get(k) if mapping and k in mapping else DEFAULT_COLUMNS[k]) for k in DEFAULT_COLUMNS}
    out = pd.DataFrame()
    out["region"] = df[_first_present(df, cols["region"])].map(normalize_governorate)
    out["sector_raw"] = df[_first_present(df, cols["sector"])].map(normalize_sector)
    emp_col = _first_present(df, cols["employees"])
    out["employees"] = pd.to_numeric(df[emp_col], errors="coerce").fillna(10).clip(lower=1).astype(int)

    # binary-ish indicators
    out["credit_line"] = (df[_first_present(df, cols["credit_line"])] if _first_present(df, cols["credit_line"]) else 0)
    out["exporter"] = (df[_first_present(df, cols["exporter"])] if _first_present(df, cols["exporter"]) else 0)

    # digital proxies (convert to 0/1)
    def _to01(colnames):
        c = _first_present(df, colnames)
        if c is None: return pd.Series([np.nan] * len(df))
        s = df[c]
        if s.dtype == bool:
            return s.astype(int)
        try:
            return pd.to_numeric(s, errors="coerce")
        except Exception:
            return s.astype(str).str.lower().isin(["yes", "y", "true", "1"]).astype(int)

    out["uses_internet"] = _to01(cols["uses_internet"])
    out["has_website"] = _to01(cols["has_website"])
    out["uses_mobile_money"] = _to01(cols["uses_mobile_money"])

    # soft relationship proxies
    rel_col = _first_present(df, cols["relationship_depth"])
    out["relationship_depth_raw"] = pd.to_numeric(df[rel_col], errors="coerce") if rel_col else np.nan
    pay_col = _first_present(df, cols["payment_delay_days"])
    out["payment_delay_days"] = pd.to_numeric(df[pay_col], errors="coerce") if pay_col else np.nan
    return out


def load_ins(path: str) -> Optional[pd.DataFrame]:
    if path is None or not os.path.exists(path):
        return None
    ins = pd.read_csv(path)
    # Expect columns like: governorate, sector, size_band, firms
    # Normalize names
    ins.columns = [c.strip().lower() for c in ins.columns]
    gov_col = _first_present(ins, ["governorate", "gouvernorat", "gov"])
    sec_col = _first_present(ins, ["sector", "secteur"])
    size_col = _first_present(ins, ["size_band", "taille", "size"])
    n_col = _first_present(ins, ["firms", "count", "n"])
    if not all([gov_col, sec_col, size_col, n_col]):
        raise ValueError("INS file must have governorate/sector/size_band/firms columns (any reasonable names).")
    ins = ins[[gov_col, sec_col, size_col, n_col]].copy()
    ins.columns = ["GOUVERNORAT", "SECTOR", "SIZE_BAND", "firms"]
    ins["GOUVERNORAT"] = ins["GOUVERNORAT"].map(normalize_governorate)
    ins["SECTOR"] = ins["SECTOR"].map(normalize_sector)
    ins["SIZE_BAND"] = ins["SIZE_BAND"].astype(str).str.title()
    ins = ins.groupby(["GOUVERNORAT", "SECTOR", "SIZE_BAND"], as_index=False)["firms"].sum()
    return ins


def load_mapping(path: Optional[str]) -> Optional[Dict]:
    if not path: return None
    with open(path, "r", encoding="utf-8") as f:
        if path.lower().endswith((".yaml", ".yml")):
            if yaml is None:
                raise RuntimeError("pyyaml not installed, but a YAML mapping was provided.")
            return yaml.safe_load(f)
        return json.load(f)


# ------------------------- Sampling logic -------------------------

def _build_weights(ins: Optional[pd.DataFrame], wbes: pd.DataFrame) -> pd.DataFrame:
    if ins is None:
        # fallback: use WBES marginal distributions
        tmp = wbes.copy()
        tmp["GOUVERNORAT"] = tmp["region"]
        tmp["SECTOR"] = tmp["sector_raw"]
        tmp["SIZE_BAND"] = tmp["employees"].apply(size_band_from_employees)
        weights = tmp.groupby(["GOUVERNORAT", "SECTOR", "SIZE_BAND"]).size().reset_index(name="firms")
    else:
        weights = ins.copy()

    weights = weights[weights["firms"] > 0].copy()
    weights["w"] = weights["firms"] / weights["firms"].sum()
    return weights


def _fit_wbes_distributions(wbes: pd.DataFrame) -> Dict[str, pd.Series]:
    """Collect empirical distributions used for sampling."""
    dist = {}
    # Booleans: store observed 0/1 series
    dist["credit_line"] = wbes["credit_line"]
    dist["exporter"] = wbes["exporter"]
    dist["uses_internet"] = wbes["uses_internet"]
    dist["has_website"] = wbes["has_website"]
    dist["uses_mobile_money"] = wbes["uses_mobile_money"]

    # Relationship depth (will be rescaled to 0..1 later)
    dist["relationship_depth_raw"] = wbes["relationship_depth_raw"]
    dist["payment_delay_days"] = wbes["payment_delay_days"]

    # Employees by size band: empirical medians
    emp_by_size = (
        wbes.assign(SIZE_BAND=wbes["employees"].apply(size_band_from_employees))
            .groupby("SIZE_BAND")["employees"].median()
            .to_dict()
    )
    dist["emp_by_size_median"] = emp_by_size
    return dist


def _compose_digital_maturity(row, dist) -> float:
    u = []
    for k in ("uses_internet", "has_website", "uses_mobile_money"):
        s = dist[k]
        u.append(binarize(s))
    dm = (sum(u) / 3.0) if u else 0.5
    # add tiny noise, clamp
    return clip01(dm + np.random.normal(0, 0.05))


def _compose_relationship_depth(dist) -> float:
    raw = dist.get("relationship_depth_raw")
    if raw is None or raw.dropna().empty:
        base = 0.5
    else:
        # Normalize: we convert raw (e.g., visits per year or a 1..n ordinal) to 0..1 via rank
        r = raw.dropna().rank(pct=True)
        base = float(np.random.choice(r.values))
    return clip01(base + np.random.normal(0, 0.08))


def _compose_liquidity_ratio(sector: str, size_band: str, bvmt: Optional[pd.DataFrame]) -> float:
    # If you have BVMT, take sector median ± jitter; else rule-of-thumb by sector/size
    if bvmt is not None and {"SECTOR", "liquidity_ratio"}.issubset(set(bvmt.columns)):
        sub = bvmt[bvmt["SECTOR"] == sector]
        if not sub.empty:
            med = float(sub["liquidity_ratio"].median())
            return max(0.1, min(5.0, jitter(med, 0.25)))
    # fallback heuristics
    base = {
        "Manufacturing": 1.2, "Construction": 1.1, "Trade": 1.3, "Services": 1.4,
        "Agriculture": 1.15, "ICT": 1.5, "Finance": 2.0, "Industry": 1.25
    }.get(sector, 1.3)
    bump = {"Micro": +0.1, "Small": +0.05, "Medium": 0.0, "Large": -0.05}.get(size_band, 0.0)
    return max(0.1, min(5.0, jitter(base + bump, 0.2)))


def _compose_credit_need(size_band: str, sector: str) -> float:
    base = CREDIT_NEED_BASE.get(size_band, CREDIT_NEED_BASE["Small"]).get(sector, 120000)
    return float(np.random.normal(base, base * 0.25))  # 25% sigma


def _compose_price_elasticity(sector: str, size_band: str) -> float:
    # Corporate price elasticity lower than retail; varies by sector
    base = {
        "Finance": 0.20, "ICT": 0.25, "Manufacturing": 0.30, "Industry": 0.28,
        "Construction": 0.32, "Trade": 0.35, "Services": 0.33, "Agriculture": 0.30
    }.get(sector, 0.32)
    adj = {"Micro": +0.05, "Small": +0.03, "Medium": 0.0, "Large": -0.03}.get(size_band, 0.0)
    return clip01(np.random.normal(base + adj, 0.05))


def _compose_svc_quality_sensitivity(sector: str) -> float:
    base = {
        "Finance": 0.7, "ICT": 0.65, "Manufacturing": 0.55, "Industry": 0.55,
        "Construction": 0.5, "Trade": 0.6, "Services": 0.65, "Agriculture": 0.5
    }.get(sector, 0.6)
    return clip01(np.random.normal(base, 0.08))


def _compose_channel_preference(sector: str, size_band: str) -> str:
    # Corporate bias: larger → RM/Branch; ICT/Finance → Online
    if sector in ("ICT", "Finance"):
        p = [0.55, 0.35, 0.10]  # Online, Branch, Mobile
    else:
        p = [0.25, 0.65, 0.10]  # Online, Branch, Mobile
    if size_band in ("Micro", "Small"):
        p = [p[0] + 0.05, p[1] - 0.05, p[2]]  # slightly more online for small
    choice = np.random.choice(["Online", "Branch", "Mobile"], p=p)
    return choice


def _compose_loyalty_trust(size_band: str) -> Tuple[int, float]:
    # Larger firms often have deeper relationships
    mean_loyalty = {"Micro": 3.0, "Small": 3.2, "Medium": 3.5, "Large": 3.8}.get(size_band, 3.2)
    loyalty = int(np.clip(np.round(np.random.normal(mean_loyalty, 0.7)), 1, 5))
    trust = clip01(np.random.normal(0.72 + (0.05 if size_band in ("Medium", "Large") else 0.0), 0.08))
    return loyalty, trust


# ------------------------- Main builder -------------------------

def build_corporate_seed(
    wbes_path: str,
    ins_path: Optional[str],
    out_path: str,
    n: int,
    seed: int = 42,
    mapping_path: Optional[str] = None,
    bvmt_path: Optional[str] = None,
):
    np.random.seed(seed)

    mapping = load_mapping(mapping_path) if mapping_path else None
    wbes = load_wbes(wbes_path, mapping)

    ins = load_ins(ins_path) if ins_path else None
    bvmt = None
    if bvmt_path and os.path.exists(bvmt_path):
        bvmt = pd.read_csv(bvmt_path)
        if "SECTOR" in bvmt.columns:
            bvmt["SECTOR"] = bvmt["SECTOR"].map(normalize_sector)

    weights = _build_weights(ins, wbes)
    dist = _fit_wbes_distributions(wbes)

    # Expand to N rows according to weights
    weights = weights.sort_values("w", ascending=False).reset_index(drop=True)
    weights["n_target"] = np.floor(weights["w"] * n).astype(int)
    deficit = n - int(weights["n_target"].sum())
    if deficit > 0:
        # give the remainder to the top-weighted cells
        weights.loc[:deficit-1, "n_target"] += 1

    rows = []
    uid = 1
    for _, r in weights.iterrows():
        gov = r["GOUVERNORAT"]
        sec = r["SECTOR"]
        size = r["SIZE_BAND"]
        k = int(r["n_target"])
        if k <= 0:
            continue

        # median employees by size (with jitter)
        med_emp = dist["emp_by_size_median"].get(size, 20)
        emp_draw = np.maximum(1, np.random.normal(med_emp, med_emp * 0.35, k)).astype(int)

        for i in range(k):
            employees = int(emp_draw[i])
            digital_maturity = _compose_digital_maturity(None, dist)
            relationship_depth = _compose_relationship_depth(dist)
            liquidity_ratio = _compose_liquidity_ratio(sec, size, bvmt)
            credit_need = _compose_credit_need(size, sec)
            price_elasticity = _compose_price_elasticity(sec, size)
            svc_quality_sensitivity = _compose_svc_quality_sensitivity(sec)
            channel_preference = _compose_channel_preference(sec, size)
            loyalty_score, trust = _compose_loyalty_trust(size)

            rows.append({
                "SEGMENT": "corporate",
                "GOUVERNORAT": gov,
                "SECTOR": sec,
                "SIZE_BAND": size,
                "employees": employees,
                "liquidity_ratio": round(liquidity_ratio, 3),
                "credit_need": max(15000, float(credit_need)),
                "credit_line": binarize(dist["credit_line"]),
                "exporter": binarize(dist["exporter"]),
                "digital_maturity": round(digital_maturity, 3),
                "price_elasticity": round(price_elasticity, 3),
                "svc_quality_sensitivity": round(svc_quality_sensitivity, 3),
                "relationship_depth": round(relationship_depth, 3),
                # simple proxy: 1 for multi-governorate presence with small prob increasing by size
                "regional_presence": int(np.random.random() < {"Micro":0.03,"Small":0.06,"Medium":0.12,"Large":0.25}[size]),
                "channel_preference": channel_preference,
                "loyalty_score": int(loyalty_score),
                "trust": round(trust, 3),
            })
            uid += 1

    out = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)

    # Final hygiene
    out["GOUVERNORAT"] = out["GOUVERNORAT"].fillna("TUNIS")
    out["SECTOR"] = out["SECTOR"].fillna("Services")
    out["SIZE_BAND"] = out["SIZE_BAND"].fillna("Small")
    out["employees"] = out["employees"].clip(lower=1).astype(int)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    out.to_csv(out_path, index=False, encoding="utf-8")
    print(f"✅ Wrote {len(out):,} corporate rows to {out_path}")
    print("\nColumns:", ", ".join(out.columns))
    print("\nSample:\n", out.head(10).to_string(index=False))


# ------------------------- CLI -------------------------

def parse_args():
    p = argparse.ArgumentParser(description="Build synthetic corporate firm table for the simulation.")
    p.add_argument("--wbes", required=True, help="Path to WBES Tunisia firm-level CSV")
    p.add_argument("--ins", default=None, help="Path to INS business demography CSV (governorate×sector×size×firms)")
    p.add_argument("--bvmt", default=None, help="Optional BVMT financials CSV to calibrate liquidity ratios")
    p.add_argument("--mapping", default=None, help="Optional YAML/JSON mapping for WBES columns")
    p.add_argument("--out", required=True, help="Path to write synthetic_corporate.csv")
    p.add_argument("--n", type=int, default=10000, help="Number of synthetic firms to generate")
    p.add_argument("--seed", type=int, default=42, help="Random seed")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    build_corporate_seed(
        wbes_path=args.wbes,
        ins_path=args.ins,
        out_path=args.out,
        n=args.n,
        seed=args.seed,
        mapping_path=args.mapping,
        bvmt_path=args.bvmt,
    )