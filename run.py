import pandas as pd
from pathlib import Path
import numpy as np
import sys, inspect, argparse, traceback
from datetime import datetime
import json, platform, random
import re

# Ensure project root is first on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Import after path fix
from simulation.model import BankingSimulation
import simulation.model as model_mod
import simulation.agents as agents_mod

FORCE_CORP_CHANNEL_PRIORS = True  # can be overridden by --force_corp_channels


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--scenario", default="scenarios/scenarios_none.json", help="Path to scenarios JSON")
    p.add_argument("--corp_csv", default="data/synthetic_corporate_aug.csv", help="Corporate CSV path")
    p.add_argument("--doctors_csv", default="data/synthetic_doctors.csv", help="Retail (doctors) CSV path")
    p.add_argument("--years", type=int, default=10, help="Number of years to simulate")
    p.add_argument("--out_prefix", default="", help="Prefix for output files")
    p.add_argument("--force_corp_channels", action="store_true",
                   help="Force corporate channel priors (10% Mobile / 60% Online / 30% Branch)")
    p.add_argument("--seed", type=int, default=42, help="Random seed for replication 0")
    p.add_argument("--replications", type=int, default=1, help="Number of independent runs to average")
    # new args
    p.add_argument("--start_year", type=int, default=2020, help="Start year for the simulation")
    p.add_argument("--mc", action="store_true", help="Enable Monte Carlo enhancements")
    p.add_argument("--dev", action="store_true", help="Developer mode (extra debugging)")
    return p.parse_args()


def load_data(filepath):
    try:
        return pd.read_csv(filepath, encoding="ISO-8859-1")
    except UnicodeDecodeError:
        return pd.read_csv(filepath, encoding="utf-8")


def prepare_econ_data(raw_econ, start_year=2020):
    econ = raw_econ.copy()
    econ["YEAR"] = pd.to_datetime(econ["Year"], format="%Y")
    econ.set_index("YEAR", inplace=True)
    econ = econ.rename(columns={
        "Produit Intérieur Brut (MD)": "GDP",
        "Inflation (%)": "INFLATION"
    })[["GDP", "INFLATION"]]
    econ["GDP_GROWTH"] = econ["GDP"].pct_change() * 100
    econ = econ.dropna()
    econ = econ[econ.index.year >= start_year]
    return econ


def assign_retail_channel_prefs(doctors: pd.DataFrame) -> pd.DataFrame:
    doctors = doctors.copy()
    urban_govs = ["TUNIS", "ARIANA", "SOUSSE", "SFAX", "BEN_AROUS", "MANOUBA"]
    urban_mask = doctors["GOUVERNORAT"].astype(str).isin(urban_govs).to_numpy()
    prefs = np.full(len(doctors), "Branch", dtype=object)
    n_urban = int(urban_mask.sum())
    n_rural = len(doctors) - n_urban
    if n_urban > 0:
        prefs[urban_mask] = np.random.choice(["Mobile", "Online", "Branch"], size=n_urban, p=[0.5, 0.3, 0.2])
    if n_rural > 0:
        prefs[~urban_mask] = np.random.choice(["Mobile", "Online", "Branch"], size=n_rural, p=[0.2, 0.3, 0.5])
    doctors["channel_preference"] = prefs
    return doctors


def assign_corporate_channel_prefs(corporate: pd.DataFrame) -> pd.DataFrame:
    corporate = corporate.copy()
    if ("channel_preference" not in corporate.columns) or FORCE_CORP_CHANNEL_PRIORS:
        corporate["channel_preference"] = np.random.choice(
            ["Mobile", "Online", "Branch"],
            size=len(corporate),
            p=[0.10, 0.60, 0.30],
        )
    return corporate


