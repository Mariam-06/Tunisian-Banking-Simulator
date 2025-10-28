# rag.py — robust scenario-aware RAG with safe fallbacks
from __future__ import annotations

import os, re, json
from pathlib import Path
from typing import List, Tuple

import numpy as np
import faiss
import requests

# ----------------- Config -----------------
OLLAMA_URL  = os.getenv("OLLAMA_URL", "http://localhost:11434")
GEN_MODEL   = os.getenv("GEN_MODEL",  "llama3.1:latest")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text:latest")

INDEX_DIR  = Path(".rag")
FAISS_FILE = INDEX_DIR / "index.faiss"
META_FILE  = INDEX_DIR / "meta.jsonl"
CTX_FILE   = INDEX_DIR / "current_context.json"

TOP_K = int(os.getenv("RAG_TOP_K", "12"))  # retrieve this many first
CTX_K = int(os.getenv("RAG_CTX_K", "6"))   # feed this many into the LLM

# Scenario → substrings that should appear in file paths
SCENARIO_MAPPINGS = {
    "baseline": ["baseline (no events)", "baseline", "all_sim_results", "all_run_meta"],
    "branch_competition_macro": [
        "branch competition & 2028 macro",
        "branch competition",
        "branch_competition"
    ],
    "inflation_shock": ["inflation shock", "inflation_shock", "inflation-shock", "inflation - shock"],
    "price_war": ["price war", "price_war", "price-war", "price - war"],
}

# ----------------- Context management -----------------
def set_current_scenario(scenario_key: str) -> dict:
    """
    Persist current scenario in NEW format, plus a legacy block for older readers.
    """
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    if scenario_key not in SCENARIO_MAPPINGS:
        raise ValueError(f"Unknown scenario '{scenario_key}'")

    # legacy for compatibility (used by some UI bits)
    legacy = {
        "current_prefix": {
            "baseline": "Baseline (No Events) - ",
            "branch_competition_macro": "Branch Competition & 2028 Macro - ",
            "inflation_shock": "Inflation Shock - ",
            "price_war": "Price War - ",
        }[scenario_key],
        "preferred_files": []
    }

    ctx = {
        "current_scenario": scenario_key,
        "scenario_prefixes": SCENARIO_MAPPINGS[scenario_key],
        "legacy_context": legacy
    }
    CTX_FILE.write_text(json.dumps(ctx, indent=2), encoding="utf-8")
    return ctx


def get_current_context() -> dict:
    """
    Read context; if only the old format is present, infer the new keys.
    """
    if not CTX_FILE.exists():
        return {"current_scenario": "baseline", "scenario_prefixes": SCENARIO_MAPPINGS["baseline"]}

    try:
        data = json.loads(CTX_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"current_scenario": "baseline", "scenario_prefixes": SCENARIO_MAPPINGS["baseline"]}

    # Old format compatibility
    if "current_prefix" in data and "current_scenario" not in data:
        p = data.get("current_prefix", "").lower()
        if "branch competition" in p and "macro" in p:
            return {"current_scenario": "branch_competition_macro",
                    "scenario_prefixes": SCENARIO_MAPPINGS["branch_competition_macro"],
                    "legacy_context": data}
        if "inflation shock" in p:
            return {"current_scenario": "inflation_shock",
                    "scenario_prefixes": SCENARIO_MAPPINGS["inflation_shock"],
                    "legacy_context": data}
        if "price war" in p:
            return {"current_scenario": "price_war",
                    "scenario_prefixes": SCENARIO_MAPPINGS["price_war"],
                    "legacy_context": data}
        return {"current_scenario": "baseline",
                "scenario_prefixes": SCENARIO_MAPPINGS["baseline"],
                "legacy_context": data}

    return data

# ----------------- Embedding / search -----------------
def _embed(text: str) -> np.ndarray:
    r = requests.post(f"{OLLAMA_URL}/api/embeddings",
                      json={"model": EMBED_MODEL, "input": text}, timeout=60)
    js = r.json()
    if "embedding" in js:
        vec = js["embedding"]
    elif "embeddings" in js and isinstance(js["embeddings"], list) and js["embeddings"]:
        vec = js["embeddings"][0]
    else:
        raise RuntimeError(f"Unexpected embeddings payload: {js}")
    arr = np.asarray(vec, dtype=np.float32).reshape(1, -1)
    faiss.normalize_L2(arr)
    return arr[0]


