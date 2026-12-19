"""Uploading a different PDF must re-index it instead of keeping the first one."""

import io
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app_deep_seek.py"


def make_pdf(text: str) -> bytes:
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 20 250 Td ({text}) Tj ET".encode())
    page[NameObject("/Contents")] = stream
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


class FakeEmbedding:
    """Deterministic embedding so the test never downloads a model."""

    def __call__(self, input):
        return [[float(len(t) % 7), 1.0, 0.5] for t in input]

    def embed_query(self, input):
        return self(input)

    def name(self):
        return "fake"


@pytest.fixture
def indexed(monkeypatch):
    import src.agentic_rag.tools.custom_tool as ct

    monkeypatch.setattr(
        ct.embedding_functions, "SentenceTransformerEmbeddingFunction", lambda **_: FakeEmbedding()
    )
    calls = []
    original = ct.DocumentSearchTool.__init__

    def spy(self, file_path):
        calls.append(Path(file_path).name)
        original(self, file_path)

    monkeypatch.setattr(ct.DocumentSearchTool, "__init__", spy)
    return calls


def upload(app, name, data):
    app.file_uploader[0].upload(name, data, "application/pdf").run()
    assert not app.exception, [e.message for e in app.exception]


def test_new_pdf_is_indexed_and_same_pdf_is_not(indexed):
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    pdf_a = make_pdf("Apples grow on trees")
    pdf_b = make_pdf("Quantum computers use qubits")

    upload(app, "a.pdf", pdf_a)
    assert indexed == ["a.pdf"]

    upload(app, "a.pdf", pdf_a)
    assert indexed == ["a.pdf"], "same PDF should not be indexed twice"

    upload(app, "b.pdf", pdf_b)
    assert indexed == ["a.pdf", "b.pdf"]
    tool = app.session_state["pdf_tool"]
    assert Path(tool.file_path).name == "b.pdf"
