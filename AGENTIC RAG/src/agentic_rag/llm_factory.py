import os
from typing import Optional

from crewai import LLM


def _env_or_default(name: str, default: str) -> str:
    value = (os.getenv(name) or "").strip()
    return value or default


def create_llm(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
) -> LLM:
    """Create a CrewAI LLM instance for the configured provider ('openai' or 'ollama')."""
    selected = ((provider or "").strip() or _env_or_default("LLM_PROVIDER", "openai")).lower()

    if selected == "ollama":
        ollama_model = (model or "").strip() or _env_or_default("OLLAMA_MODEL", "llama3.2")
        ollama_base = (base_url or "").strip() or _env_or_default(
            "OLLAMA_BASE_URL", "http://localhost:11434"
        )
        return LLM(model=f"ollama/{ollama_model}", base_url=ollama_base)

    if selected == "openai":
        openai_model = (model or "").strip() or _env_or_default("OPENAI_MODEL", "gpt-4o-mini")
        return LLM(model=openai_model)

    raise ValueError(f"Unsupported LLM provider: {selected!r}. Use 'openai' or 'ollama'.")
