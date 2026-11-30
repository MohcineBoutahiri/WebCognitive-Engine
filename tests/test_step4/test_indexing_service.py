import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from src.database.chroma_store import ChromaStore, StoreError
from src.services.indexing_service import ArtifactError, IndexingError, IndexingService


def refresh_manifest(bundle):
    path = bundle / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    for name in manifest["artifacts"]:
        manifest["artifacts"][name] = hashlib.sha256((bundle / name).read_bytes()).hexdigest()
    path.write_text(json.dumps(manifest), encoding="utf-8")


def test_loading_alignment_batches_and_idempotence(indexer, store):
    assert indexer.load_manifest()["chunks"] == 3
    assert len(indexer.load_chunks()) == 3
    assert indexer.load_embeddings().shape == (3, 384)
    assert indexer.validate_alignment()["documents"] == 3
    for _ in range(2):
        result = indexer.index_documents()
        assert result["vectors"] == store.count() == 3
        assert result["verified"]
    assert indexer.verify_index()["verified"]
    assert pd.read_csv(indexer.report_path).chunks_per_document.sum() == 3
    metadata = store.get_by_id("chunk_0")["metadatas"][0]
    assert json.loads(metadata["metadata_json"])["pages"] is None


@pytest.mark.parametrize("kind", ["hash", "number", "dimension", "order", "duplicate", "nan"])
def test_invalid_bundle_refused_before_indexing(indexer, bundle, kind):
    if kind == "hash":
        (bundle / "chunks.jsonl").write_text("altéré", encoding="utf-8")
    elif kind in {"number", "dimension", "nan"}:
        values = np.load(bundle / "embeddings.npy")
        if kind == "number": values = values[:2]
        if kind == "dimension": values = values[:, :3]
        if kind == "nan": values[0, 0] = np.nan
        np.save(bundle / "embeddings.npy", values)
        refresh_manifest(bundle)
    else:
        path = bundle / "manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if kind == "order": manifest["chunk_ids"].reverse()
        if kind == "duplicate": manifest["chunk_ids"][1] = manifest["chunk_ids"][0]
        path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(IndexingError):
        indexer.index_documents()
    assert pd.read_csv(indexer.report_path).status.eq("failure").all()


def test_partial_index_not_announced_success(indexer, store, monkeypatch):
    original = store.upsert_vectors
    def partial(ids, embeddings, texts, metadatas):
        original(ids[:1], embeddings[:1], texts[:1], metadatas[:1])
        raise StoreError("lot [1:3] échec simulé")
    monkeypatch.setattr(store, "upsert_vectors", partial)
    with pytest.raises(IndexingError, match="partiel"):
        indexer.index_documents()
    assert store.count() == 1
    assert store.collection_metadata()["wce_state"] == "indexing"
    with pytest.raises(RuntimeError, match="incomplet"):
        indexer.verify_index()


def test_different_bundle_does_not_overwrite(indexer, bundle, store):
    indexer.index_documents()
    path = bundle / "manifest.json"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(IndexingError, match="autre bundle"):
        indexer.index_documents()
    assert store.count() == 3
    assert store.collection_metadata()["wce_state"] == "complete"


@pytest.mark.integration
def test_real_existing_embeddings_and_reopening(tmp_path):
    artifacts = Path(__file__).resolve().parents[2] / "data/vectorized/size_500_overlap_100"
    if not artifacts.exists():
        pytest.skip("Artefacts d'étape 3 absents")
    manifest = json.loads((artifacts / "manifest.json").read_text(encoding="utf-8"))
    db = tmp_path / "real_temporary"
    store = ChromaStore(db, "real_existing", dimension=manifest["dimension"])
    try:
        service = IndexingService(store, artifacts, tmp_path / "report.csv")
        for _ in range(2):
            assert service.index_documents()["vectors"] == manifest["chunks"]
    finally:
        store.close()
    reopened = ChromaStore(db, "real_existing", dimension=manifest["dimension"])
    try:
        assert IndexingService(reopened, artifacts, tmp_path / "report.csv").verify_index()["verified"]
    finally:
        reopened.close()
