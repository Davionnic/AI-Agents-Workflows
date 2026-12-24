import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

FACTORY_PATH = Path(__file__).resolve().parent.parent / "src" / "book_writer_flow" / "llm_factory.py"


def _load_factory():
    fake_crewai = types.ModuleType("crewai")
    fake_crewai.LLM = mock.MagicMock()
    with mock.patch.dict(sys.modules, {"crewai": fake_crewai}):
        spec = importlib.util.spec_from_file_location("bwf_llm_factory", FACTORY_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod, fake_crewai.LLM


class LlmFactoryTests(unittest.TestCase):
    def test_defaults_to_ollama_and_normalizes_openai(self):
        mod, llm_cls = _load_factory()
        with mock.patch.dict(os.environ, {}, clear=True):
            mod.create_llm()
        self.assertTrue(llm_cls.call_args.kwargs["model"].startswith("ollama/"))

        llm_cls.reset_mock()
        with mock.patch.dict(
            os.environ,
            {"LLM_PROVIDER": "   ", "OLLAMA_MODEL": "  ", "OLLAMA_BASE_URL": " "},
            clear=True,
        ):
            mod.create_llm()
        self.assertEqual(llm_cls.call_args.kwargs["model"], "ollama/gemma3:4b")
        self.assertEqual(llm_cls.call_args.kwargs["base_url"], "http://localhost:11434")

        llm_cls.reset_mock()
        with mock.patch.dict(os.environ, {"LLM_PROVIDER": "  OPENAI  ", "OPENAI_MODEL": "   "}, clear=True):
            mod.create_llm()
        self.assertEqual(llm_cls.call_args.kwargs["model"], "gpt-4o-mini")

    def test_rejects_unknown_provider(self):
        mod, _ = _load_factory()
        with mock.patch.dict(os.environ, {"LLM_PROVIDER": "opneai"}, clear=True):
            with self.assertRaisesRegex(ValueError, "Unsupported LLM provider"):
                mod.create_llm()


if __name__ == "__main__":
    unittest.main()
