"""Exercise the real semantic chunker without a model download or API key."""

import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
from chonkie.embeddings import AutoEmbeddings, BaseEmbeddings

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from agentic_rag.tools.document_search import DocumentSearchTool


class FakeEmbeddings(BaseEmbeddings):
    def embed(self, text):
        return np.array([1.0, float(len(text) % 5) + 1.0], dtype=np.float32)

    @property
    def dimension(self):
        return 2

    def get_tokenizer(self):
        return "character"


def test_document_search_chunks_real_text_with_installed_semantic_chunker():
    text = (
        "Semantic chunking organizes related sentences. "
        "Retrieval should keep the context together. "
        "A different topic requires a separate passage. "
    ) * 10
    with patch.object(AutoEmbeddings, "get_embeddings", return_value=FakeEmbeddings()) as model:
        # The uninitialized instance is sufficient here: chunking does not use
        # the vector store, and the real algorithm uses the fake embeddings.
        tool = DocumentSearchTool.model_construct()
        chunks = tool._create_chunks(text)
        model.assert_called_once_with("minishlab/potion-base-8M")
        assert len(chunks) > 1
        assert all(0 < chunk.token_count <= 512 for chunk in chunks)
        assert "".join(chunk.text for chunk in chunks).strip() == text.strip()
        assert tool._create_chunks("   ") == []
        model.assert_called_once()
