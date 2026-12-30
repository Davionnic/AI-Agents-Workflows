import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

TOOL_PATH = (
    Path(__file__).resolve().parent.parent / "src" / "agentic_rag" / "tools" / "document_search.py"
)


def _load_tool():
    fake_crewai = types.ModuleType("crewai")
    fake_crewai_tools = types.ModuleType("crewai.tools")
    fake_crewai_tools.BaseTool = object
    fake_chonkie = types.ModuleType("chonkie")
    fake_chonkie.SemanticChunker = mock.MagicMock()
    fake_markitdown = types.ModuleType("markitdown")
    fake_markitdown.MarkItDown = mock.MagicMock()
    fake_pydantic = types.ModuleType("pydantic")
    fake_pydantic.BaseModel = object
    fake_pydantic.ConfigDict = lambda **kw: kw
    fake_pydantic.Field = lambda *a, **kw: None
    fake_qdrant = types.ModuleType("qdrant_client")
    fake_qdrant.QdrantClient = mock.MagicMock()

    modules = {
        "crewai": fake_crewai,
        "crewai.tools": fake_crewai_tools,
        "chonkie": fake_chonkie,
        "markitdown": fake_markitdown,
        "pydantic": fake_pydantic,
        "qdrant_client": fake_qdrant,
    }
    with mock.patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location("agentic_rag_doc_search_test", TOOL_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class DocumentSearchToolTests(unittest.TestCase):
    def test_run_guards_none_query_and_non_string_documents(self):
        mod = _load_tool()
        tool = object.__new__(mod.DocumentSearchTool)
        tool.collection_name = "docs"
        tool.client = mock.Mock()

        for bad in (None, "", "   ", 123):
            self.assertEqual(tool._run(bad), "No query provided.")
        tool.client.query.assert_not_called()

        tool.client.query.return_value = [
            types.SimpleNamespace(document=None),
            types.SimpleNamespace(document=42),
            types.SimpleNamespace(document="   "),
        ]
        self.assertEqual(tool._run("valid"), "No relevant passages found in the document.")

        tool.client.query.return_value = [
            types.SimpleNamespace(document="first passage"),
            types.SimpleNamespace(document=None),
            types.SimpleNamespace(document="second passage"),
        ]
        self.assertEqual(tool._run("  valid  "), "first passage\n___\nsecond passage")

    def test_empty_document_returns_no_passages_without_querying_missing_collection(self):
        mod = _load_tool()

        class EmptyQdrant:
            def __init__(self):
                self.added = False

            def add(self, **kwargs):
                self.added = True

            def query(self, **kwargs):
                if not self.added:
                    raise ValueError("Collection docs not found")
                return []

        tool = object.__new__(mod.DocumentSearchTool)
        tool.file_path = "blank.txt"
        tool.collection_name = "docs"
        tool.client = EmptyQdrant()
        tool._has_documents = False
        with mock.patch.object(tool, "_extract_text", return_value="   "):
            tool._process_document()
        self.assertEqual(tool._run("hello"), "No relevant passages found in the document.")


if __name__ == "__main__":
    unittest.main()
