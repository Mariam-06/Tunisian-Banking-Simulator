# batch_run.py
from __future__ import annotations
import os
import sys
import json
import subprocess
import re
from pathlib import Path
from datetime import datetime

# Optional aggregation (uses pandas if available)
try:
    import pandas as pd  # noqa: F401
    _HAS_PD = True
except Exception:
    _HAS_PD = False

# ----------------------------- Config via ENV -----------------------------
YEARS        = int(os.getenv("YEARS", 10))
REPS         = int(os.getenv("REPS", 3))
START_YEAR   = int(os.getenv("START_YEAR", 2020))
SEED         = int(os.getenv("SEED", 2025))

# Full run by default. Set USE_DEV_SAMPLES=1 to use sampled CSVs.
USE_DEV_SAMPLES = int(os.getenv("USE_DEV_SAMPLES", "0"))  # 0 = FULL DATA, 1 = DEV SAMPLES

# Only used if USE_DEV_SAMPLES=1
DOCTORS_SAMPLE = int(os.getenv("DOCTORS_SAMPLE", 1500))
CORP_SAMPLE    = int(os.getenv("CORP_SAMPLE", 400))

# If you explicitly set FAST_MC_N, it will cap Monte Carlo iterations.
# For FULL runs we leave it unset unless you set it yourself.
FAST_MC_N_RAW  = os.getenv("FAST_MC_N", "").strip()

# Filter scenarios by shell-style pattern, e.g. "*.json" or "scenarios_*.json"
SCEN_PAT = os.getenv("SCEN_PAT", "*.json")

SCEN_DIR = Path("scenarios")
DATA_DIR = Path("data")
PY       = sys.executable or "python"

# -------------------------------------------------------------------------

def title_from_stem(stem: str) -> str:
    s = re.sub(r"[_-]+", " ", stem).strip()
    s = re.sub(r"^(scenarios?|scenario)\s+", "", s, flags=re.I)
    return " ".join(w.capitalize() for w in s.split()) or "Custom Scenario"

def friendly_from_json(fp: Path) -> str:
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("name"):
            # trailing " - " keeps streamlit grouping nice & readable
            return f"{str(data['name']).strip()} - "
    except Exception:
        pass
    return f"{title_from_stem(fp.stem)} - "

def sample_csv(src: Path, dst: Path, n: int):
    dst.parent.mkdir(parents=True, exist_ok=True)
    with src.open("r", encoding="ISO-8859-1") as fin, dst.open("w", encoding="ISO-8859-1") as fout:
        header = fin.readline()
        if not header:
            return
        fout.write(header)
        for i, line in enumerate(fin, start=1):
            if i > n:
                break
            fout.write(line)

def _maybe_set_fast_mc():
    """
    For FULL runs, leave FAST_MC_N unset unless user explicitly set it.
    For DEV runs, default to 80 unless user overrides.
    """
    if USE_DEV_SAMPLES:
        if FAST_MC_N_RAW:
            os.environ["FAST_MC_N"] = FAST_MC_N_RAW
            print(f"[DEV] FAST_MC_N={FAST_MC_N_RAW} (user override)")
        else:
            os.environ["FAST_MC_N"] = "80"
            print("[DEV] FAST_MC_N=80 (default dev cap)")
    else:
        # FULL run
        if FAST_MC_N_RAW:
            os.environ["FAST_MC_N"] = FAST_MC_N_RAW
            print(f"[FULL] FAST_MC_N={FAST_MC_N_RAW} (WARNING: capping Monte Carlo for a full run)")
        else:
            os.environ.pop("FAST_MC_N", None)
            print("[FULL] FAST_MC_N unset (full-fidelity Monte Carlo)")

def _find_latest_results(prefix: str) -> Path | None:
    """
    Try to find the scenario's results file.
    Prefer '<prefix>sim_results_multi.csv' (replications combined),
    else fallback to the newest '<prefix>sim_results_*.csv'.
    """
    cand_multi = Path(f"{prefix}sim_results_multi.csv")
    if cand_multi.exists():
        return cand_multi
    # fallback by most-recent time
    matches = sorted(Path(".").glob(f"{prefix}sim_results_*.csv"), key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0] if matches else None

