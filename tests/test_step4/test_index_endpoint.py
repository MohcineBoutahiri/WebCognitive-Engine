"""Sécurité et reprise d'indexation : uniquement des collections temporaires."""
from pathlib import Path
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient
from src.api.dependencies import AppSettings, ServiceContainer
from src.api.main import create_app
from src.database.chroma_store import StoreError
from src.services.indexing_service import IndexingError


@pytest.fixture
def admin_api(bundle, tmp_path, embedder):
    settings = AppSettings(artifact_directory=bundle, persist_directory=tmp_path / "admin_db",
                           report_path=tmp_path / "report.csv", collection_name="admin_isolated",
                           allow_index=True, admin_token="unit-test-placeholder-at-least-16")
    services = ServiceContainer(settings, embedder)
    with TestClient(create_app(services), base_url="http://127.0.0.1", client=("127.0.0.1", 12345),
                    raise_server_exceptions=False) as client:
        yield client, services, settings


@pytest.mark.parametrize("kind", ["default", "short", "missing", "wrong", "origin", "host"])
def test_authorization_never_starts_indexing(admin_api, monkeypatch, kind):
    client, services, settings = admin_api
    blocked = Mock(side_effect=AssertionError("Accès aux données interdit avant authentification"))
    monkeypatch.setattr(services, "get_indexer", blocked)
    headers = {"X-Admin-Token": settings.admin_token}
    if kind == "default": settings.allow_index = False
    if kind == "short": settings.admin_token = headers["X-Admin-Token"] = "too-short"
    if kind == "missing": headers = {}
    if kind == "wrong": headers["X-Admin-Token"] = "invalid"
    if kind == "origin": headers["Origin"] = "https://example.org"
    if kind == "host": headers["Host"] = "example.org"
    response = client.post("/index", headers=headers)
    assert response.status_code == 403
    assert settings.admin_token not in response.text
    blocked.assert_not_called()


def test_non_local_client_even_with_forwarded_headers(admin_api, monkeypatch):
    _, services, settings = admin_api
    blocked = Mock()
    monkeypatch.setattr(services, "get_indexer", blocked)
    with TestClient(create_app(services), base_url="http://127.0.0.1", client=("192.0.2.5", 12345)) as client:
        response = client.post("/index", headers={"X-Admin-Token": settings.admin_token,
            "X-Forwarded-For": "127.0.0.1", "Forwarded": "for=127.0.0.1"})
    assert response.status_code == 403
    blocked.assert_not_called()


def test_environment_activation_is_explicit(monkeypatch):
    monkeypatch.delenv("WEBCOGNITIVE_ALLOW_INDEX", raising=False)
    monkeypatch.delenv("WEBCOGNITIVE_ADMIN_TOKEN", raising=False)
    assert not AppSettings.from_environment().allow_index
    assert AppSettings.from_environment().admin_token == ""
    monkeypatch.setenv("WEBCOGNITIVE_ALLOW_INDEX", "true")
    assert not AppSettings.from_environment().allow_index
    monkeypatch.setenv("WEBCOGNITIVE_ALLOW_INDEX", "1")
    monkeypatch.setenv("WEBCOGNITIVE_ADMIN_TOKEN", "unit-placeholder-token-12345")
    assert AppSettings.from_environment().allow_index


def test_complete_index_is_verified_without_any_write(indexer, store, monkeypatch):
    indexer.index_documents()
    before = store.read_records()
    for method in ("create_collection", "update_metadata", "upsert_vectors"):
        monkeypatch.setattr(store, method, Mock(side_effect=AssertionError("Collection complète : aucune écriture")))
    assert indexer.index_documents()["verified"]
    after = store.read_records()
    assert before["ids"] == after["ids"]
    assert before["documents"] == after["documents"]
    assert before["metadatas"] == after["metadatas"]
    assert (before["embeddings"] == after["embeddings"]).all()