def _write_meta(filename_base: str, *, scenario_path: str, seed: int, replications: int,
                years: int, corp_csv: str, doctors_csv: str, prefix: str,
                event_years: list[int] | None, scenario_name: str | None):
    meta = {
        "generated_at_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "scenario_path": str(scenario_path),
        "scenario_name": scenario_name,
        "years": years,
        "out_prefix": prefix,
        "seed": seed,
        "replications": replications,
        "corp_csv": str(corp_csv),
        "doctors_csv": str(doctors_csv),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "model_file": inspect.getfile(model_mod),
        "agents_file": inspect.getfile(agents_mod),
        "event_years": sorted(event_years or []),
    }
    with open(filename_base, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


def _extract_mean(value):
    """Helper: extract mean if KPI returns tuple"""
    if isinstance(value, (tuple, list)) and len(value) >= 1:
        return value[0]
    return value


# ----------------------------
# Scenario JSON compatibility
# ----------------------------
def _sanitize_name(name: str) -> str:
    s = name.strip()
    s = re.sub(r"[^\w\s\-]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s or "Custom Scenario"


def _resolve_scenario_path(orig_path):
    """
    Accept both legacy and envelope formats. If envelope with {"name":..., "events": {...}},
    write a temporary JSON containing only the year->events mapping and return that path.
    Returns: (effective_path, scenario_name)
    """
    p = Path(orig_path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        # Can't parse; just return original
        return str(p), p.stem

    # Envelope format
    if isinstance(data, dict) and "events" in data and isinstance(data["events"], dict):
        scen_name = _sanitize_name(str(data.get("name") or p.stem))
        events = {}
        for k, v in data["events"].items():
            try:
                y = int(str(k))
            except Exception:
                continue
            if isinstance(v, list):
                events[str(y)] = v
        # Write to temp file alongside project (stable name for debugging)
        tmp_dir = PROJECT_ROOT / "_tmp_scenarios"
        tmp_dir.mkdir(exist_ok=True, parents=True)
        safe = re.sub(r"[^A-Za-z0-9_\- ]", "", scen_name).strip().replace(" ", "_")
        tmp_path = tmp_dir / f"{safe}.json"
        tmp_path.write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(tmp_path), scen_name

    # Legacy: assume top-level years
    if isinstance(data, dict):
        scen_name = _sanitize_name(str(data.get("name") or p.stem)) if "name" in data else _sanitize_name(p.stem)
        has_years = any(str(k).isdigit() for k in data.keys())
        if has_years:
            return str(p), scen_name

    # Unknown shape; fall back
    return str(p), _sanitize_name(p.stem)


def run_once(args, seed_offset=0, save_agent_logs=True, out_prefix_extra=""):
    seed = int(args.seed) + int(seed_offset)
    np.random.seed(seed)
    random.seed(seed)

    # Resolve scenario (supports both legacy and {"name","events"} envelope)
    eff_scen_path, scen_name = _resolve_scenario_path(args.scenario)

    print("\n--- RUN seed", seed, "---")
    print("Using model module from:", inspect.getfile(model_mod))
    print("BankingSimulation class file:", inspect.getfile(BankingSimulation))
    print(f"Scenario file: {eff_scen_path}")
    print(f"Scenario name: {scen_name}")
    print(f"Output prefix: '{args.out_prefix}{out_prefix_extra}'")

    data_dir = Path("data")

    doctors = load_data(args.doctors_csv)
    if "GOUVERNORAT" not in doctors.columns:
        raise ValueError("synthetic_doctors.csv must contain 'GOUVERNORAT'.")
    doctors = assign_retail_channel_prefs(doctors)
    doctors["credit_need"] = np.random.normal(80_000, 20_000, len(doctors)).clip(10_000)
    doctors["SEGMENT"] = "retail"

    corporate = load_data(args.corp_csv)
    corporate["SEGMENT"] = "corporate"
    corporate = assign_corporate_channel_prefs(corporate)
    if "credit_need" not in corporate.columns:
        corporate["credit_need"] = 120_000

    raw_econ = load_data(data_dir / "tunisia economic.csv")
    econ_data = prepare_econ_data(raw_econ, start_year=args.start_year)

    agents_df = pd.concat([doctors, corporate], ignore_index=True)

    # Instantiate model with the effective scenario path
    model = BankingSimulation(agents_df, econ_data, scenario_path=eff_scen_path)

    # Align model start/current year with CLI (the class default may be 2020)
    try:
        model.start_year = int(args.start_year)
        model.current_year = int(args.start_year)
    except Exception:
        pass

    event_years = list(model.event_schedule.keys())
    all_event_years_sorted = sorted(event_years)
    print(f"\nLoaded scenario-based events for years: {all_event_years_sorted}")

    # Diagnostics: which events fall within the simulated window
    sim_start = int(args.start_year)
    sim_end = sim_start + int(args.years) - 1
    in_window = [y for y in all_event_years_sorted if sim_start <= y <= sim_end]
    if not in_window:
        print(f"[WARN] No scenario events fall into the simulation window {sim_start}–{sim_end}.")
    else:
        print(f"[INFO] Will apply events in years: {in_window}")

    results = []
    agent_logs = []
    prev_churned_by_seg = {"retail": set(), "corporate": set()}

    NUM_YEARS = int(args.years)
    for _ in range(NUM_YEARS):
        year_label = model.current_year
        print(f"[DEV] Year {year_label} ... stepping")
        model.step()
        print(f"[DEV] Year {year_label} ... done")

        churned_ids_by_seg = {
            seg: {a.unique_id for a in model.schedule.agents
                  if a.attributes.get("churned") and a.attributes.get("SEGMENT") == seg}
            for seg in ("retail", "corporate")
        }
        annual_churn_by_seg = {}
        for seg in ("retail", "corporate"):
            total_agents_seg = sum(1 for a in model.schedule.agents if a.attributes.get("SEGMENT") == seg)
            active_start = total_agents_seg - len(prev_churned_by_seg[seg])
            new_churns = len(churned_ids_by_seg[seg] - prev_churned_by_seg[seg])
            annual_churn_by_seg[seg] = (new_churns / active_start) if active_start > 0 else 0.0
            prev_churned_by_seg[seg] = churned_ids_by_seg[seg]

        results.append({
            "scenario": scen_name,
            "seed": seed,
            "year": year_label,

            "avg_credit_all": _extract_mean(model.get_average_credit_demand()),
            "mobile_usage_all": _extract_mean(model.get_channel_share("mobile")),
            "churn_rate_all": _extract_mean(model.get_churn_rate()),
            "product_newcc_all": _extract_mean(model.get_product_adoption_rate("NewCreditCard", active_only=True)),
            "product_dsav_all": _extract_mean(model.get_product_adoption_rate("DigitalSavings", active_only=True)),
            "product_splus_all": _extract_mean(model.get_product_adoption_rate("SavingsPlus", active_only=True)),

            "avg_credit_retail": _extract_mean(model.get_average_credit_demand(segment="retail")),
            "mobile_usage_retail": _extract_mean(model.get_channel_share("mobile", segment="retail")),
            "churn_rate_retail": _extract_mean(model.get_churn_rate(segment="retail")),
            "annual_churn_rate_retail": annual_churn_by_seg["retail"],
            "product_newcc_retail": _extract_mean(model.get_product_adoption_rate("NewCreditCard", active_only=True, segment="retail")),
            "product_dsav_retail": _extract_mean(model.get_product_adoption_rate("DigitalSavings", active_only=True, segment="retail")),
            "product_splus_retail": _extract_mean(model.get_product_adoption_rate("SavingsPlus", active_only=True, segment="retail")),

            "avg_credit_corp": _extract_mean(model.get_average_credit_demand(segment="corporate")),
            "mobile_usage_corp": _extract_mean(model.get_channel_share("mobile", segment="corporate")),
            "churn_rate_corp": _extract_mean(model.get_churn_rate(segment="corporate")),
            "annual_churn_rate_corp": annual_churn_by_seg["corporate"],
            "product_newcc_corp": _extract_mean(model.get_product_adoption_rate("NewCreditCard", active_only=True, segment="corporate")),
            "product_dsav_corp": _extract_mean(model.get_product_adoption_rate("DigitalSavings", active_only=True, segment="corporate")),
            "product_splus_corp": _extract_mean(model.get_product_adoption_rate("SavingsPlus", active_only=True, segment="corporate")),
        })

        if save_agent_logs:
            agent_logs.extend(model.get_agent_states(include_churned=True, year_label=year_label))

    # ----- Dynamic year-range filenames -----
    start_year = int(args.start_year)
    end_year = model.current_year - 1  # step() increments at end
    rng = f"{start_year}_{end_year}"

    pref = f"{args.out_prefix}{out_prefix_extra}"
    results_df = pd.DataFrame(results)

    out_res = f"{pref}sim_results_{rng}.csv"
    results_df.to_csv(out_res, index=False)
    print(f"[WRITE] {out_res}", flush=True)

    if save_agent_logs:
        out_logs = f"{pref}agent_logs_{rng}.csv"
        pd.DataFrame(agent_logs).to_csv(out_logs, index=False)
        print(f"[WRITE] {out_logs}", flush=True)

    out_meta = f"{pref}run_meta_{rng}.json"
    _write_meta(
        out_meta,
        scenario_path=eff_scen_path,
        seed=seed,
        replications=1,
        years=int(args.years),
        corp_csv=args.corp_csv,
        doctors_csv=args.doctors_csv,
        prefix=pref,
        event_years=list(model.event_schedule.keys()),
        scenario_name=scen_name,
    )
    print(f"[WRITE] {out_meta}", flush=True)

    return results_df


def main():
    args = parse_args()
    global FORCE_CORP_CHANNEL_PRIORS
    if args.force_corp_channels:
        FORCE_CORP_CHANNEL_PRIORS = True

    try:
        if args.replications <= 1:
            _ = run_once(args, seed_offset=0, save_agent_logs=True, out_prefix_extra="")
        else:
            all_results = []
            for r in range(args.replications):
                save_logs = (r == 0)
                out_extra = f"r{r}_"
                df_r = run_once(args, seed_offset=r, save_agent_logs=save_logs, out_prefix_extra=out_extra)
                all_results.append(df_r.assign(replication=r))
            full = pd.concat(all_results, ignore_index=True)
            out_multi = f"{args.out_prefix or ''}sim_results_multi.csv"
            full.to_csv(out_multi, index=False)
            print(f"[WRITE] {out_multi}", flush=True)
    except Exception:
        # Show the real error and STOP with non-zero exit so batch_run sees it.
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
