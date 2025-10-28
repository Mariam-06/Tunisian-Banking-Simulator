from __future__ import annotations
import argparse
import re
import unicodedata
from pathlib import Path
from typing import Optional

import pandas as pd

# ---- Canonical names (UPPERCASE, spaces, no accents)
CANON_GOVS = {
    "TUNIS","ARIANA","BEN AROUS","MANOUBA","NABEUL","ZAGHOUAN","BIZERTE","BEJA",
    "JENDOUBA","KEF","SILIANA","SOUSSE","MONASTIR","MAHDIA","SFAX","KAIROUAN",
    "KASSERINE","SIDI BOUZID","GABES","MEDENINE","TATAOUINE","GAFSA","TOZEUR","KEBILI"
}

# ---- Common aliases / variants
ALIASES = {
    "BENAROUS": "BEN AROUS",
    "BEN_AROUS": "BEN AROUS",
    "BEN-AROUS": "BEN AROUS",

    "SIDI_BOUZID": "SIDI BOUZID",
    "SIDI-BOUZID": "SIDI BOUZID",
    "SIDI BOU ZID": "SIDI BOUZID",

    "EL KEF": "KEF",
    "LE KEF": "KEF",

    "BEJA": "BEJA",         # handles Béja via accent stripping
    "GABES": "GABES",       # handles Gabès
    "MEDNINE": "MEDENINE",  # typo
}

def _strip_accents(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))

def normalize_governorate(x) -> str:
    if x is None:
        return "(UNKNOWN)"
    t = _strip_accents(str(x)).upper()
    t = re.sub(r"[\W_]+", " ", t)            # _, -, punctuation -> spaces
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"^(GOUVERNORAT|GOVERNORATE)\s+", "", t)  # strip prefixes
    t = ALIASES.get(t, t)
    return t if t in CANON_GOVS else t

def _find_gov_column(df: pd.DataFrame) -> Optional[str]:
    # Prefer unified column if present
    for c in df.columns:
        if c.lower() == "governorate":
            return c
    # common alternatives
    for c in df.columns:
        cl = c.lower()
        if "gouvernorat" in cl or "governorat" in cl or "governor" in cl:
            return c
    return None

def _read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except UnicodeDecodeError:
        return pd.read_csv(path, encoding="ISO-8859-1")

def process_file(path: Path, inplace: bool, suffix: str, keep_backup: bool) -> bool:
    df = _read_csv(path)
    col = _find_gov_column(df)
    if col is None:
        # nothing to normalize in this file
        return False

    before = set(str(x) for x in df[col].dropna().unique())
    df["governorate"] = df[col].map(normalize_governorate)
    after = set(str(x) for x in df["governorate"].dropna().unique())

    if inplace:
        if keep_backup:
            bak = path.with_suffix(path.suffix + ".bak")
            path.replace(bak)
            # write to original filename
            df.to_csv(path, index=False)
            print(f"[OK] {path.name} (in-place)  | backup: {bak.name}  | unique {len(before)} → {len(after)}")
        else:
            df.to_csv(path, index=False)
            print(f"[OK] {path.name} (in-place, no backup) | unique {len(before)} → {len(after)}")
    else:
        out = path.with_name(path.stem + suffix + path.suffix)
        df.to_csv(out, index=False)
        print(f"[OK] {out.name} (new file) | unique {len(before)} → {len(after)}")

    return True

def main():
    ap = argparse.ArgumentParser(description="Normalize governorate names in generated simulation CSVs.")
    ap.add_argument("--root", default=".", help="Project root to scan (default: current dir)")
    ap.add_argument("--inplace", action="store_true", help="Overwrite files in-place (creates .bak unless --no-backup)")
    ap.add_argument("--no-backup", action="store_true", help="When using --inplace, do not write .bak")
    ap.add_argument("--suffix", default="_norm", help="Suffix for new files when not using --inplace (default: _norm)")
    ap.add_argument("--glob", nargs="*", default=[
        "*_agent_logs_*.csv",  # contains governorate
        "*_sim_results_*.csv", # may or may not have governorate
        "ALL_sim_results.csv",
    ], help="Glob patterns to scan")
    args = ap.parse_args()

    root = Path(args.root)
    found = 0
    changed = 0

    for pattern in args.glob:
        for p in root.glob(pattern):
            found += 1
            try:
                changed |= bool(process_file(p, inplace=args.inplace, suffix=args.suffix, keep_backup=not args.no_backup))
            except Exception as e:
                print(f"[WARN] Skipped {p.name}: {e}")

    if found == 0:
        print("[INFO] No CSVs matched your patterns.")
    else:
        print(f"[DONE] Scanned {found} files.")

if __name__ == "__main__":
    main()
