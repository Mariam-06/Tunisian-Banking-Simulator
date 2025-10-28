# tools/migrate_scenario_names.py
from __future__ import annotations
import json, re
from pathlib import Path

SCEN_DIR = Path("scenarios")
SCEN_DIR.mkdir(exist_ok=True, parents=True)

# Friendly names for known files (edit as you like)
KNOWN = {
    "scenarios_none": "Baseline (No Events)",
    "scenarios": "Branch Competition & 2028 Macro",
    "scenarios_alt": "Digital Push & Savings Launch",
    "scenarios_inflation_shock": "Inflation Shock",
    "scenarios_price_war": "Price War",
}

def title_from_stem(stem: str) -> str:
    s = re.sub(r"[_-]+", " ", stem).strip()
    s = re.sub(r"^(scenarios?|scenario)\s+", "", s, flags=re.I)
    return " ".join(w.capitalize() for w in s.split()) or "Custom Scenario"

def migrate_one(p: Path) -> bool:
    try:
        raw = p.read_text(encoding="utf-8")
        data = json.loads(raw)
    except Exception:
        return False

    # accept both legacy (years at root) and envelope {"name":..., "events":{...}}
    if isinstance(data, dict) and "name" in data:
        return False  # already has name

    stem = p.stem
    name = KNOWN.get(stem, title_from_stem(stem))

    # Wrap legacy documents without changing events
    if isinstance(data, dict) and "events" not in data:
        wrapped = {"name": name, "events": data}
    else:
        # unexpected shape, just stamp a name
        wrapped = {"name": name, "events": data.get("events", {}) if isinstance(data, dict) else {}}

    p.write_text(json.dumps(wrapped, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] Added name '{name}' to {p.name}")
    return True

def main():
    changed = 0
    for p in sorted(SCEN_DIR.glob("*.json")):
      changed += 1 if migrate_one(p) else 0
    print(f"[DONE] Updated {changed} file(s).")

if __name__ == "__main__":
    main()
