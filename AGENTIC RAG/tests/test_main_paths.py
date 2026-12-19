"""Check that the CLI resolves the project root, .env file and src/ import path."""

import importlib.util
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAIN = PROJECT_ROOT / "src" / "agentic_rag" / "main.py"


def load_main():
    spec = importlib.util.spec_from_file_location("agentic_rag_main_under_test", MAIN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_root_is_project_folder():
    main = load_main()
    assert main.ROOT == PROJECT_ROOT
    assert (main.ROOT / ".env.example").is_file()


def test_src_is_on_sys_path():
    main = load_main()
    assert main.SRC == PROJECT_ROOT / "src"
    assert str(PROJECT_ROOT / "src") in sys.path


def test_env_file_in_project_root_is_loaded(monkeypatch):
    env_file = PROJECT_ROOT / ".env"
    if env_file.exists():
        return  # never touch a developer's real .env
    monkeypatch.delenv("AGENTIC_RAG_TEST_MARKER", raising=False)
    env_file.write_text("AGENTIC_RAG_TEST_MARKER=loaded\n", encoding="utf-8")
    try:
        load_main()
        assert os.getenv("AGENTIC_RAG_TEST_MARKER") == "loaded"
    finally:
        env_file.unlink(missing_ok=True)
        os.environ.pop("AGENTIC_RAG_TEST_MARKER", None)
