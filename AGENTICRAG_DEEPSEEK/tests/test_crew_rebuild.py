"""The crew must be rebuilt when the indexed PDF changes."""

from pathlib import Path

import pytest
from crewai import Crew
from streamlit.testing.v1 import AppTest

from test_pdf_reindex import FakeEmbedding, make_pdf

APP = Path(__file__).resolve().parents[1] / "app_deep_seek.py"


class _Result:
    raw = "answer"


@pytest.fixture
def crews(monkeypatch):
    import src.agentic_rag.tools.custom_tool as ct

    monkeypatch.setattr(
        ct.embedding_functions, "SentenceTransformerEmbeddingFunction", lambda **_: FakeEmbedding()
    )
    built = []
    original = Crew.__init__

    def init(self, *args, **kwargs):
        tools = [type(t).__name__ for agent in kwargs.get("agents", []) for t in (agent.tools or [])]
        built.append(tools)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Crew, "__init__", init)
    monkeypatch.setattr(Crew, "kickoff", lambda self, inputs=None: _Result())
    return built


def ask(app, text):
    app.chat_input[0].set_value(text).run()
    assert not app.exception, [e.message for e in app.exception]


def test_crew_rebuilt_after_pdf_upload(crews):
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    ask(app, "hello")
    assert crews == [["WebSearchTool"]]

    ask(app, "hello again")
    assert crews == [["WebSearchTool"]], "crew should be reused while nothing changed"

    app.file_uploader[0].upload("a.pdf", make_pdf("Apples grow on trees"), "application/pdf").run()
    ask(app, "what is in the pdf")
    assert crews[-1] == ["DocumentSearchTool", "WebSearchTool"]
    assert len(crews) == 2


def test_crew_rebuilt_for_a_different_pdf(crews):
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    app.file_uploader[0].upload("a.pdf", make_pdf("Apples grow on trees"), "application/pdf").run()
    ask(app, "first")
    first_tool = app.session_state["pdf_tool"]
    app.file_uploader[0].upload("b.pdf", make_pdf("Quantum computers use qubits"), "application/pdf").run()
    ask(app, "second")
    assert app.session_state["pdf_tool"] is not first_tool
    assert len(crews) == 2
