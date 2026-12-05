"""
LLM client factory.

Builds one chat model per agent with a real runtime fallback chain:
Groq (primary model) -> Groq (backup model) -> Gemini -> OpenRouter.
Only providers whose API key is configured are included.

`with_fallbacks` retries the next provider when an *invocation* fails
(rate limit, timeout, retired model), which is when failures actually happen;
constructing a client almost never fails.
"""

import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()

GROQ_KEY = os.getenv("GROQ_API_KEY")
GEMINI_KEY = os.getenv("GOOGLE_API_KEY")
OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY")

# Groq retired the Llama 3.x / Qwen3-32B models on its free tier (2026-08-16).
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_GROQ_BACKUP_MODEL = "openai/gpt-oss-20b"
RETIRED_GROQ_MODELS = {
    "llama-3.3-70b-versatile": "openai/gpt-oss-120b",
    "llama-3.1-8b-instant": "openai/gpt-oss-20b",
    "llama-3.1-70b-versatile": "openai/gpt-oss-120b",
    "llama3-70b-8192": "openai/gpt-oss-120b",
    "llama3-8b-8192": "openai/gpt-oss-20b",
    "qwen/qwen3-32b": "openai/gpt-oss-120b",
    "meta-llama/llama-4-scout-17b-16e-instruct": "openai/gpt-oss-120b",
}


def _resolve_groq_model(model_id: str | None, default: str) -> str:
    requested = (model_id or "").strip() or default
    replacement = RETIRED_GROQ_MODELS.get(requested)
    if replacement:
        print(f"Groq model '{requested}' is retired; using '{replacement}' instead.")
        return replacement
    return requested


GROQ_MODEL = _resolve_groq_model(os.getenv("GROQ_MODEL"), DEFAULT_GROQ_MODEL)
GROQ_BACKUP_MODEL = _resolve_groq_model(os.getenv("GROQ_BACKUP_MODEL"), DEFAULT_GROQ_BACKUP_MODEL)
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "google/gemma-4-31b-it:free")

TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "40"))
MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "4096"))

# Low temperatures keep answers factual; medical content should not be "creative".
AGENT_TEMPERATURES = {
    "emergency": 0.1,
    "report": 0.1,
    "research": 0.2,
    "general": 0.3,
    "lifestyle": 0.4,
}


def _groq(model: str, temperature: float):
    from langchain_groq import ChatGroq
    return ChatGroq(
        model=model,
        temperature=temperature,
        api_key=GROQ_KEY,
        max_tokens=MAX_TOKENS,
        timeout=TIMEOUT_SECONDS,
        max_retries=1,
    )


def _gemini(temperature: float):
    from langchain_google_genai import ChatGoogleGenerativeAI
    return ChatGoogleGenerativeAI(
        model=GEMINI_MODEL,
        temperature=temperature,
        google_api_key=GEMINI_KEY,
        max_output_tokens=MAX_TOKENS,
        timeout=TIMEOUT_SECONDS,
        max_retries=1,
    )


def _openrouter(temperature: float):
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(
        model=OPENROUTER_MODEL,
        temperature=temperature,
        api_key=OPENROUTER_KEY,
        base_url="https://openrouter.ai/api/v1",
        max_tokens=MAX_TOKENS,
        timeout=TIMEOUT_SECONDS,
        max_retries=1,
    )


@lru_cache(maxsize=None)
def get_llm(agent: str = "general"):
    """Return a cached chat model (with fallbacks) tuned for `agent`."""
    temperature = AGENT_TEMPERATURES.get(agent, 0.3)
    candidates = []
    if GROQ_KEY:
        candidates.append(lambda: _groq(GROQ_MODEL, temperature))
        if GROQ_BACKUP_MODEL != GROQ_MODEL:
            candidates.append(lambda: _groq(GROQ_BACKUP_MODEL, temperature))
    if GEMINI_KEY:
        candidates.append(lambda: _gemini(temperature))
    if OPENROUTER_KEY:
        candidates.append(lambda: _openrouter(temperature))

    clients = []
    for build in candidates:
        try:
            clients.append(build())
        except Exception as exc:  # missing package, bad config
            print(f"[models] could not create client: {exc}")

    if not clients:
        raise RuntimeError(
            "No LLM provider is configured. Set GROQ_API_KEY (or GOOGLE_API_KEY / OPENROUTER_API_KEY)."
        )
    primary, *backups = clients
    return primary.with_fallbacks(backups) if backups else primary
