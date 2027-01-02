import ast
import os
import re
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock
from pathlib import Path

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def _load_save_transcripts(transcripts_dir: Path):
    source = APP_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(APP_PATH))
    names = {"_safe_transcript_stem", "_safe_timestamp", "save_transcripts"}
    nodes = [
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names
    ]
    mod = ast.Module(body=nodes, type_ignores=[])
    ns = {"Path": Path, "re": re, "TRANSCRIPTS_DIR": transcripts_dir}
    exec(compile(mod, str(APP_PATH), "exec"), ns)
    return ns["save_transcripts"]


class SaveTranscriptsTests(unittest.TestCase):
    def test_sanitizes_video_id_and_handles_null_timestamps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "transcripts"
            save_transcripts = _load_save_transcripts(root)
            written = save_transcripts(
                [
                    {
                        "video_id": r"..\..\evil:id/name",
                        "formatted_transcript": [
                            {"text": "hello", "start_time": None, "end_time": None},
                            {"text": "world", "start_time": 1.5, "end_time": 3.25},
                        ],
                    }
                ]
            )
            self.assertEqual(len(written), 1)
            out_path = Path(written[0])
            self.assertEqual(out_path.parent.resolve(), root.resolve())
            self.assertEqual(
                out_path.read_text(encoding="utf-8"),
                "(0.00-0.00): hello\n(1.50-3.25): world\n",
            )

    def test_skips_malformed_items_and_deduplicates_colliding_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "transcripts"
            save_transcripts = _load_save_transcripts(root)
            written = save_transcripts(
                [
                    "not-a-dict",
                    None,
                    {"video_id": "a:b", "formatted_transcript": "bad"},
                    {
                        "video_id": "a/b",
                        "formatted_transcript": [
                            "bad-segment",
                            {"text": "first", "start_time": 0, "end_time": 1},
                        ],
                    },
                    {
                        "video_id": "a:b",
                        "formatted_transcript": [
                            {"text": "second", "start_time": 1, "end_time": 2},
                        ],
                    },
                ]
            )
            self.assertEqual(len(written), 3)
            self.assertEqual(len(set(written)), 3)
            self.assertIn("first", Path(written[1]).read_text(encoding="utf-8"))
            self.assertIn("second", Path(written[2]).read_text(encoding="utf-8"))


class TranscriptScopeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.old = root / "old.txt"
        self.current = root / "current.txt"
        self.old.write_text("old unrelated channel", encoding="utf-8")
        self.current.write_text("current snapshot evidence", encoding="utf-8")
        self.st = mock.MagicMock()
        self.st.session_state = SimpleNamespace(
            response=SimpleNamespace(raw="previous report"), crew=object(),
            all_files=[str(self.old)], youtube_channels=["https://youtube.com/@example"],
            start_date="2026-12-01", end_date="2026-12-15",
        )
        self.st.session_state.get = lambda key, default=None: getattr(self.st.session_state, key, default)
        self.st.columns.return_value = [mock.MagicMock() for _ in range(3)]
        self.crew = mock.Mock()
        self.crew.kickoff.return_value = SimpleNamespace(raw="new report")
        self.create_crew = mock.Mock(return_value=self.crew)
        self.save = mock.Mock(return_value=[str(self.current)])
        self.trigger = mock.Mock(return_value={"snapshot_id": "snapshot-1"})
        self.ns = {
            "Path": Path, "TRANSCRIPTS_DIR": root, "st": self.st,
            "create_agents_and_tasks": self.create_crew, "save_transcripts": self.save,
            "is_valid_api_key": lambda key: bool(key), "bright_data_api_key": "test-key",
            "get_openai_api_key": lambda: "test-key", "trigger_scraping_channels": self.trigger,
            "wait_for_snapshot": mock.Mock(return_value={"status": "ready"}),
            "get_output": mock.Mock(return_value=[{"url": "https://youtube.com/watch?v=test"}]),
            "normalize_videos": lambda data: data,
        }
        tree = ast.parse(APP_PATH.read_text(encoding="utf-8"), filename=str(APP_PATH))
        names = {"load_transcripts", "saved_transcript_files", "run_crew_analysis",
                 "analyze_existing_transcripts", "start_analysis"}
        body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
        exec(compile(ast.Module(body=body, type_ignores=[]), str(APP_PATH), "exec"), self.ns)

    def test_new_scrape_uses_only_current_snapshot(self):
        self.ns["start_analysis"]()
        self.trigger.assert_called_once()
        self.save.assert_called_once()
        context = self.create_crew.call_args.args[0]
        self.assertIn("current snapshot evidence", context)
        self.assertNotIn("old unrelated channel", context)
        self.assertEqual(self.st.session_state.all_files, [str(self.current)])
        self.assertEqual(self.st.session_state.response.raw, "new report")

    def test_saved_selection_uses_only_chosen_transcripts_and_never_scrapes(self):
        self.assertEqual(self.ns["saved_transcript_files"](), [str(self.current), str(self.old)])
        self.st.session_state.saved_transcript_selection = [str(self.old)]
        self.ns["analyze_existing_transcripts"]()
        self.trigger.assert_not_called()
        self.assertIn("old unrelated channel", self.create_crew.call_args.args[0])
        self.assertNotIn("current snapshot evidence", self.create_crew.call_args.args[0])
        self.assertEqual(self.st.session_state.all_files, [str(self.old)])

    def test_empty_selection_does_not_fall_back_or_display_previous_report(self):
        self.ns["run_crew_analysis"]("test-key", [])
        self.create_crew.assert_not_called()
        self.assertIsNone(self.st.session_state.response)
        self.assertEqual(self.st.session_state.all_files, [])
        self.st.error.assert_called_once()

    def test_start_analysis_aborts_when_normalize_videos_is_empty(self):
        self.ns["get_output"] = mock.Mock(return_value=[None])
        self.ns["normalize_videos"] = mock.Mock(return_value=[])
        status = self.st.empty.return_value
        self.ns["start_analysis"]()
        self.save.assert_not_called()
        self.create_crew.assert_not_called()
        status.error.assert_called_with("No videos returned from Bright Data.")

    def test_saved_transcript_selection_in_streamlit(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(APP_PATH), default_timeout=60)
        real_glob = Path.glob

        def glob(path, pattern):
            if path == APP_PATH.parent / "transcripts" and pattern == "*.txt":
                return iter([self.current, self.old])
            return real_glob(path, pattern)

        # Execute the actual Streamlit app and callback; only substitute the
        # external model/agent boundary, so no API calls or local models are used.
        with (
            mock.patch.object(Path, "glob", glob),
            mock.patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}),
            mock.patch("dotenv.load_dotenv"),
            mock.patch("crewai.LLM"),
            mock.patch("crewai.Agent") as agent,
            mock.patch("crewai.Task") as task,
            mock.patch("crewai.Crew", return_value=self.crew),
        ):
            app.run()
            self.assertFalse(app.exception)
            app.multiselect[0].set_value([str(self.current)]).run()
            button = next(b for b in app.button if b.label == "Analyze Saved Transcripts")
            button.click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["all_files"], [str(self.current)])
            prompt = task.call_args_list[0].kwargs["description"]
            self.assertIn("current snapshot evidence", prompt)
            self.assertNotIn("old unrelated channel", prompt)
            self.assertEqual(agent.call_args_list[0].kwargs["tools"], [])

    def test_failed_analysis_does_not_keep_stale_report(self):
        self.crew.kickoff.side_effect = RuntimeError("synthetic failure")
        self.ns["run_crew_analysis"]("test-key", [str(self.current)])
        self.assertIsNone(self.st.session_state.response)
        self.st.error.assert_called_once_with("Analysis failed: synthetic failure")


if __name__ == "__main__":
    unittest.main()
