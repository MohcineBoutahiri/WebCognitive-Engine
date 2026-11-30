"""Réponses de contrat synthétiques ; aucun accès au moteur ou aux artefacts."""
import pytest


@pytest.fixture
def reply_payload():
    return {"question": "Comment protéger les sauvegardes ?", "answer": "Les sauvegardes doivent être isolées. [S7]",
            "sources": [{"citation_id": "S7", "chunk_id": "chunk-exemple", "document": "guide.pdf",
                         "source_path": "pdf/guide.pdf", "page": 9, "pages": [{"page_number": 9}],
                         "text": "Les sauvegardes doivent être isolées."}],
            "status": "answered", "elapsed_seconds": 42.0, "retrieval_seconds": .2, "generation_seconds": 41.8}