def _load_meta() -> List[dict]:
    if not META_FILE.exists():
        return []
    out = []
    with META_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def _search(qvec: np.ndarray, k: int) -> List[Tuple[int, float]]:
    if not FAISS_FILE.exists():
        return []
    idx = faiss.read_index(str(FAISS_FILE))
    q = qvec.reshape(1, -1).astype(np.float32)
    faiss.normalize_L2(q)
    D, I = idx.search(q, k)
    return list(zip(I[0], D[0]))

# ----------------- Ranking & filtering -----------------
def _scenario_specific_reranking(ranked: List[Tuple[int, float]],
                                 metas: List[dict],
                                 question: str,
                                 ctx: dict) -> List[Tuple[int, float]]:
    """
    Boost files whose paths contain the active scenario prefixes; lightly reward lexical overlap.
    """
    if not ranked:
        return ranked

    prefixes = [p.lower() for p in ctx.get("scenario_prefixes", [])]
    adjusted: List[Tuple[int, float]] = []
    q_terms = set(re.findall(r"\w+", question.lower()))

    for i, score in ranked:
        if not (0 <= i < len(metas)):
            continue
        path = metas[i].get("path", "").lower()
        text = metas[i].get("text", "").lower()
        new = float(score)

        if any(pref in path for pref in prefixes):
            new += 4.0  # strong boost if the file looks scenario-specific

        # lexical overlap (very small)
        matches = len(q_terms & set(re.findall(r"\w+", text)))
        new += matches * 0.05

        adjusted.append((i, new))

    adjusted.sort(key=lambda t: t[1], reverse=True)
    return adjusted


def _nuclear_scenario_filter(ranked: List[Tuple[int, float]],
                             metas: List[dict],
                             ctx: dict) -> List[Tuple[int, float]]:
    """
    Remove Baseline/ALL files in non-baseline scenarios, keep scenario/all-neutral.
    """
    scen = ctx.get("current_scenario", "")
    if not ranked or scen in ("", "baseline"):
        return ranked

    out: List[Tuple[int, float]] = []
    for i, s in ranked:
        if not (0 <= i < len(metas)):
            continue
        p = metas[i].get("path", "").lower()

        is_baselineish = any(t in p for t in ["baseline", "all_sim_results", "all_run_meta"])
        if is_baselineish:
            continue  # drop
        out.append((i, s))  # keep scenario or neutral

    return out


def _emergency_fallback(ranked: List[Tuple[int, float]],
                        metas: List[dict],
                        ctx: dict) -> List[Tuple[int, float]]:
    """
    If nothing survived filtering, prefer any files whose path contains a target prefix.
    If still nothing, return the original ranked list unchanged.
    """
    prefixes = [p.lower() for p in ctx.get("scenario_prefixes", [])]
    if not prefixes:
        return ranked
    candidates = []
    for i, s in ranked:
        if 0 <= i < len(metas):
            p = metas[i].get("path", "").lower()
            if any(pref in p for pref in prefixes):
                candidates.append((i, s + 2.0))
    return candidates or ranked


def _find_indices_for_prefixes(metas: List[dict], prefixes: List[str]) -> List[int]:
    """
    Scan the entire meta list (not just the initial hits) for files that match the scenario.
    """
    pref = [p.lower() for p in prefixes]
    hits = []
    for i, m in enumerate(metas):
        p = m.get("path", "").lower()
        if any(pp in p for pp in pref):
            hits.append(i)
    return hits


def _gather_context_chunks(ranked: List[Tuple[int, float]], metas: List[dict], k: int) -> List[dict]:
    return [metas[i] for i, _ in ranked[:k] if 0 <= i < len(metas)]


def _generate(system: str, prompt: str) -> str:
    r = requests.post(f"{OLLAMA_URL}/api/generate",
                      json={"model": GEN_MODEL, "system": system, "prompt": prompt, "stream": False},
                      timeout=600)
    r.raise_for_status()
    return r.json().get("response", "").strip()

