import ast
import re
import tempfile
import unittest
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


if __name__ == "__main__":
    unittest.main()
