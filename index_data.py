# index_data.py
from __future__ import annotations
import os, json
from pathlib import Path
from typing import Iterable, List, Tuple

import numpy as np
import pandas as pd
import faiss
import requests
from tqdm import tqdm

# -------- Settings --------
OLLAMA_URL   = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBED_MODEL  = os.getenv("EMBED_MODEL", "nomic-embed-text:latest")

INDEX_DIR    = Path(".rag")
FAISS_FILE   = INDEX_DIR / "index.faiss"
META_FILE    = INDEX_DIR / "meta.jsonl"

# How we chunk text before embedding
MAX_CHARS    = 1200      # target chars per chunk (safe for local embed)
OVERLAP      = 150
MAX_ROWS_PER_YEAR = 400

# What to index (matches your file names)
GLOBS = [
    "**/*sim_results*.csv",     # **/ means search in ALL subdirectories
    "**/*agent_logs*.csv",      # **/ means search in ALL subdirectories  
    "**/*run_meta*.json",       # **/ means search in ALL subdirectories
    "**/ALL_sim_results.csv",   # **/ means search in ALL subdirectories
    "scenarios/*.json",         # Already correct
]

# KPI columns we care about (will only use the ones that exist in a file)
KPI_WHITELIST = {
    "churn_rate_all","churn_rate_retail","churn_rate_corp",
    "annual_churn_rate_all","annual_churn_rate_retail","annual_churn_rate_corp",
    "mobile_usage_all","mobile_usage_retail","mobile_usage_corp",
    "avg_credit_all","avg_credit_retail","avg_credit_corp"
}

# -------- Helpers --------
def _normalize_text(s: str) -> str:
    return " ".join(str(s).split())

def _chunk_text(txt: str, max_chars=MAX_CHARS, overlap=OVERLAP) -> List[str]:
    txt = _normalize_text(txt)
    if len(txt) <= max_chars:
        return [txt]
    chunks = []
    i = 0
    while i < len(txt):
        chunks.append(txt[i:i+max_chars])
        i += max_chars - overlap
    return chunks

def _ollama_embed(texts: List[str]) -> np.ndarray:
    """
    Robust embedding call. Handles both {'embedding': [...]} and {'embeddings': [[...]]}.
    We embed one-by-one to keep memory predictable and to be compatible with Ollama.
    """
    vecs = []
    for t in texts:
        resp = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": EMBED_MODEL, "input": t},
            timeout=120,
        )
        js = resp.json()
        if "embedding" in js:
            vec = js["embedding"]
        elif "embeddings" in js and isinstance(js["embeddings"], list) and js["embeddings"]:
            vec = js["embeddings"][0]
        else:
            raise RuntimeError(f"Unexpected embeddings payload from Ollama: {js}")
        vecs.append(np.asarray(vec, dtype=np.float32))
    return np.vstack(vecs)



# ----------------- File Summarizers -----------------
def _summarize_sim_results_csv(path: Path) -> List[str]:
    """Enhanced KPI extraction from simulation results - PRESERVES FULL PATH INFO"""
    try:
        df = pd.read_csv(path)
    except Exception as e:
        return [f"[PARSE ERROR] {path}: {e}"]  # Include full path in error

    # Expanded KPI whitelist
    KPI_WHITELIST = {
        "year", "segment", "scenario",
        "churn_rate", "churn_rate_all", "churn_rate_retail", "churn_rate_corp",
        "annual_churn_rate", "annual_churn_rate_all", "annual_churn_rate_retail", "annual_churn_rate_corp",
        "mobile_usage", "mobile_usage_all", "mobile_usage_retail", "mobile_usage_corp",
        "avg_credit", "avg_credit_all", "avg_credit_retail", "avg_credit_corp",
        "retention_rate", "profit", "revenue", "market_share", "customer_count"
    }
    
    # Find relevant columns (case-insensitive)
    available_columns = [col for col in df.columns 
                        if any(kpi in col.lower() for kpi in KPI_WHITELIST)]
    
    if not available_columns:
        return _chunk_text(f"FILE: {path}\nCOLUMNS:{list(df.columns)}\nSAMPLE:\n{df.head(5).to_string(index=False)}")

    # Group by year and segment if available
    groupby_cols = []
    if "year" in df.columns:
        groupby_cols.append("year")
    if "segment" in df.columns:
        groupby_cols.append("segment")
    
    chunks = []
    if groupby_cols:
        # Create summarized chunks by year/segment
        for group_values, group_df in df.groupby(groupby_cols):
            if len(group_df) > MAX_ROWS_PER_YEAR:
                group_df = group_df.sample(MAX_ROWS_PER_YEAR, random_state=42)
            
            # CRITICAL FIX: Use full path instead of just filename
            summary_lines = [f"FILE: {path}", f"TYPE: sim_results"]  # <- CHANGED HERE
            if isinstance(group_values, tuple):
                for i, col in enumerate(groupby_cols):
                    summary_lines.append(f"{col}={group_values[i]}")
            else:
                summary_lines.append(f"{groupby_cols[0]}={group_values}")
            
            # Add KPI statistics
            for col in available_columns:
                if col in groupby_cols:
                    continue
                if pd.api.types.is_numeric_dtype(group_df[col]):
                    mean_val = group_df[col].mean()
                    std_val = group_df[col].std()
                    summary_lines.append(f"{col}: mean={mean_val:.3f}, std={std_val:.3f}")
            
            chunks.extend(_chunk_text("\n".join(summary_lines)))
    else:
        # Fallback for files without grouping columns
        # CRITICAL FIX: Use full path instead of just filename
        summary_lines = [f"FILE: {path}", "TYPE: sim_results"]  # <- CHANGED HERE
        for col in available_columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                mean_val = df[col].mean()
                summary_lines.append(f"{col}: mean={mean_val:.3f}")
        
        chunks.extend(_chunk_text("\n".join(summary_lines)))
    
    return chunks


