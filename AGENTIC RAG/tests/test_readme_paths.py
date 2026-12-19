"""Every knowledge/ path mentioned in the README must exist in the project."""

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_readme_knowledge_paths_exist():
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    mentioned = set(re.findall(r"knowledge/[\w.-]+\.[A-Za-z0-9]+", readme))
    assert mentioned, "README should mention the sample document"
    missing = [p for p in mentioned if not (PROJECT_ROOT / p).is_file()]
    assert not missing, f"README refers to missing files: {missing}"
