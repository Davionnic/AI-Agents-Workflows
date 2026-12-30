import os
from urllib.parse import quote

import requests
from crewai.tools import BaseTool
from pydantic import Field


class BrightDataWebSearchTool(BaseTool):
    name: str = "Bright Data web search"
    description: str = "Search the web for current, factual information about a topic."
    timeout: int = Field(default=30, exclude=True)

    def _run(self, query: str) -> str:
        cleaned_query = query.strip() if isinstance(query, str) else ""
        if not cleaned_query:
            return "Search query must not be blank."
        username = (os.getenv("BRIGHTDATA_USERNAME") or "").strip()
        password = (os.getenv("BRIGHTDATA_PASSWORD") or "").strip()
        if not username or not password:
            return "No live search credentials are configured. Use the model's existing knowledge."

        host = (os.getenv("BRIGHTDATA_PROXY_HOST") or "").strip() or "brd.superproxy.io"
        port = (os.getenv("BRIGHTDATA_PROXY_PORT") or "").strip() or "33335"
        if not (port.isascii() and port.isdigit()) or not (1 <= int(port) <= 65535):
            return f"Invalid Bright Data proxy port: {port!r}"
        safe_user = quote(username, safe="")
        safe_pass = quote(password, safe="")
        proxy = f"http://{safe_user}:{safe_pass}@{host}:{port}"
        try:
            response = requests.get(
                "https://www.google.com/search",
                params={"q": cleaned_query},
                proxies={"http": proxy, "https": proxy},
                headers={"User-Agent": "book-writer-flow/0.1"},
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            msg = str(exc)
            for secret in (f"{safe_user}:{safe_pass}", username, password, safe_user, safe_pass):
                if secret:
                    msg = msg.replace(secret, "***")
            return f"Web search failed: {msg}"
        return response.text[:12000]