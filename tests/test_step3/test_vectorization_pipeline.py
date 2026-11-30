import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from src.vectorization import LocalEmbedder, VectorizationPipeline


def test_roundtrip_rerun_and_embeddings_mode(tmp_path, input_corpus, fake_model):
    pipeline = VectorizationPipeline(input_corpus, tmp_path / "out", tmp_path / "reports",
                                     embedder=LocalEmbedder(model=fake_model, batch_size=2))
    manifest = pipeline.process_all("all")
    directory = pipeline.run_directory
    chunks = [json.loads(line) for line in (directory / "chunks.jsonl").read_text(encoding="utf-8").splitlines()]
    vectors = np.load(directory / "embeddings.npy", allow_pickle=False)
    assert vectors.shape == (len(chunks), 384)
    assert manifest["chunk_ids"] == [c["chunk_id"] for c in chunks]
    for name, digest in manifest["artifacts"].items():
        assert hashlib.sha256((directory / name).read_bytes()).hexdigest() == digest
    pipeline.process_all("all")
    assert pipeline.manifest["chunk_ids"] == manifest["chunk_ids"]
    np.testing.assert_array_equal(np.load(directory / "embeddings.npy"), vectors)
    pipeline.process_all("chunking")
    assert not (directory / "embeddings.npy").exists()
    pipeline.process_all("embeddings")
    assert len(pd.read_csv(tmp_path / "reports/step3_documents_500_100.csv")) == 2
    pipeline.display_summary()


def test_invalid_document_is_reported(tmp_path, input_corpus, fake_model):
    (input_corpus / "invalid.json").write_text('{"cleaned_text":2}', encoding="utf-8")
    pipeline = VectorizationPipeline(input_corpus, tmp_path / "out", tmp_path / "reports",
                                     embedder=LocalEmbedder(model=fake_model))
    manifest = pipeline.process_all("chunking")
    assert len(pipeline.documents) == 2
    assert len(pipeline.errors) == 1
    assert manifest["status"] == "partial"
    assert (pipeline.generate_report().status == "failure").sum() == 1


def test_modified_chunks_or_sources_rejected(tmp_path, input_corpus, fake_model):
    pipeline = VectorizationPipeline(input_corpus, tmp_path / "out", tmp_path / "reports", embedder=LocalEmbedder(model=fake_model))
    pipeline.process_all("chunking")
    path = pipeline.run_directory / "chunks.jsonl"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Empreinte"):
        pipeline.process_all("embeddings")
    pipeline.process_all("chunking")
    source = input_corpus / "doc1.json"
    source.write_text(source.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="changé"):
        pipeline.process_all("embeddings")


def test_compare(tmp_path, input_corpus, fake_model):
    pipeline = VectorizationPipeline(input_corpus, tmp_path / "out", tmp_path / "reports", embedder=LocalEmbedder(model=fake_model))
    frame = pipeline.compare_configurations()
    assert frame["size"].tolist() == [300, 500, 800]
    assert frame.documents.tolist() == [2, 2, 2]
    assert not frame.empty_chunks.any()
    assert not frame.missing_non_whitespace.any()
    assert not fake_model.calls


def test_missing_and_invalid_pages(tmp_path, input_corpus, make_document):
    pipeline = VectorizationPipeline(tmp_path / "missing", tmp_path / "out", tmp_path / "reports")
    with pytest.raises(RuntimeError, match="load_documents"):
        pipeline.load_documents()
    document = make_document()
    document["pages"] = [{"page_number": 1, "cleaned_start": 0, "cleaned_end": 5, "cleaned_text": "wrong"}]
    (input_corpus / "badpages.json").write_text(json.dumps(document), encoding="utf-8")
    pipeline = VectorizationPipeline(input_corpus, tmp_path / "out", tmp_path / "reports")
    assert len(pipeline.load_documents()) == 2
    assert len(pipeline.errors) == 1


def test_empty_corpus_refused(tmp_path, make_document):
    raw = tmp_path / "in"
    raw.mkdir()
    (raw / "empty.json").write_text(json.dumps(make_document("")), encoding="utf-8")
    pipeline = VectorizationPipeline(raw, tmp_path / "out", tmp_path / "reports")
    with pytest.raises(RuntimeError, match="Aucun chunk"):
        pipeline.process_all("chunking")


def test_real_processed_corpus(tmp_path):
    directory = Path(__file__).resolve().parents[2] / "data/processed"
    if not directory.exists():
        pytest.skip("JSON d'étape 2 absents")
    pipeline = VectorizationPipeline(directory, tmp_path / "out", tmp_path / "reports")
    frame = pipeline.compare_configurations()
    assert frame.documents.tolist() == [30, 30, 30]
    assert not frame.errors.any()
    assert not frame.empty_chunks.any()
    assert not frame.duplicate_ids.any()
    assert not frame.missing_non_whitespace.any()
