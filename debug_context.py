# debug_context.py
from pathlib import Path
import json

def check_context():
    ctx_file = Path(".rag/current_context.json")
    if ctx_file.exists():
        ctx = json.loads(ctx_file.read_text())
        print("=== CURRENT CONTEXT ===")
        print(f"Prefix: '{ctx.get('current_prefix', 'None')}'")
        print(f"Scenario: '{ctx.get('current_scenario', 'None')}'")
        print(f"Scenario Type: '{ctx.get('scenario_type', 'None')}'")
        print(f"Preferred Files: {ctx.get('preferred_files', [])}")
        
        # Check if preferred files exist
        print("\n=== PREFERRED FILES VALIDATION ===")
        for file_path in ctx.get('preferred_files', []):
            exists = Path(file_path).exists()
            status = "✅ EXISTS" if exists else "❌ MISSING"
            print(f"{status}: {file_path}")
    else:
        print("❌ No context file found at .rag/current_context.json")
    
    # Check what files are indexed
    meta_file = Path(".rag/meta.jsonl")
    if meta_file.exists():
        files = set()
        scenario_files = []
        with open(meta_file, 'r') as f:
            for line in f:
                data = json.loads(line)
                path = data['path']
                files.add(path)
                if "scenario" in path.lower():
                    scenario_files.append(path)
        
        print(f"\n=== INDEXED FILES ({len(files)}) ===")
        for f in sorted(files):
            print(f"  {f}")
        
        print(f"\n=== SCENARIO FILES ({len(scenario_files)}) ===")
        for f in sorted(scenario_files):
            print(f"  {f}")
            
        # Check for Branch Competition files specifically
        print(f"\n=== BRANCH COMPETITION FILES ===")
        branch_files = [f for f in files if "branch competition" in f.lower()]
        for f in sorted(branch_files):
            print(f"  {f}")
    else:
        print("❌ No meta file found at .rag/meta.jsonl")

def fix_context():
    """Fix the context with proper values"""
    ctx_file = Path(".rag/current_context.json")
    if ctx_file.exists():
        ctx = json.loads(ctx_file.read_text())
        
        # Update missing values
        if ctx.get('current_scenario') == 'None' or not ctx.get('current_scenario'):
            ctx['current_scenario'] = 'Branch Competition & 2028 Macro'
        if ctx.get('scenario_type') == 'None' or not ctx.get('scenario_type'):
            ctx['scenario_type'] = 'competitor_branch_macro'
        
        # Remove duplicate preferred files
        if 'preferred_files' in ctx:
            ctx['preferred_files'] = list(set(ctx['preferred_files']))
            
        # Write back fixed context
        ctx_file.write_text(json.dumps(ctx, indent=2), encoding="utf-8")
        print("✅ Context fixed automatically!")
        print(f"New scenario: {ctx['current_scenario']}")
        print(f"New scenario type: {ctx['scenario_type']}")

if __name__ == "__main__":
    check_context()
    print("\n" + "="*50)
    fix_context()
    print("="*50)
    print("\nAfter fix:")
    check_context()