# helpers_chat_context.py
from pathlib import Path
import json
import re

def write_chat_context(current_prefix: str | None, 
                      current_scenario: str | None = None,
                      scenario_type: str | None = None,
                      preferred_files: list[str] | None = None):
    """
    Write a context file used by rag.py to bias answers toward the currently selected simulation.
    """
    ctx_dir = Path(".rag")
    ctx_dir.mkdir(parents=True, exist_ok=True)
    
    # Validate that preferred files exist
    valid_preferred_files = []
    if preferred_files:
        for file_path in preferred_files:
            if Path(file_path).exists():
                valid_preferred_files.append(file_path)
            else:
                print(f"Warning: Preferred file does not exist: {file_path}")
    
    payload = {
        "current_prefix": current_prefix or "",
        "current_scenario": current_scenario or "",
        "scenario_type": scenario_type or "",
        "preferred_files": valid_preferred_files
    }
    
    (ctx_dir / "current_context.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    print(f"Context updated: {payload}")

def detect_scenario_from_prefix(prefix: str) -> tuple[str, str]:
    """
    Automatically detect scenario name and type from prefix
    """
    if not prefix:
        return "", ""
    
    prefix_lower = prefix.lower()
    
    # Map prefixes to scenario types
    if "branch competition" in prefix_lower and "macro" in prefix_lower:
        return "Branch Competition & 2028 Macro", "competitor_branch_macro"
    elif "branch competition" in prefix_lower:
        return "Branch Competition", "competitor_branch"
    elif "inflation shock" in prefix_lower:
        return "Inflation Shock", "inflation_shock"
    elif "price war" in prefix_lower:
        return "Price War", "price_war"
    elif "baseline" in prefix_lower or "no event" in prefix_lower:
        return "Baseline (No Events)", "baseline"
    
    # Fallback: extract from prefix
    scenario_name = prefix.replace(" - ", "").strip()
    if "macro" in prefix_lower:
        return scenario_name, "macroeconomic"
    elif "inflation" in prefix_lower:
        return scenario_name, "inflation_shock"
    elif "price" in prefix_lower:
        return scenario_name, "price_war"
    elif "competitor" in prefix_lower or "branch" in prefix_lower:
        return scenario_name, "competitor_branch"
    
    return scenario_name, "unknown"