# tools/make_scenario.py
from __future__ import annotations
import json, argparse, pathlib, re
from typing import Dict, Any, List, Optional

INTENSITY = {
    "low":  {"dm_mult":0.6, "uplift_mult":0.6, "bps_mult":0.6, "pull_mult":0.6, "sat_mult":0.6, "rate_mult":0.6},
    "med":  {"dm_mult":1.0, "uplift_mult":1.0, "bps_mult":1.0, "pull_mult":1.0, "sat_mult":1.0, "rate_mult":1.0},
    "high": {"dm_mult":1.5, "uplift_mult":1.5, "bps_mult":1.5, "pull_mult":1.5, "sat_mult":1.5, "rate_mult":1.5},
}

SEG_ALL = ["retail", "corporate"]

def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))

def _normalize_type(t: str) -> str:
    t = (t or "").lower().strip()
    # unify aliases
    if t == "digital_disruption":
        return "digital_push"
    return t

def _normalize_target(ev: Dict[str, Any]) -> None:
    """Normalize ev['target'] into a list: ['retail','corporate'] / ['retail'] / ['corporate']."""
    if "target" not in ev or ev["target"] in (None, "", []):
        return
    tgt = ev["target"]
    if isinstance(tgt, str):
        tgt = [tgt]
    tgt = [str(x).lower().strip() for x in tgt]
    out: List[str] = []
    for x in tgt:
        if x in ("all", "*"):
            out = SEG_ALL[:]  # overwrite
            break
        if x in SEG_ALL and x not in out:
            out.append(x)
    if not out:
        # if user passed weird things, default to all
        out = SEG_ALL[:]
    ev["target"] = out

def _ensure_geo(ev: Dict[str, Any], geos: Optional[List[str]]) -> None:
    if geos:
        ev["geo_scope"] = {"governorates": geos}

def tweak_event(ev_in: Dict[str, Any], scale: Dict[str, float], geos: Optional[List[str]]) -> Dict[str, Any]:
    ev = dict(ev_in)  # copy
    et = _normalize_type(ev.get("type", ""))
    ev["type"] = et

    _normalize_target(ev)
    _ensure_geo(ev, geos)

    if et == "digital_push":
        if "delta_dm" in ev:
            ev["delta_dm"] = round(clamp(float(ev["delta_dm"]) * scale["dm_mult"], 0.0, 1.0), 4)

    elif et == "product_launch":
        if "campaign_uplift" in ev:
            ev["campaign_uplift"] = round(clamp(float(ev["campaign_uplift"]) * scale["uplift_mult"], 0.0, 1.0), 4)
        if "apr_bonus_bps" in ev:
            ev["apr_bonus_bps"] = int(round(float(ev["apr_bonus_bps"]) * scale["bps_mult"]))
        if "min_takeup" in ev:
            mt = ev["min_takeup"]
            if isinstance(mt, dict):
                for k, v in list(mt.items()):
                    try:
                        mt[k] = round(clamp(float(v) * scale["uplift_mult"], 0.0, 0.5), 4)
                    except Exception:
                        pass
            elif isinstance(mt, (int, float)):
                ev["min_takeup"] = round(clamp(float(mt) * scale["uplift_mult"], 0.0, 0.5), 4)

    elif et == "competitor_branch":
        if "pull_strength" in ev:
            ev["pull_strength"] = round(clamp(float(ev["pull_strength"]) * scale["pull_mult"], 0.0, 1.0), 4)

    elif et in ("macro_shock", "price_change"):
        if "sat_drop" in ev:
            ev["sat_drop"] = round(clamp(float(ev["sat_drop"]) * scale["sat_mult"], 0.0, 1.0), 4)
        if "rate_delta" in ev:
            base = float(ev["rate_delta"])
            sign = 1.0 if base >= 0 else -1.0
            ev["rate_delta"] = round(sign * abs(base) * scale["rate_mult"], 4)

    # Unknown types are just passed through unchanged (engine will warn at runtime)
    return ev

def _title_from_stem(stem: str) -> str:
    s = re.sub(r"[_-]+", " ", stem).strip()
    s = re.sub(r"^(scenarios?|scenario)\s+", "", s, flags=re.I)
    titled = " ".join(w.capitalize() for w in s.split())
    return titled or "Custom Scenario"

def _read_base(base_path: pathlib.Path) -> Dict[str, Any]:
    data = json.loads(base_path.read_text(encoding="utf-8"))
    # Accept envelope {"name":..,"description":..,"events":{..}} or legacy { "2026":[..], ... }
    if isinstance(data, dict) and "events" in data:
        return data  # envelope already
    else:
        # wrap legacy into envelope with inferred name
        return {"name": _title_from_stem(base_path.stem), "description": "", "events": data}

def _sorted_years(events: Dict[str, Any]) -> List[str]:
    try:
        return [str(y) for y in sorted(map(int, events.keys()))]
    except Exception:
        return list(events.keys())

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="Base scenario JSON (legacy or envelope)")
    ap.add_argument("--intensity", choices=list(INTENSITY.keys()), default="med")
    ap.add_argument("--geo", default="", help="Comma-separated governorates; leave empty to keep base geo")
    ap.add_argument("--name", default="", help="Override friendly scenario name for output (optional)")
    ap.add_argument("--description", default="", help="Optional description to include in output")
    ap.add_argument("--out", required=True, help="Output JSON path")
    ap.add_argument("--legacy_out", action="store_true",
                    help="Write legacy shape (years at root) instead of envelope (default: envelope)")
    args = ap.parse_args()

    base_path = pathlib.Path(args.base)
    out_path  = pathlib.Path(args.out)

    base_env = _read_base(base_path)
    base_events = base_env.get("events", {}) if isinstance(base_env, dict) else {}

    geos = [g.strip() for g in args.geo.split(",") if g.strip()] if args.geo else None
    scale = INTENSITY[args.intensity]

    # Build output envelope
    out_env: Dict[str, Any] = {
        "name": (args.name.strip() or base_env.get("name") or _title_from_stem(base_path.stem)),
        "description": (args.description if args.description != "" else base_env.get("description", "")),
        "events": {}
    }

    # Process all years/events
    for year in _sorted_years(base_events):
        try:
            year_evs = base_events.get(year, [])
            if not isinstance(year_evs, list):
                continue
            tweaked = [tweak_event(dict(ev), scale, geos) for ev in year_evs]
            out_env["events"][str(year)] = tweaked
        except Exception:
            # keep robust: skip malformed year bucket
            continue

    # Write file (envelope by default; legacy if requested)
    if args.legacy_out:
        # unwrap back to legacy shape for compatibility if needed
        legacy = out_env["events"]
        out_path.write_text(json.dumps(legacy, indent=2, ensure_ascii=False), encoding="utf-8")
    else:
        out_path.write_text(json.dumps(out_env, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[OK] Written {out_path.as_posix()}")
    print(f"     name: {out_env['name']!r}, years: {', '.join(_sorted_years(out_env['events'])) or '(none)'}")

if __name__ == "__main__":
    main()
