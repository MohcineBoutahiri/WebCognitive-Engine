"""Faux moteur et faux LLM pour tester les contrats sans réseau."""
import json
import pytest


@pytest.fixture
def passage():
    return {"chunk_id": "chunk_a", "document_id": "doc_a", "text": "Les sauvegardes doivent rester isolées pour protéger les données contre les rançongiciels.",
            "source": "source.pdf", "source_path": "pdf/source.pdf", "page": 2,
            "pages": [{"page_number": 2}], "start_char": 0, "end_char": 88,
            "distance": .2, "metadata": {"sha256": "hash"}, "sections": [], "format": "pdf"}


class FakeLLM:
    def __init__(self):
        self.calls = 0
        self.output = {"selections": ["E1"], "insufficient": False}

    def generate(self, messages):
        self.calls += 1
        self.messages = messages
        return json.dumps(self.output)


@pytest.fixture
def fake_llm():
    return FakeLLM()
