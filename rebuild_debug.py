# rebuild_debug.py
from index_data import _scan_files, main
from pathlib import Path

def debug_file_scanning():
    """Debug the file scanning process"""
    print("🔍 DEBUG: File scanning process")
    print("=" * 60)
    
    files = _scan_files()
    
    print(f"\n📊 Found {len(files)} total files:")
    
    # Group by scenario
    scenarios = {
        "baseline": [],
        "inflation_shock": [], 
        "branch_competition": [],
        "price_war": [],
        "other": []
    }
    
    for f in files:
        path_str = str(f).lower()
        if "baseline" in path_str:
            scenarios["baseline"].append(f)
        elif "inflation" in path_str or "shock" in path_str:
            scenarios["inflation_shock"].append(f) 
        elif "branch" in path_str or "competition" in path_str:
            scenarios["branch_competition"].append(f)
        elif "price" in path_str or "war" in path_str:
            scenarios["price_war"].append(f)
        else:
            scenarios["other"].append(f)
    
    for scenario, files in scenarios.items():
        print(f"\n{scenario.upper()} files ({len(files)}):")
        for f in files[:10]:  # Show first 10
            print(f"  📁 {f}")
        if len(files) > 10:
            print(f"  ... and {len(files) - 10} more")
    
    return files

if __name__ == "__main__":
    print("Running debug file scanning...")
    debug_file_scanning()
    
    print("\n" + "=" * 60)
    print("Now rebuilding index...")
    print("=" * 60)
    
    main()