def test_interrupted_index_can_resume(indexer, store, monkeypatch):
    original = store.upsert_vectors
    def interrupted(ids, embeddings, texts, metadatas):
        original(ids[:1], embeddings[:1], texts[:1], metadatas[:1])
        raise StoreError("Interruption simulée")
    monkeypatch.setattr(store, "upsert_vectors", interrupted)
    with pytest.raises(IndexingError): indexer.index_documents()
    assert store.count() == 1
    assert store.collection_metadata()["wce_state"] == "indexing"
    monkeypatch.setattr(store, "upsert_vectors", original)
    assert indexer.index_documents()["verified"]
    assert set(store.read_records()["ids"]) == {"chunk_0", "chunk_1", "chunk_2"}
    assert store.collection_metadata()["wce_state"] == "complete"


def test_corrupt_complete_collection_is_not_silently_rewritten(indexer, store, monkeypatch):
    indexer.index_documents()
    record = store.get_by_id("chunk_0")
    store.get_collection().update(ids=["chunk_0"], documents=["Texte altéré"], embeddings=record["embeddings"])
    blocked = Mock(side_effect=AssertionError("Pas de réparation implicite"))
    monkeypatch.setattr(store, "upsert_vectors", blocked)
    with pytest.raises(IndexingError): indexer.index_documents()
    blocked.assert_not_called()
    assert store.get_by_id("chunk_0")["documents"] == ["Texte altéré"]


@pytest.mark.parametrize("filename", ["manifest.json", "chunks.jsonl", "embeddings.npy"])
def test_index_file_access_failure_is_explicit_and_safe(admin_api, monkeypatch, filename):
    client, services, settings = admin_api
    original = Path.read_bytes
    def denied(path):
        if path == settings.artifact_directory / filename:
            raise PermissionError(13, "private-denied", str(path))
        return original(path)
    monkeypatch.setattr(Path, "read_bytes", denied)
    response = client.post("/index", headers={"X-Admin-Token": settings.admin_token})
    assert response.status_code == 503
    assert response.json()["code"] == "artifact_access_denied"
    assert str(settings.artifact_directory) not in response.text
    assert "private-denied" not in response.text and settings.admin_token not in response.text


def test_chroma_failure_is_explicit_and_safe(admin_api, monkeypatch):
    client, services, settings = admin_api
    indexer = services.get_indexer()
    monkeypatch.setattr(indexer.store, "create_collection", Mock(side_effect=StoreError("C:/private/chroma")))
    response = client.post("/index", headers={"X-Admin-Token": settings.admin_token})
    assert response.status_code == 503
    assert response.json()["code"] == "chroma_unavailable"
    assert "private" not in response.text


@pytest.mark.integration
def test_real_2768_vectors_via_endpoint_in_temporary_database(tmp_path, monkeypatch):
    artifacts = Path(__file__).resolve().parents[2] / "data/vectorized/size_500_overlap_100"
    settings = AppSettings(artifact_directory=artifacts, persist_directory=tmp_path / "full_isolated_db",
                           report_path=tmp_path / "full_report.csv", collection_name="full_isolated",
                           allow_index=True, admin_token="unit-placeholder-for-isolated-index")
    services = ServiceContainer(settings)
    with TestClient(create_app(services), base_url="http://127.0.0.1", client=("127.0.0.1", 12345)) as client:
        headers = {"X-Admin-Token": settings.admin_token}
        first = client.post("/index", headers=headers)
        assert first.status_code == 200
        assert first.json()["vectors"] == 2768 and first.json()["verified"]
        before = services.store.read_records()
        for method in ("create_collection", "upsert_vectors", "update_metadata"):
            monkeypatch.setattr(services.store, method, Mock(side_effect=AssertionError("Pas de réécriture")))
        assert client.post("/index", headers=headers).status_code == 200
        after = services.store.read_records()
        assert len(after["ids"]) == len(set(after["ids"])) == 2768
        assert before["ids"] == after["ids"]
        assert before["documents"] == after["documents"]
        assert before["metadatas"] == after["metadatas"]
        assert (before["embeddings"] == after["embeddings"]).all()
        assert client.get("/health").json()["index_ready"]
        assert client.get("/stats").json()["source_documents"] == 30
