# pages/06_Chat_Analyst.py
from __future__ import annotations
import json
from pathlib import Path
import streamlit as st
from helpers_chat_context import write_chat_context
import rag  # local RAG backend

# === NEW: scenario switching imports ===
from rag import (
    switch_to_baseline, 
    switch_to_branch_competition, 
    switch_to_inflation_shock, 
    switch_to_price_war,
    diagnose_current_setup
)

st.set_page_config(
    page_title="Chat Analyst – Banking Simulation Copilot",
    page_icon="💬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---- Brand palette ----
BRAND_PRIMARY = "#0A6B5B"
BRAND_DARK    = "#181818"
CARD_BG       = "#ffffff"

# ---- Enhanced CSS ----
st.markdown(f"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
  .stApp {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
  }}
  .main-header {{
    background: linear-gradient(135deg, {BRAND_DARK} 0%, #2d2d2d 40%, {BRAND_PRIMARY} 100%);
    color: #fff;
    border-radius: 20px;
    padding: 28px 24px;
    margin-bottom: 18px;
    box-shadow: 0 20px 40px rgba(0,0,0,0.12), 0 8px 16px rgba(0,0,0,0.08);
    position: relative;
    overflow: hidden;
  }}
  .main-header::before {{
    content: '';
    position: absolute;
    top: 0; right: 0;
    width: 200px; height: 200px;
    background: radial-gradient(circle, rgba(255,255,255,0.12) 0%, transparent 70%);
    border-radius: 50%;
    transform: translate(50%, -50%);
  }}
  .main-header h1 {{
    font-size: 28px; margin: 0 0 6px 0; font-weight: 800; letter-spacing: -0.3px;
  }}
  .main-header p {{
    opacity: 0.95; margin: 0; font-size: 14px; font-weight: 400;
  }}
  .ctx-pill {{
    display: inline-flex; align-items: center;
    background: rgba(255,255,255,0.12); color: #353535;
    border: 1px solid rgba(255,255,255,0.2);
    padding: 6px 12px; border-radius: 10px; font-size: 12px; font-weight: 500;
    margin-top: 10px; margin-right: 6px; backdrop-filter: blur(8px);
  }}
  .card {{
    background: {CARD_BG}; border: 1px solid #e2e8f0; border-radius: 14px;
    padding: 16px; box-shadow: 0 4px 12px rgba(0,0,0,0.05);
  }}
  .sidebar-card {{
    background: {CARD_BG}; border: 1px solid #e2e8f0; border-radius: 12px;
    padding: 14px; margin-bottom: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.04);
  }}
  .section-header {{
    font-size: 16px; font-weight: 700; color: #1e293b; margin: 12px 0 8px 0; display:flex; gap:8px; align-items:center;
  }}
  .tip-box {{
    background: linear-gradient(135deg, #fef3c7 0%, #fde68a 100%);
    border: 1px solid #f59e0b; color: #92400e;
    padding: 14px 16px; border-radius: 12px; margin-top: 16px; position: relative; overflow: hidden;
  }}
  .tip-box::before {{ content: '💡'; position: absolute; top: 12px; right: 14px; opacity: .7; }}
  .stChatMessage {{ padding: 14px !important; border-radius: 12px !important; margin-bottom: 10px !important; }}
  .stSidebar > div:first-child {{ background: linear-gradient(180deg, #f8fafc 0%, #f1f5f9 100%); border-right: 1px solid #e2e8f0; }}
  .stChatInputContainer {{
    position: sticky;
    bottom: 0;
    background: white;
    padding: 1rem;
    border-top: 1px solid #e2e8f0;
    z-index: 100;
  }}
</style>
""", unsafe_allow_html=True)

# ---- Context helpers ----
CTX_FILE = Path(".rag/current_context.json")

def _read_chat_context() -> dict:
    if CTX_FILE.exists():
        try:
            context = json.loads(CTX_FILE.read_text(encoding="utf-8"))
            
            # Handle new format that contains legacy_context
            if "legacy_context" in context:
                return context["legacy_context"]
            
            # Handle old format directly
            return context
            
        except Exception:
            return {}
    return {}

def _write_chat_context(current_prefix: str | None, 
                       current_scenario: str | None = None,
                       scenario_type: str | None = None,
                       preferred_files: list[str] | None = None):
    ctx_dir = CTX_FILE.parent
    ctx_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "current_prefix": current_prefix or "",
        "current_scenario": current_scenario or "",
        "scenario_type": scenario_type or "",
        "preferred_files": preferred_files or []
    }
    CTX_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")

# === Scenario switching helpers ===
def on_scenario_selected(scenario_name: str):
    """Properly handle scenario switching with the new RAG system"""
    scenario_name_lower = scenario_name.lower()
    
    if "baseline" in scenario_name_lower:
        rag.switch_to_baseline()
        # Also update the traditional context for compatibility
        write_chat_context(
            current_prefix="Baseline (No Events) - ",
            current_scenario="Baseline (No Events)",
            scenario_type="baseline",
            preferred_files=["ALL_sim_results.csv", "ALL_run_meta.json"]
        )
        
    elif "branch competition" in scenario_name_lower and "macro" in scenario_name_lower:
        rag.switch_to_branch_competition()
        write_chat_context(
            current_prefix="Branch Competition & 2028 Macro - ",
            current_scenario="Branch Competition & 2028 Macro",
            scenario_type="competitor_branch_macro",
            preferred_files=[
                "Branch Competition & 2028 Macro - sim_results_multi.csv",
                "scenarios/scenarios.json"
            ]
        )
        
    elif "inflation" in scenario_name_lower:
        rag.switch_to_inflation_shock()
        write_chat_context(
            current_prefix="Inflation Shock - ",
            current_scenario="Inflation Shock",
            scenario_type="inflation_shock",
            preferred_files=[
                "Inflation Shock - sim_results_multi.csv",
                "scenarios/scenarios_inflation_shock.json"
            ]
        )
        
    elif "price war" in scenario_name_lower:
        rag.switch_to_price_war()
        write_chat_context(
            current_prefix="Price War - ",
            current_scenario="Price War",
            scenario_type="price_war",
            preferred_files=[
                "Price War - sim_results_multi.csv",
                "scenarios/scenarios_price_war.json"
            ]
        )
        
    else:
        st.warning(f"Unknown scenario '{scenario_name}', defaulting to baseline")
        rag.switch_to_baseline()
        write_chat_context("", "", "", [])

def debug_chatbot_context():
    """Debug both old and new context systems"""
    # Get diagnosis from new RAG system
    diagnosis = rag.diagnose_current_setup()
    
    # Get old context for comparison
    old_ctx = _read_chat_context()
    
    st.markdown("### 🐞 Chatbot Context Debug")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**New RAG System Context**")
        st.json(diagnosis)
    
    with col2:
        st.markdown("**Old Context System**")
        st.json(old_ctx)
    
    # Check for consistency
    new_scenario = diagnosis.get("current_context", {}).get("current_scenario", "")
    old_scenario = old_ctx.get("current_scenario", "")
    
    if new_scenario and old_scenario and new_scenario != old_scenario:
        st.warning("⚠️ Context mismatch between old and new systems!")
        if st.button("🔄 Sync Contexts", use_container_width=True):
            # Sync the contexts
            if new_scenario == "baseline":
                on_scenario_selected("Baseline (No Events)")
            elif new_scenario == "branch_competition_macro":
                on_scenario_selected("Branch Competition & 2028 Macro")
            elif new_scenario == "inflation_shock":
                on_scenario_selected("Inflation Shock")
            elif new_scenario == "price_war":
                on_scenario_selected("Price War")
            st.rerun()
    
    return diagnosis, old_ctx

# ---- Header ----
ctx = _read_chat_context()
st.markdown("""
<div class="main-header">
  <h1>💬 Chat Analyst</h1>
  <p>Ask about your current simulation's KPIs, drivers, and next-year actions.</p>
</div>
""", unsafe_allow_html=True)

# ---- Sidebar ----
with st.sidebar:
    st.markdown('<div class="section-header">📌 Current Context</div>', unsafe_allow_html=True)

    # Get context from both systems
    rag_ctx = rag.get_current_context()
    old_ctx = _read_chat_context()

    # Display the active scenario
    current_scenario = rag_ctx.get("current_scenario", "unknown")
    scenario_display = {
        "baseline": "Baseline (No Events)",
        "branch_competition_macro": "Branch Competition & 2028 Macro", 
        "inflation_shock": "Inflation Shock",
        "price_war": "Price War"
    }.get(current_scenario, "Unknown")

    st.markdown(f"""
    <div class="sidebar-card">
    <strong style="color:#353535;">Active Scenario:</strong><br>
    <span class="ctx-pill">{scenario_display}</span>
    </div>
    """, unsafe_allow_html=True)

    # Show target prefixes if available
    target_prefixes = rag_ctx.get("scenario_prefixes", [])
    if target_prefixes:
        st.markdown(f"""
        <div class="sidebar-card">
        <strong style="color:#353535;">Targeting Files:</strong><br>
        {', '.join([f'<span class="ctx-pill">{p}</span>' for p in target_prefixes[:3]])}
        {f'<br>+ {len(target_prefixes) - 3} more...' if len(target_prefixes) > 3 else ''}
        </div>
        """, unsafe_allow_html=True)


    st.markdown("---")
    st.markdown('<div class="section-header">🔒 Privacy & Data Controls</div>', unsafe_allow_html=True)

    rag_dir = Path(".rag")
    faiss_path = rag_dir / "index.faiss"
    meta_path  = rag_dir / "meta.jsonl"
    ctx_path   = rag_dir / "current_context.json"

    col_clear_1, col_clear_2 = st.columns(2)
    with col_clear_1:
        if st.button("🧹 Clear Index", use_container_width=True):
            removed = []
            for p in (faiss_path, meta_path):
                try:
                    if p.exists():
                        p.unlink()
                        removed.append(p.name)
                except Exception as e:
                    st.error(f"Failed to remove {p.name}: {e}")
            if removed:
                st.success(f"Removed: {', '.join(removed)}")
            else:
                st.info("No index files found to remove.")

    with col_clear_2:
        if st.button("♻️ Reset Context", use_container_width=True):
            try:
                if ctx_path.exists():
                    ctx_path.unlink()
                    st.success("Chat context reset.")
                else:
                    st.info("No context file to reset.")
            except Exception as e:
                st.error(f"Failed to reset context: {e}")
    # Scenario dropdown (replacing manual inputs)
    st.markdown("---")
    st.subheader("🎯 Scenario Controls")
    selected = st.selectbox(
        "Switch Scenario",
        ["Baseline (No Events)", "Branch Competition & 2028 Macro", "Inflation Shock", "Price War"]
    )
    if st.button("⚡ Apply Scenario", use_container_width=True):
        on_scenario_selected(selected)
        st.success(f"Chatbot switched to: {selected}")
        st.rerun()

    if st.button("🐞 Debug Context", use_container_width=True):
        debug_chatbot_context()

    st.markdown("---")
if st.button("🔄 Force Context Sync", use_container_width=True, help="Ensure both context systems are in sync"):
    # Force sync based on new RAG system
    rag_ctx = rag.get_current_context()
    current_scenario = rag_ctx.get("current_scenario", "")
    
    if current_scenario == "baseline":
        write_chat_context(
            current_prefix="Baseline (No Events) - ",
            current_scenario="Baseline (No Events)",
            scenario_type="baseline",
            preferred_files=["ALL_sim_results.csv", "ALL_run_meta.json"]
        )
    elif current_scenario == "branch_competition_macro":
        write_chat_context(
            current_prefix="Branch Competition & 2028 Macro - ",
            current_scenario="Branch Competition & 2028 Macro",
            scenario_type="competitor_branch_macro",
            preferred_files=[
                "Branch Competition & 2028 Macro - sim_results_multi.csv",
                "scenarios/scenarios.json"
            ]
        )
    elif current_scenario == "inflation_shock":
        write_chat_context(
            current_prefix="Inflation Shock - ",
            current_scenario="Inflation Shock",
            scenario_type="inflation_shock",
            preferred_files=[
                "Inflation Shock - sim_results_multi.csv",
                "scenarios/scenarios_inflation_shock.json"
            ]
        )
    elif current_scenario == "price_war":
        write_chat_context(
            current_prefix="Price War - ",
            current_scenario="Price War",
            scenario_type="price_war",
            preferred_files=[
                "Price War - sim_results_multi.csv",
                "scenarios/scenarios_price_war.json"
            ]
        )
    
    st.success("Contexts synced!")
    st.rerun()

    st.markdown("---")
    if Path(".rag/index.faiss").exists():
        st.success("Index: ready")
    else:
        st.error("Index: missing")

    with st.expander("🔄 Knowledge Index", expanded=False):
        st.caption("Rebuild after adding/modifying data files")
        if st.button("🔄 Rebuild Index", use_container_width=True, type="primary"):
            with st.spinner("Rebuilding knowledge index..."):
                try:
                    import index_data
                    index_data.main()
                    st.success("✅ Index rebuilt")
                except Exception as e:
                    st.error(f"❌ Rebuild failed: {e}")

# ---- Quick prompts ----
st.markdown('<div class="section-header">⚡ Quick Start</div>', unsafe_allow_html=True)
st.caption("Click to prefill the chat, or type your own question below.")

qcols = st.columns(3)
if qcols[0].button("📊 Explain Current Run", use_container_width=True):
    st.session_state["prefill_text"] = "Give an executive summary for the current simulation run. Focus on retail churn trend and mobile usage trend, with years and percentages."
if qcols[1].button("🔍 Analyze Churn Drivers", use_container_width=True):
    st.session_state["prefill_text"] = "What are the likely drivers of retail churn in the current run, and what retention actions would you recommend for the next year?"
if qcols[2].button("💡 Scenario Recommendations", use_container_width=True):
    st.session_state["prefill_text"] = "Based on the current run, propose 3 scenario changes that improve churn and mobile adoption, with expected directional impact."

st.markdown("---")

# ---- Chat state ----
if "messages" not in st.session_state:
    st.session_state.messages = [{
        "role": "assistant",
        "content": (
            "👋 **Welcome to your Banking Simulation Copilot!**\n\n"
            "I can help you analyze KPIs (churn, mobile adoption, credit), compare runs, and propose banking actions. "
            "Ask about the *current run* selected in your dashboards or set it in the sidebar."
        )
    }]

if "prefill_text" not in st.session_state:
    st.session_state.prefill_text = ""

# Render history
for m in st.session_state.messages:
    with st.chat_message(m["role"], avatar="🤖" if m["role"] == "assistant" else "👤"):
        st.markdown(m["content"])

# Handle prefill from quick prompts
if st.session_state.prefill_text:
    prompt = st.session_state.prefill_text
    st.session_state.prefill_text = ""
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="👤"):
        st.markdown(prompt)

    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("🧠 Analyzing simulation context…"):
            try:
                answer = rag.chat(prompt)
            except Exception as e:
                answer = (
                    "🔧 **I hit an error while processing your request**\n\n"
                    f"`{e}`\n\n"
                    "- If you just added/renamed files, try **Rebuild Index** in the sidebar.\n"
                    "- Ensure your dashboards have written the correct current run context.\n"
                    "- You can also adjust context in the sidebar and try again."
                )
        st.markdown(answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})
    st.rerun()

# Regular chat input
prompt = st.chat_input("💭 Ask me anything about the current/last simulation…")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="👤"):
        st.markdown(prompt)
    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("🧠 Analyzing simulation context…"):
            try:
                answer = rag.chat(prompt)
            except Exception as e:
                answer = (
                    "🔧 **I hit an error while processing your request**\n\n"
                    f"`{e}`\n\n"
                    "- If you just added/renamed files, try **Rebuild Index** in the sidebar.\n"
                    "- Ensure your dashboards have written the correct current run context.\n"
                    "- You can also adjust context in the sidebar and try again."
                )
        st.markdown(answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})
    st.rerun()

# Hint box
st.markdown("""
<div class="tip-box">
  <strong>Pro tip:</strong> For precise insights, reference a segment and timeframe, e.g. 
  <em>"Compare retail churn vs mobile usage for the last 2 years in the current run."</em>
</div>
""", unsafe_allow_html=True)
