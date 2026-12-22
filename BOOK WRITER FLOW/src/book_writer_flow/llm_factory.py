import os

from crewai import LLM


def create_llm() -> LLM:
    provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
    if provider == "openai":
        return LLM(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    if provider == "ollama":
        return LLM(
            model=f"ollama/{os.getenv('OLLAMA_MODEL', 'gemma3:4b')}",
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        )
    raise ValueError(f"Unsupported LLM provider: {provider!r}. Use 'openai' or 'ollama'.")