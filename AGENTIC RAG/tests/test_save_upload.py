import ast
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def _load_save_upload(upload_dir: Path):
    source = APP_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(APP_PATH))
    func_node = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "save_upload"
    )
    mod = ast.Module(body=[func_node], type_ignores=[])
    namespace = {"os": os, "uuid": uuid, "Path": Path, "UPLOAD_DIR": upload_dir}
    exec(compile(mod, str(APP_PATH), "exec"), namespace)
    return namespace["save_upload"]


class SaveUploadTests(unittest.TestCase):
    def test_save_upload_sanitizes_path_traversal_and_empty_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            upload_dir = Path(tmp) / "uploads"
            upload_dir.mkdir()
            save_upload = _load_save_upload(upload_dir)

            for raw_name, expected_suffix in [
                ("../../evil.md", "_evil.md"),
                (r"sub\dir\report.txt", "_report.txt"),
                ("..", "_upload"),
                ("", "_upload"),
            ]:
                fake = mock.Mock()
                fake.name = raw_name
                fake.getvalue.return_value = b"sample content"
                dest = save_upload(fake)
                self.assertEqual(dest.parent.resolve(), upload_dir.resolve())
                self.assertTrue(dest.name.endswith(expected_suffix), dest.name)
                self.assertEqual(dest.read_bytes(), b"sample content")


if __name__ == "__main__":
    unittest.main()
