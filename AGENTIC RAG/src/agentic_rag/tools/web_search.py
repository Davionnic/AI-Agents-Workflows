import os
from typing import Optional

from crewai_tools import FirecrawlSearchTool, SerperDevTool


def create_web_search_tool(provider: Optional[str] = None):
    """Return a web search tool based on configured provider ('firecrawl' or 'serper')."""
    env_provider = (os.getenv("WEB_SEARCH_PROVIDER") or "").strip() or "firecrawl"
    selected = ((provider or "").strip() or env_provider).lower()

    if selected == "serper":
        return SerperDevTool()
    if selected == "firecrawl":
        return FirecrawlSearchTool()

    raise ValueError(f"Unsupported web search provider: {selected!r}. Use 'firecrawl' or 'serper'.")
