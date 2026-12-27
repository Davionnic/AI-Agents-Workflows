import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

TOOL_PATH = Path(__file__).resolve().parent.parent / "src" / "agentic_rag" / "tools" / "custom_tool.py"


def _load_tool_module():
    fake_crewai_tools = types.ModuleType("crewai.tools")

    class _BaseTool:
        pass

    fake_crewai_tools.BaseTool = _BaseTool
    fake_crewai = types.ModuleType("crewai")
    fake_crewai.tools = fake_crewai_tools
    fake_pypdf = types.ModuleType("pypdf")
    fake_pypdf.PdfReader = mock.MagicMock()
    fake_chroma = types.ModuleType("chromadb")
    fake_chroma.Client = mock.MagicMock()
    fake_chroma_utils = types.ModuleType("chromadb.utils")
    fake_chroma_utils.embedding_functions = mock.MagicMock()
    fake_pydantic = types.ModuleType("pydantic")
    fake_pydantic.BaseModel = object
    fake_pydantic.Field = lambda *a, **kw: None
    fake_pydantic.ConfigDict = lambda **kw: kw

    modules = {
        "crewai": fake_crewai,
        "crewai.tools": fake_crewai_tools,
        "pypdf": fake_pypdf,
        "chromadb": fake_chroma,
        "chromadb.utils": fake_chroma_utils,
        "pydantic": fake_pydantic,
    }
    with mock.patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location("deepseek_custom_tool_test", TOOL_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class DeepSeekCustomToolTests(unittest.TestCase):
    def test_run_guards_blank_query_and_malformed_chroma_documents(self):
        mod = _load_tool_module()
        tool = object.__new__(mod.DocumentSearchTool)
        tool.collection = mock.Mock()

        self.assertEqual(tool._run("   "), "Query must not be blank.")
        tool.collection.query.assert_not_called()

        for payload in (None, {}, {"documents": None}, {"documents": []}, {"documents": [None]}):
            tool.collection.query.return_value = payload
            self.assertEqual(
                tool._run("valid query"), "No relevant information found in the document."
            )

        tool.collection.query.return_value = {"documents": [["alpha", "beta"]]}
        self.assertEqual(tool._run("  find  "), "Document 1:\nalpha\n____\nDocument 2:\nbeta")

    def test_run_handles_non_string_query_exceptions_and_blank_chunks(self):
        mod = _load_tool_module()
        tool = object.__new__(mod.DocumentSearchTool)
        tool.collection = mock.Mock()

        for bad_q in (None, 123, ["hi"]):
            self.assertEqual(tool._run(bad_q), "Query must not be blank.")
        tool.collection.query.assert_not_called()

        tool.collection.query.return_value = {"documents": [[None, "   ", "real text"]]}
        self.assertEqual(tool._run("valid"), "Document 1:\nreal text")

        tool.collection.query.side_effect = RuntimeError("chroma down")
        self.assertIn("Document search failed: chroma down", tool._run("valid"))


if __name__ == "__main__":
    unittest.main()