# ----------------- Public API -----------------
def chat(question: str) -> str:
    if not question.strip():
        return "Please ask a question about the banking simulation data."

    try:
        qvec   = _embed(question)
        metas  = _load_meta()
        if not metas:
            return "No data has been indexed yet. Click “Rebuild Index” in the sidebar first."

        ctx    = get_current_context()
        scen   = ctx.get("current_scenario", "baseline")

        # 1) Initial search
        base_hits = _search(qvec, TOP_K * 2)

        # 2) Scenario-aware filtering then reranking
        ranked = _nuclear_scenario_filter(base_hits, metas, ctx)
        if not ranked:
            ranked = _emergency_fallback(base_hits, metas, ctx)

        ranked = _scenario_specific_reranking(ranked, metas, question, ctx)

        # 3) Hard guard: ban baseline/ALL in non-baseline scenarios
        used_baseline_last_resort = False
        if scen != "baseline":
            def _ok(i: int) -> bool:
                p = metas[i].get("path", "").lower()
                return not any(t in p for t in ["baseline", "all_sim_results", "all_run_meta"])
            ranked = [(i, s) for (i, s) in ranked if _ok(i)]

        # 4) Second-chance recovery:
        # If the guard left nothing, scan ALL metas for scenario files.
        if not ranked and scen != "baseline":
            idxs = _find_indices_for_prefixes(metas, ctx.get("scenario_prefixes", []))
            if idxs:
                ranked = [(i, 0.0) for i in idxs]

        # 5) Absolute last resort: allow original hits (may include ALL/baseline),
        # but tell the model to warn the user explicitly.
        if not ranked:
            ranked = [(i, s) for (i, s) in base_hits if 0 <= i < len(metas)]
            used_baseline_last_resort = True

        # 6) Build the context
        ctx_docs = _gather_context_chunks(ranked, metas, CTX_K)
        if not ctx_docs:
            return "I couldn't find relevant data. Click “Rebuild Index” and try again."

        context_blob = ""
        used_files = []
        for doc in ctx_docs:
            fn = Path(doc.get("path", "unknown")).name
            context_blob += f"- {fn}: {doc.get('text','').strip()}\n"
            if fn not in used_files:
                used_files.append(fn)

        # 7) Compose the prompt
        warn = ""
        if used_baseline_last_resort and scen != "baseline":
            warn = (
                "IMPORTANT: Scenario-specific files were not found in the index. "
                "The snippets below may include baseline or ALL_* aggregates. "
                "If numbers appear inconsistent with the active scenario, state that limitation."
            )

        system_msg = (
            f"You are an analyst answering questions about a banking simulation.\n"
            f"ACTIVE SCENARIO: {scen.upper()}\n"
            "RULES:\n"
            "1) Use ONLY the provided context bullet points.\n"
            "2) Be precise with numbers and years; do not invent data.\n"
            "3) Structure the answer as: Executive Summary → Key Metrics → Analysis → Recommendations.\n"
            "4) Cite the specific file names in a 'Sources' line.\n"
            "5) If the context appears to be baseline/ALL data while scenario is non-baseline, "
            "clearly warn about the limitation and avoid scenario-specific claims not supported by the context.\n"
            + (f"6) {warn}\n" if warn else "")
        )

        user_msg = (
            f"QUESTION: {question}\n\n"
            "CONTEXT BULLETS (each line begins with the file name):\n"
            f"{context_blob}\n"
            "Answer strictly from these bullets."
        )

        answer = _generate(system_msg, user_msg)

        if used_files:
            answer += "\n\nSources: " + ", ".join(used_files)
        return answer

    except Exception as e:
        return f"An error occurred while processing your question: {e}"

# ----------------- Convenience switches -----------------
def switch_to_baseline():               return set_current_scenario("baseline")
def switch_to_branch_competition():     return set_current_scenario("branch_competition_macro")
def switch_to_inflation_shock():        return set_current_scenario("inflation_shock")
def switch_to_price_war():              return set_current_scenario("price_war")

def get_available_scenarios() -> dict:
    return {
        "baseline": "Baseline (No Events)",
        "branch_competition_macro": "Branch Competition & 2028 Macro",
        "inflation_shock": "Inflation Shock",
        "price_war": "Price War",
    }

def diagnose_current_setup() -> dict:
    ctx   = get_current_context()
    metas = _load_meta()
    counts = {}
    for scen, prefs in SCENARIO_MAPPINGS.items():
        prefs = [p.lower() for p in prefs]
        counts[scen] = sum(1 for m in metas if any(p in m.get("path","").lower() for p in prefs))
    return {
        "current_context": ctx,
        "indexed_files_per_scenario": counts,
        "total_indexed_files": len(metas),
    }
