# emergency_audit.py
from pathlib import Path
import json

def audit_index():
    """Audit what's actually in the index"""
    meta_file = Path(".rag/meta.jsonl")
    if not meta_file.exists():
        print("❌ No index file found! Run index_data.py first.")
        return
    
    print("🔍 EMERGENCY INDEX AUDIT")
    print("=" * 60)
    
    all_files = set()
    inflation_files = []
    baseline_files = []
    
    with open(meta_file, 'r', encoding='utf-8') as f:
        for line in f:
            data = json.loads(line)
            path = data.get('path', '')
            all_files.add(path)
            
            if 'inflation' in path.lower() or 'shock' in path.lower():
                inflation_files.append(path)
            elif 'baseline' in path.lower():
                baseline_files.append(path)
    
    print(f"Total files in index: {len(all_files)}")
    print(f"Inflation Shock files in index: {len(inflation_files)}")
    print(f"Baseline files in index: {len(baseline_files)}")
    
    print(f"\n📋 All Inflation Shock files in index:")
    for file in inflation_files:
        print(f"  ✅ {file}")
    
    if not inflation_files:
        print("  ❌ NO INFLATION SHOCK FILES FOUND IN INDEX!")
        print("\n🤔 Why this might be happening:")
        print("1. The files weren't found during indexing")
        print("2. The files are empty or unreadable") 
        print("3. The indexing process failed for these files")
        print("4. The files have different names than expected")
    
    # Check what files should be there
    print(f"\n📋 Expected Inflation Shock files (from folder):")
    expected_files = list(Path('.').rglob('*inflation*'))
    expected_files.extend(list(Path('.').rglob('*shock*')))
    
    for f in expected_files:
        if f.is_file():
            status = "✅ INDEXED" if str(f) in all_files else "❌ MISSING FROM INDEX"
            print(f"  {status}: {f}")

def check_indexing_process():
    """Check if indexing process is working"""
    print("\n" + "=" * 60)
    print("🔧 CHECKING INDEXING PROCESS")
    print("=" * 60)
    
    # Test if the file scanning works
    from index_data import _scan_files
    files = _scan_files()
    
    inflation_count = 0
    print("Files found by scanner that contain 'inflation' or 'shock':")
    for f in files:
        if 'inflation' in str(f).lower() or 'shock' in str(f).lower():
            print(f"  📁 {f}")
            inflation_count += 1
    
    if inflation_count == 0:
        print("  ❌ SCANNER FOUND NO INFLATION SHOCK FILES!")
        print("\n🚨 IMMEDIATE ACTION NEEDED:")
        print("1. Check your GLOBS pattern in index_data.py")
        print("2. Make sure files are in the right location")
        print("3. Files might have permission issues")

if __name__ == "__main__":
    audit_index()
    check_indexing_process()