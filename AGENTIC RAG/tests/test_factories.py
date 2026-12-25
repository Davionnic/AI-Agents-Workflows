import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parent.parent / "src" / "agentic_rag"


def _load_llm_factory():
    fake_crewai = types.ModuleType("crewai")
    fake_crewai.LLM = mock.MagicMock()
    with mock.patch.dict(sys.modules, {"crewai": fake_crewai}):
        spec = importlib.util.spec_from_file_location(
            "agentic_rag_llm_factory_test", SRC_DIR / "llm_factory.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod, fake_crewai.LLM


def _load_web_search():
    fake_tools = types.ModuleType("crewai_tools")
    fake_tools.FirecrawlSearchTool = mock.MagicMock(return_value="firecrawl")
    fake_tools.SerperDevTool = mock.MagicMock(return_value="serper")
    with mock.patch.dict(sys.modules, {"crewai_tools": fake_tools}):
        spec = importlib.util.spec_from_file_location(
            "agentic_rag_web_search_test", SRC_DIR / "tools" / "web_search.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class AgenticRagFactoryTests(unittest.TestCase):
    def test_llm_factory_falls_back_on_blank_env_and_args(self):
        mod, llm_cls = _load_llm_factory()
        with mock.patch.dict(
            os.environ,
            {"LLM_PROVIDER": "   ", "OPENAI_MODEL": "  "},
            clear=True,
        ):
            mod.create_llm(provider="  ", model=" ")
        self.assertEqual(llm_cls.call_args.kwargs["model"], "gpt-4o-mini")

        llm_cls.reset_mock()
        with mock.patch.dict(
            os.environ,
            {"LLM_PROVIDER": " OLLAMA ", "OLLAMA_MODEL": "   ", "OLLAMA_BASE_URL": " "},
            clear=True,
        ):
            mod.create_llm()
        self.assertEqual(llm_cls.call_args.kwargs["model"], "ollama/llama3.2")
        self.assertEqual(llm_cls.call_args.kwargs["base_url"], "http://localhost:11434")

    def test_web_search_factory_falls_back_on_blank_env_and_arg(self):
        mod = _load_web_search()
        with mock.patch.dict(os.environ, {"WEB_SEARCH_PROVIDER": "   "}, clear=True):
            self.assertEqual(mod.create_web_search_tool("  "), "firecrawl")
        with mock.patch.dict(os.environ, {"WEB_SEARCH_PROVIDER": " SERPER "}, clear=True):
            self.assertEqual(mod.create_web_search_tool(), "serper")
        with self.assertRaises(ValueError):
            mod.create_web_search_tool("invalid")


if __name__ == "__main__":
    unittest.main()