def _summarize_agent_logs_csv(path: Path) -> List[str]:
    """Make agent logs searchable via YEAR-level stats."""
    try:
        df = pd.read_csv(path)
    except Exception as e:
        return [f"[PARSE ERROR] {path.name}: {e}"]

    info = [f"FILE: {path.name}", "TYPE: agent_logs"]

    if "year" in df.columns:
        years = sorted([int(y) for y in pd.to_numeric(df["year"], errors="coerce").dropna().unique()])
        for y in years[-10:]:  # last 10 years max
            g = df.loc[df["year"] == y]
            total = len(g)
            active = int(g.get("active", pd.Series(False)).sum()) if "active" in g.columns else None
            mobile = float(g.get("mobile_user", pd.Series(0)).mean()) if "mobile_user" in g.columns else None
            avgcr  = float(g.get("avg_credit", pd.Series(np.nan)).mean()) if "avg_credit" in g.columns else None
            info.append(f"YEAR {y}: total={total}, active={active}, mobile_user_mean={mobile}, avg_credit_mean={avgcr}")
    else:
        info.append("NO_YEAR_COLUMN")

    return _chunk_text("\n".join(info))

def _summarize_agent_logs_csv(path: Path) -> List[str]:
    """Make agent logs searchable via YEAR-level stats - PRESERVES FULL PATH"""
    try:
        df = pd.read_csv(path)
    except Exception as e:
        return [f"[PARSE ERROR] {path}: {e}"]  # Include full path

    # CRITICAL FIX: Use full path instead of just filename
    info = [f"FILE: {path}", "TYPE: agent_logs"]  # <- CHANGED HERE

    if "year" in df.columns:
        years = sorted([int(y) for y in pd.to_numeric(df["year"], errors="coerce").dropna().unique()])
        for y in years[-10:]:
            g = df.loc[df["year"] == y]
            total = len(g)
            active = int(g.get("active", pd.Series(False)).sum()) if "active" in g.columns else None
            mobile = float(g.get("mobile_user", pd.Series(0)).mean()) if "mobile_user" in g.columns else None
            avgcr  = float(g.get("avg_credit", pd.Series(np.nan)).mean()) if "avg_credit" in g.columns else None
            info.append(f"YEAR {y}: total={total}, active={active}, mobile_user_mean={mobile}, avg_credit_mean={avgcr}")
    else:
        info.append("NO_YEAR_COLUMN")

    return _chunk_text("\n".join(info))

def _summarize_run_meta_json(path: Path) -> List[str]:
    try:
        js = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"[PARSE ERROR] {path}: {e}"]  # Include full path

    # CRITICAL FIX: Use full path instead of just filename
    lines = [f"FILE: {path}", "TYPE: run_meta"]  # <- CHANGED HERE
    for k in ["name","description","years","start_year","replications","seed","mode"]:
        if k in js:
            lines.append(f"{k}={js[k]}")
    for k,v in js.items():
        if k in {"name","description","years","start_year","replications","seed","mode"}:
            continue
        lines.append(f"{k}={v}")
    return _chunk_text("\n".join(lines))

def _summarize_scenario_json(path: Path) -> List[str]:
    """scenarios/*.json compressed into searchable lines - PRESERVES FULL PATH"""
    try:
        js = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"[PARSE ERROR] {path}: {e}"]  # Include full path

    name = js.get("name", path.stem)
    events = js.get("events", {})
    # CRITICAL FIX: Use full path instead of just filename
    lines = [f"FILE: {path}", "TYPE: scenario", f"name={name}"]  # <- CHANGED HERE
    def _safe(v):
        if isinstance(v, (dict, list)):
            return json.dumps(v, ensure_ascii=False)
        return v
    for year, lst in sorted(events.items(), key=lambda kv: int(kv[0])):
        for ev in lst:
            parts = [f"year={year}", f"type={ev.get('type','unknown')}"]
            for k, v in ev.items():
                if k == "type": 
                    continue
                parts.append(f"{k}={_safe(v)}")
            lines.append("; ".join(parts))

    return _chunk_text("\n".join(lines))

