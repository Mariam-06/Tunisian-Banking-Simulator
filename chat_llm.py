# chat_llm.py
from __future__ import annotations
import requests
import os
from typing import List, Dict, Optional

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")   

def is_alive() -> bool:
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        return r.status_code == 200
    except Exception:
        return False

def chat(messages: List[Dict[str, str]],
         model: Optional[str] = None,
         temperature: float = 0.2,
         max_tokens: Optional[int] = None) -> str:
    """
    messages: [{"role":"system"|"user"|"assistant", "content":"..."}]
    returns assistant text.
    """
    payload = {
        "model": model or DEFAULT_MODEL,
        "messages": messages,
        "temperature": temperature,
        "stream": False,
    }
    if max_tokens:
        payload["options"] = {"num_predict": max_tokens}

    r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=120)
    r.raise_for_status()
    data = r.json()
    # Newer Ollama returns {"message":{"content":"..."}, ...}
    if "message" in data and "content" in data["message"]:
        return data["message"]["content"]
    # Fallback for older formats
    if "choices" in data and data["choices"]:
        return data["choices"][0]["message"]["content"]
    return ""
