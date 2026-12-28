import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

TOOL_PATH = (
    Path(__file__).resolve().parent.parent
    / "src"
    / "agentic_rag"
    / "tools"
    / "web_search_tool.py"
)


def _load_web_search_module(ddgs_cls):
    fake_crewai_tools = types.ModuleType("crewai.tools")

    class _BaseTool:
        pass

    fake_crewai_tools.BaseTool = _BaseTool
    fake_crewai = types.ModuleType("crewai")
    fake_crewai.tools = fake_crewai_tools
    fake_ddgs = types.ModuleType("duckduckgo_search")
    fake_ddgs.DDGS = ddgs_cls
    fake_pydantic = types.ModuleType("pydantic")
    fake_pydantic.BaseModel = object
    fake_pydantic.Field = lambda *a, **kw: None

    modules = {
        "crewai": fake_crewai,
        "crewai.tools": fake_crewai_tools,
        "duckduckgo_search": fake_ddgs,
        "pydantic": fake_pydantic,
    }
    with mock.patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location("deepseek_web_search_test", TOOL_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class DeepSeekWebSearchToolTests(unittest.TestCase):
    def test_run_rejects_blank_or_non_string_queries_and_skips_non_dict_results(self):
        ddgs_cls = mock.MagicMock()
        mod = _load_web_search_module(ddgs_cls)
        tool = object.__new__(mod.WebSearchTool)

        for bad in (None, "", "   ", 123):
            self.assertEqual(tool._run(bad), "Search query must not be blank.")
        ddgs_cls.assert_not_called()

        ddgs_cls.return_value.__enter__.return_value.text.return_value = [
            "bad-entry",
            {"title": "T1", "href": "https://example.com", "body": "B1"},
            None,
        ]
        self.assertEqual(tool._run("  python  "), "1. T1\nhttps://example.com\nB1")
        ddgs_cls.return_value.__enter__.return_value.text.assert_called_once_with(
            "python", max_results=5
        )


if __name__ == "__main__":
    unittest.main()
