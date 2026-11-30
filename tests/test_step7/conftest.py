"""Artefacts temporaires propres aux analyses, sans ouverture de ChromaDB."""
import hashlib
import json
from pathlib import Path
import pytest
from src.analytics import AnalyticsService


@pytest.fixture
def analytics_data(tmp_path: Path):
    processed = tmp_path / "data/processed"
    processed.mkdir(parents=True)
    documents = [
        {"document_id": "a", "source": "guide.pdf", "format": "pdf", "cleaned_text": "Les sauvegardes protègent. Une sauvegarde ! Rançongiciels.",
         "metadata": {"file_size": 200, "pages": 2}},
        {"document_id": "b", "source": "conseils.txt", "format": "txt", "cleaned_text": "L’hameçonnage et le phishing. Sauvegardes. Ransomware.",
         "metadata": {"file_size": 100, "pages": None}},
    ]
    for d in documents:
        d["nombre_caracteres"] = len(d["cleaned_text"])
        (processed / f"{d['document_id']}.json").write_text(json.dumps(d), encoding="utf-8")
    bundle = tmp_path / "data/vectorized/size_500_overlap_100"
    bundle.mkdir(parents=True)
    chunks = [{"chunk_id": "c1", "document_id": "a", "text": "Les sauvegardes", "start_char": 0, "end_char": 15, "length": 15},
              {"chunk_id": "c2", "document_id": "a", "text": "protègent.", "start_char": 16, "end_char": 26, "length": 10},
              {"chunk_id": "c3", "document_id": "b", "text": "phishing.", "start_char": 19, "end_char": 28, "length": 9}]
    raw = "\n".join(json.dumps(c) for c in chunks).encode()
    (bundle / "chunks.jsonl").write_bytes(raw)
    manifest = {"status": "complete", "mode": "chunking", "configuration": {"size": 500, "overlap": 100, "unit": "characters"},
                "documents": 2, "chunks": 3, "chunk_ids": [c["chunk_id"] for c in chunks],
                "artifacts": {"chunks.jsonl": hashlib.sha256(raw).hexdigest()}}
    (bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return processed, bundle


@pytest.fixture
def analytics_service(analytics_data):
    return AnalyticsService(*analytics_data)
