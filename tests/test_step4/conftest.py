"""Bundles et ChromaDB temporaires ; aucun téléchargement ni écriture de production."""

import hashlib
import json
from pathlib import Path
import numpy as np
import pytest
from src.database.chroma_store import ChromaStore
from src.services.indexing_service import IndexingService
from src.vectorization.local_embedder import LocalEmbedder, MODEL_NAME


class FakeModel:
    """Encodeur déterministe pour tester les services et routes sans vrai modèle."""

    def __init__(self):
        self.calls = 0

    def get_sentence_embedding_dimension(self):
        return 384

    def encode(self, texts, **kwargs):
        self.calls += 1
        values = np.zeros((len(texts), 384), dtype=np.float32)
        values[:, 0] = 1
        return values


@pytest.fixture
def bundle(tmp_path):
    path = tmp_path / "artifacts"
    path.mkdir()
    chunks = []
    for index in range(3):
        text = f"Passage cybersécurité numéro {index}."
        chunks.append({"chunk_id": f"chunk_{index}", "document_id": f"doc_{index}", "chunk_index": 0,
                       "source": f"document_{index}.pdf", "source_path": f"pdf/document_{index}.pdf", "format": "pdf",
                       "text": text, "start_char": 0, "end_char": len(text), "length": len(text),
                       "metadata": {"pages": None, "nested": {"title": "Sécurité"}}, "sections": [],
                       "pages": [{"page_number": index + 1, "document_start": 0, "document_end": len(text)}]})
    vectors = np.eye(3, 384, dtype=np.float32)
    (path / "chunks.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks), encoding="utf-8")
    np.save(path / "embeddings.npy", vectors, allow_pickle=False)
    manifest = {"status": "complete", "mode": "all", "errors": [], "model": MODEL_NAME, "dimension": 384,
                "dtype": "float32", "normalized": True, "chunks": 3, "documents": 3,
                "chunk_ids": [c["chunk_id"] for c in chunks],
                "artifacts": {name: hashlib.sha256((path / name).read_bytes()).hexdigest() for name in ["chunks.jsonl", "embeddings.npy"]}}
    (path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return path


@pytest.fixture
def store(tmp_path):
    store = ChromaStore(tmp_path / "chroma", "temporary_index", batch_size=2)
    yield store
    store.close()


@pytest.fixture
def indexer(store, bundle, tmp_path):
    return IndexingService(store, bundle, tmp_path / "report.csv")


@pytest.fixture
def embedder():
    return LocalEmbedder(model=FakeModel())
