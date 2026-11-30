"""Documents et modèle déterministe pour des tests rapides sans réseau."""

import hashlib
import json
import numpy as np
import pytest


class FakeModel:
    """Simule l'ordre et les batches ; aucune qualité sémantique revendiquée."""

    def __init__(self):
        self.calls = []

    def get_sentence_embedding_dimension(self):
        return 384

    def encode(self, texts, **kwargs):
        self.calls.append(list(texts))
        return np.asarray([np.resize(np.frombuffer(hashlib.sha256(t.encode()).digest(), dtype=np.uint8), 384) + 1.0
                           for t in texts], dtype=np.float32)


@pytest.fixture
def fake_model():
    return FakeModel()


@pytest.fixture
def make_document():
    def make(text="La sécurité des organisations. " * 30, identity="doc1"):
        return {"document_id": identity, "source": identity + ".txt", "source_path": "txt/" + identity + ".txt",
                "format": "txt", "metadata": {"file_size": len(text.encode()), "pages": None},
                "cleaned_text": text, "nombre_caracteres": len(text)}
    return make


@pytest.fixture
def input_corpus(tmp_path, make_document):
    directory = tmp_path / "processed"
    directory.mkdir()
    for identity in ("doc1", "doc2"):
        (directory / (identity + ".json")).write_text(json.dumps(make_document(identity=identity)), encoding="utf-8")
    return directory
