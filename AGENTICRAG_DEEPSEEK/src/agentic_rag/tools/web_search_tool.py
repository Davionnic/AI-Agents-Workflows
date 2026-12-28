from typing import Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from duckduckgo_search import DDGS


class WebSearchToolInput(BaseModel):
    query: str = Field(..., description="Search query for the web.")


class WebSearchTool(BaseTool):
    name: str = "WebSearchTool"
    description: str = (
        "Search the web for information. "
        "Use this when the document search tool cannot answer the query."
    )
    args_schema: Type[BaseModel] = WebSearchToolInput

    def _run(self, query: str) -> str:
        cleaned = query.strip() if isinstance(query, str) else ""
        if not cleaned:
            return "Search query must not be blank."
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(cleaned, max_results=5))
        except Exception as e:
            return f"Web search failed: {e}"

        if not results:
            return "No web results found."

        blocks = []
        for item in results:
            if not isinstance(item, dict):
                continue
            title = item.get("title", "")
            href = item.get("href", "")
            body = item.get("body", "")
            blocks.append(f"{len(blocks) + 1}. {title}\n{href}\n{body}")

        if not blocks:
            return "No web results found."

        return "\n____\n".join(blocks)
