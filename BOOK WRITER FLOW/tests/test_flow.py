import asyncio
import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

BWF_SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(BWF_SRC))


def _load_flow():
    fake_crewai = types.ModuleType("crewai")
    for name in ("Agent", "Crew", "Process", "Task", "LLM"):
        setattr(fake_crewai, name, mock.MagicMock())
    fake_dotenv = types.ModuleType("dotenv")
    fake_dotenv.load_dotenv = lambda *a, **kw: None
    fake_tools = types.ModuleType("book_writer_flow.tools")
    fake_tools.BrightDataWebSearchTool = mock.MagicMock()

    modules = {
        "crewai": fake_crewai,
        "dotenv": fake_dotenv,
        "book_writer_flow.tools": fake_tools,
    }
    with mock.patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location(
            "bwf_flow_test", BWF_SRC / "book_writer_flow" / "flow.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class BookFlowTests(unittest.TestCase):
    def test_rejects_blank_topic_and_strips_whitespace(self):
        flow_mod = _load_flow()
        with self.assertRaises(ValueError):
            flow_mod.BookFlow(topic="   ")
        bf = flow_mod.BookFlow(topic="  Quantum Computing  ")
        self.assertEqual(bf.state.topic, "Quantum Computing")

    def test_outline_clamps_total_chapters_to_titles_length(self):
        flow_mod = _load_flow()
        bf = flow_mod.BookFlow(topic="Space", max_chapters=5)
        outline = flow_mod.Outline(total_chapters=5, titles=["Ch 1", "Ch 2"])
        fake_crew = mock.Mock()
        fake_crew.kickoff.return_value = types.SimpleNamespace(pydantic=outline)
        with mock.patch.object(flow_mod, "_outline_crew", return_value=fake_crew):
            res = bf._generate_outline()
        self.assertEqual(res.total_chapters, 2)
        self.assertEqual(res.titles, ["Ch 1", "Ch 2"])

    def test_run_handles_active_event_loop(self):
        flow_mod = _load_flow()
        with tempfile.TemporaryDirectory() as tmp:
            bf = flow_mod.BookFlow(topic="Async", max_chapters=1, output_dir=Path(tmp))
            outline = flow_mod.Outline(total_chapters=1, titles=["Intro"])
            chapter = flow_mod.Chapter(title="Intro", content="Body")
            fake_crew = mock.Mock()
            fake_crew.kickoff.return_value = types.SimpleNamespace(pydantic=chapter)

            async def call_inside_loop():
                with (
                    mock.patch.object(bf, "_generate_outline", return_value=outline),
                    mock.patch.object(flow_mod, "_chapter_crew", return_value=fake_crew),
                ):
                    return bf.run(demo=False)

            out_path = asyncio.run(call_inside_loop())
            self.assertTrue(Path(out_path).is_file())
            self.assertIn("# Async", Path(out_path).read_text(encoding="utf-8"))

    def test_outline_and_chapter_reject_blank_titles_and_content(self):
        from pydantic import ValidationError

        mod = _load_flow()
        with self.assertRaises(ValidationError):
            mod.Outline(total_chapters=2, titles=["  ", "\n"])
        with self.assertRaises(ValidationError):
            mod.Chapter(title=" ", content="body")
        with self.assertRaises(ValidationError):
            mod.Chapter(title="Intro", content="   ")

        bf = object.__new__(mod.BookFlow)
        bf.state = mod.BookState(topic="Testing", max_chapters=5)
        fake_outline = mod.Outline.model_construct(
            total_chapters=3, titles=["  ", "Real Chapter", ""]
        )
        fake_crew = mock.Mock()
        fake_crew.kickoff.return_value = types.SimpleNamespace(pydantic=fake_outline)
        with mock.patch.object(mod, "_outline_crew", return_value=fake_crew):
            res = bf._generate_outline()
        self.assertEqual(res.titles, ["Real Chapter"])
        self.assertEqual(res.total_chapters, 1)


if __name__ == "__main__":
    unittest.main()
