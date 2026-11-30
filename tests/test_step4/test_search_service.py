import numpy as np
import pytest
from src.database.chroma_store import NotReadyError
from src.services.search_service import SearchService, ModelUnavailableError


def test_query_order_and_provenance(indexer, store, embedder):
    indexer.index_documents()
    search = SearchService(store, embedder)
    result = search.semantic_search("Prévenir les rançongiciels ?", 3)
    assert result[0]["chunk_id"] == "chunk_0"
    assert result[0]["page"] == 1
    assert result[0]["source_path"] == "pdf/document_0.pdf"
    assert result[0]["metadata"]["pages"] is None
    assert [r["distance"] for r in result] == sorted(r["distance"] for r in result)
    assert search.encode_query("Sauvegardes").shape == (384,)
    assert embedder.model.calls == 2


@pytest.mark.parametrize("query,top_k", [("", 5), ("  ", 5), (None, 5), ("question", 0), ("question", 101), ("question", True)])
def test_invalid_query(store, embedder, query, top_k):
    with pytest.raises(ValueError):
        SearchService(store, embedder).semantic_search(query, top_k)


def test_empty_and_not_ready(store, embedder):
    search = SearchService(store, embedder)
    with pytest.raises(NotReadyError):
        search.semantic_search("question")
    store.create_collection()
    assert search.semantic_search("question") == []
    assert embedder.model.calls == 0


def test_model_unavailable_and_mismatch(indexer, store, embedder, monkeypatch):
    indexer.index_documents()
    search = SearchService(store, embedder)
    embedder.model_name = "autre-modele"
    with pytest.raises(ModelUnavailableError, match="différents"):
        search.semantic_search("question")
    embedder.model_name = indexer.manifest["model"]
    def unavailable(*args):
        raise RuntimeError("Modèle absent du cache")
    monkeypatch.setattr(embedder, "encode_texts", unavailable)
    with pytest.raises(ModelUnavailableError, match="absent"):
        search.semantic_search("question")


def test_partial_index_refused(indexer, store, embedder):
    indexer.index_documents()
    store.update_metadata({"wce_state": "indexing"})
    with pytest.raises(NotReadyError):
        SearchService(store, embedder).semantic_search("question")


def test_multiple_or_unknown_pages_not_invented(indexer, store, embedder):
    import json
    indexer.index_documents()
    service = SearchService(store, embedder)
    record = store.search(np.eye(1, 384, dtype=np.float32)[0], 1)[0]
    record["metadata"]["pages_json"] = json.dumps([{"page_number": 2}, {"page_number": 3}])
    result = service.format_results([record])[0]
    assert result["page"] is None
    assert len(result["pages"]) == 2
    record["metadata"]["pages_json"] = "[]"
    assert service.format_results([record])[0]["page"] is None