def _stream_run(cmd: list[str]) -> int:
    """
    Run a child process and stream its combined stdout/stderr live.
    Returns the child's returncode.
    """
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"  # ensure live prints from run.py
    proc = subprocess.Popen(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="")  # already has newline
    return proc.wait()

def main():
    _maybe_set_fast_mc()

    doctors = DATA_DIR / "synthetic_doctors.csv"
    corp    = DATA_DIR / "synthetic_corporate_aug.csv"
    econ    = DATA_DIR / "tunisia economic.csv"
    for p in (doctors, corp, econ, SCEN_DIR):
        if not p.exists():
            print(f"[ERROR] Missing: {p}")
            sys.exit(1)

    # Choose which CSVs to use
    if USE_DEV_SAMPLES:
        doctors_in = DATA_DIR / "synthetic_doctors_dev.csv"
        corp_in    = DATA_DIR / "synthetic_corporate_aug_dev.csv"
        sample_csv(doctors, doctors_in, DOCTORS_SAMPLE)
        sample_csv(corp,    corp_in,    CORP_SAMPLE)
        print(f"[INFO] Running in DEV SAMPLE mode: doctors={DOCTORS_SAMPLE}, corporate={CORP_SAMPLE}")
    else:
        doctors_in = doctors
        corp_in    = corp
        print("[INFO] Running in FULL DATA mode (no sampling)")

    scen_files = sorted(SCEN_DIR.glob(SCEN_PAT))
    scen_files = [p for p in scen_files if p.suffix.lower() == ".json"]
    if not scen_files:
        print(f"[ERROR] No scenario JSON files in '{SCEN_DIR}/' matching pattern '{SCEN_PAT}'.")
        sys.exit(1)

    print(f"[INFO] Scenarios={len(scen_files)} YEARS={YEARS} REPS={REPS} START_YEAR={START_YEAR} SEED={SEED}")

    aggregated_frames = []

    for scen in scen_files:
        prefix = friendly_from_json(scen)  # uses JSON "name" if present
        print(f"\n=== {scen.name} -> '{prefix}' ===")
        cmd = [
            PY, "run.py",
            "--scenario", str(scen),
            "--corp_csv", str(corp_in),
            "--doctors_csv", str(doctors_in),
            "--years", str(YEARS),
            "--start_year", str(START_YEAR),
            "--seed", str(SEED),
            "--replications", str(REPS),
            "--out_prefix", prefix,  # spaces OK
        ]
        # Echo a human-friendly command line
        print("[CMD]", " ".join(f'"{c}"' if " " in c else c for c in cmd))

        rc = _stream_run(cmd)
        if rc != 0:
            print(f"[ERROR] Child exited with code {rc} for scenario {scen.name}")
            sys.exit(rc)

        # Optional: collect per-scenario results for one big CSV
        if _HAS_PD:
            res_path = _find_latest_results(prefix)
            if res_path and res_path.exists():
                try:
                    df = pd.read_csv(res_path)
                    aggregated_frames.append(df)
                    print(f"[AGG] Collected: {res_path}")
                except Exception as e:
                    print(f"[WARN] Could not aggregate '{res_path}': {e}")

    print("\n[OK] All scenarios completed.")

    # Write an aggregated CSV if pandas is available
    if _HAS_PD and aggregated_frames:
        all_df = pd.concat(aggregated_frames, ignore_index=True)
        all_out = Path("ALL_sim_results.csv")
        all_df.to_csv(all_out, index=False)
        meta = {
            "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "years": YEARS,
            "start_year": START_YEAR,
            "replications": REPS,
            "seed": SEED,
            "mode": "FULL" if not USE_DEV_SAMPLES else "DEV_SAMPLES",
            "scenarios_count": len(scen_files),
            "note": "Each per-scenario file remains with its friendly prefix; this file aggregates all."
        }
        Path("ALL_run_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(f"[OK] Aggregated results -> {all_out} (+ ALL_run_meta.json)")
    elif not _HAS_PD:
        print("[INFO] pandas not available; skipping aggregated CSV. Per-scenario files are written with friendly prefixes.")

if __name__ == "__main__":
    main()
