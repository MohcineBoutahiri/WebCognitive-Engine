import numpy as np
import pytest
from src.database.chroma_store import ChromaStore, StoreError, NotReadyError


def test_create_upsert_search_and_persistence(tmp_path):
    path = tmp_path / "persist"
    store = ChromaStore(path, "persistence_test", dimension=3, batch_size=1)
    store.create_collection()
    for _ in range(2):
        assert store.upsert_vectors(["a", "b"], np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float32),
                                    ["Texte A", "Texte B"], [{"source": "A"}, {"source": "B"}]) == 2
    assert store.count() == 2
    result = store.search([1, 0, 0], 5)
    assert result[0]["chunk_id"] == "a"
    assert result[0]["distance"] == pytest.approx(0, abs=1e-6)
    assert store.get_by_id("a")["documents"] == ["Texte A"]
    assert store.get_by_id("missing")["ids"] == []
    store.close()
    reopened = ChromaStore(path, "persistence_test", dimension=3)
    assert reopened.count() == 2
    reopened.close()


@pytest.mark.parametrize("kind", ["dimension", "nan", "inf", "zero", "ids", "length", "metadata", "none", "empty_text"])
def test_reject_invalid_before_writing(store, kind):
    store.create_collection()
    ids, values, texts, metadata = ["a", "b"], np.eye(2, 384, dtype=np.float32), ["A", "B"], [{"source": "a"}, {"source": "b"}]
    if kind == "dimension": values = values[:, :2]
    if kind == "nan": values[0, 0] = np.nan
    if kind == "inf": values[0, 0] = np.inf
    if kind == "zero": values[0] = 0
    if kind == "ids": ids = ["a", "a"]
    if kind == "length": texts = ["A"]
    if kind == "metadata": metadata[0] = {"nested": {"value": 1}}
    if kind == "none": metadata[0] = {"page": None}
    if kind == "empty_text": texts[0] = " "
    with pytest.raises(StoreError):
        store.upsert_vectors(ids, values, texts, metadata)
    assert store.count() == 0


def test_empty_missing_and_delete_protection(store):
    with pytest.raises(NotReadyError):
        store.count()
    store.create_collection()
    assert store.search(np.eye(1, 384, dtype=np.float32)[0]) == []
    with pytest.raises(StoreError, match="Suppression refusée"):
        store.delete_collection()
    assert store.count() == 0


def test_failed_batch_is_identified(store, monkeypatch):
    class FailingCollection:
        calls = 0
        def upsert(self, **kwargs):
            self.calls += 1
            if self.calls == 2:
                raise RuntimeError("Panne simulée")
    collection = FailingCollection()
    monkeypatch.setattr(store, "get_collection", lambda: collection)
    with pytest.raises(StoreError, match=r"lot \[2:3\].*partielle"):
        store.upsert_vectors(["a", "b", "c"], np.eye(3, 384, dtype=np.float32), ["A", "B", "C"], [{"x": 1}] * 3)
