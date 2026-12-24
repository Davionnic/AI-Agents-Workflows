import os

from crewai import LLM


def _env_or_default(name: str, default: str) -> str:
    return os.getenv(name, "").strip() or default


def create_llm() -> LLM:
    provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower() or "ollama"
    if provider == "openai":
        return LLM(model=_env_or_default("OPENAI_MODEL", "gpt-4o-mini"))
    if provider == "ollama":
        return LLM(
            model=f"ollama/{_env_or_default('OLLAMA_MODEL', 'gemma3:4b')}",
            base_url=_env_or_default("OLLAMA_BASE_URL", "http://localhost:11434"),
        )
    raise ValueError(f"Unsupported LLM provider: {provider!r}. Use 'openai' or 'ollama'.")