def _summarize_file(path: Path) -> List[str]:
    lower = path.name.lower()
    if lower.endswith(".csv"):
        if "sim_results" in lower:
            return _summarize_sim_results_csv(path)
        if "agent_logs" in lower:
            return _summarize_agent_logs_csv(path)
        # generic CSV sample
        try:
            df = pd.read_csv(path)
            # CRITICAL FIX: Use full path instead of just filename
            return _chunk_text(f"FILE: {path}\nCOLUMNS:{list(df.columns)}\nSAMPLE:\n{df.head(10).to_string(index=False)}")  # <- CHANGED HERE
        except Exception as e:
            return [f"[PARSE ERROR] {path}: {e}"]  # Include full path

    if lower.endswith(".json"):
        if "run_meta" in lower:
            return _summarize_run_meta_json(path)
        if "scenarios" in str(path.parent).lower():
            return _summarize_scenario_json(path)
        # default: compact whole JSON
        try:
            js = json.loads(path.read_text(encoding="utf-8"))
            # CRITICAL FIX: Use full path instead of just filename
            return _chunk_text(f"FILE: {path}\nJSON:\n{json.dumps(js, ensure_ascii=False)}")  # <- CHANGED HERE
        except Exception as e:
            return [f"[PARSE ERROR] {path}: {e}"]  # Include full path

    # default plain text
    try:
        # CRITICAL FIX: Use full path instead of just filename
        return _chunk_text(f"FILE: {path}\n{path.read_text(encoding='utf-8')}")  # <- CHANGED HERE
    except Exception as e:
        return [f"[PARSE ERROR] {path}: {e}"]  # Include full path

def _scan_files() -> List[Path]:
    out = []
    for pattern in GLOBS:
        try:
            found_files = list(Path(".").glob(pattern))
            print(f"Pattern '{pattern}' found {len(found_files)} files")
            out.extend(found_files)
        except Exception as e:
            print(f"Error with pattern '{pattern}': {e}")
    
    # Also manually add any missed files with specific patterns
    manual_patterns = [
        "*Inflation Shock*.csv",
        "*Inflation Shock*.json", 
        "*Branch Competition*.csv",
        "*Branch Competition*.json",
        "*Price War*.csv",
        "*Price War*.json",
    ]
    
    for pattern in manual_patterns:
        try:
            found_files = list(Path(".").glob(pattern))
            print(f"Manual pattern '{pattern}' found {len(found_files)} files")
            for f in found_files:
                if f not in out:
                    out.append(f)
                    print(f"  Added: {f}")
        except Exception as e:
            print(f"Error with manual pattern '{pattern}': {e}")
    
    # unique, keep regular files only
    uniq = []
    seen = set()
    for p in out:
        if p.is_file() and p.resolve() not in seen:
            uniq.append(p)
            seen.add(p.resolve())
    
    print(f"Total unique files to index: {len(uniq)}")
    return uniq

# ----------------- Build Index -----------------
def main():
    INDEX_DIR.mkdir(parents=True, exist_ok=True)

    files = _scan_files()
    if not files:
        print("[BUILD] No matching files found.")
        return

    # Build chunks
    entries: List[Tuple[str, str]] = []  # (path, chunk_text)
    print(f"[BUILD] Scanning {len(files)} files…")
    for p in tqdm(files):
        chunks = _summarize_file(p)
        for ch in chunks:
            if ch.strip():
                entries.append((str(p.as_posix()), ch.strip()))

    print(f"[BUILD] Embeddings for {len(entries)} chunks from {len(files)} files…")

    # Embed
    texts = [ch for _, ch in entries]
    X = _ollama_embed(texts)

    # Normalize for inner product search
    faiss.normalize_L2(X)

    # Build FAISS index
    d = X.shape[1]
    idx = faiss.IndexFlatIP(d)
    idx.add(X)

    # Save
    faiss.write_index(idx, str(FAISS_FILE))
    with META_FILE.open("w", encoding="utf-8") as f:
        for (path, text) in entries:
            f.write(json.dumps({"path": path, "text": text}, ensure_ascii=False) + "\n")

    print(f"[OK] Wrote index: {FAISS_FILE} with {idx.ntotal} vectors")
    print(f"[OK] Wrote meta:  {META_FILE}")

if __name__ == "__main__":
    main()
