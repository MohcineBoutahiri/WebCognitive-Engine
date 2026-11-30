import pytest
from fastapi.testclient import TestClient
from src.api.dependencies import AppSettings, ServiceContainer
from src.api.main import create_app


@pytest.fixture
def api(bundle, tmp_path, embedder):
    settings = AppSettings(artifact_directory=bundle, persist_directory=tmp_path / "api_chroma",
                           report_path=tmp_path / "api_report.csv", collection_name="api_temporary",
                           allow_index=True, admin_token="test-token-at-least-16-characters")
    services = ServiceContainer(settings, embedder=embedder)
    with TestClient(create_app(services), base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
                    raise_server_exceptions=False) as client:
        yield client, services, settings


def test_health_no_implicit_index_and_swagger(api):
    client, services, _ = api
    assert services.store is None
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["index_ready"] is False
    assert len(services.store.client.list_collections()) == 0
    assert client.get("/stats").status_code == 503
    assert client.get("/docs").status_code == 200
    assert set(client.get("/openapi.json").json()["paths"]) == {"/health", "/stats", "/search", "/index", "/ask", "/analytics"}


def test_index_stats_and_search(api):
    client, services, settings = api
    headers = {"X-Admin-Token": settings.admin_token}
    assert client.post("/index", headers=headers).status_code == 200
    assert client.post("/index", headers=headers).json()["vectors"] == 3
    assert client.get("/stats").json()["source_documents"] == 3
    assert client.get("/health").json()["index_ready"] is True
    result = client.post("/search", json={"query": "Sécurité", "top_k": 2})
    assert result.status_code == 200
    assert result.json()["total_results"] == 2
    assert result.json()["results"][0]["page"] == 1
    assert "distance" in result.json()["results"][0]
    assert "confidence" not in result.json()["results"][0]
    assert services.embedder.model.calls == 1


@pytest.mark.parametrize("body", [{"query": " "}, {"query": "q", "top_k": 0}, {"query": "q", "top_k": 101},
                                      {"query": "q", "top_k": True}, {"query": 42}, {"query": "q", "unknown": 1}])
def test_invalid_parameters(api, body):
    assert api[0].post("/search", json=body).status_code == 422


def test_admin_protection(api):
    client, _, settings = api
    assert client.post("/index").status_code == 403
    assert client.post("/index", headers={"X-Admin-Token": "wrong"}).status_code == 403
    assert client.post("/index", headers={"X-Admin-Token": settings.admin_token, "Origin": "https://example.org"}).status_code == 403
    assert client.post("/index", headers={"X-Admin-Token": settings.admin_token, "Host": "public.example.org"}).status_code == 403
    settings.allow_index = False
    assert client.post("/index", headers={"X-Admin-Token": settings.admin_token}).status_code == 403


def test_unavailable_and_unexpected_errors_are_sanitized(api, monkeypatch):
    client, services, settings = api
    response = client.post("/search", json={"query": "question"})
    assert response.status_code == 503
    assert "Traceback" not in response.text and "artifacts" not in response.text
    client.post("/index", headers={"X-Admin-Token": settings.admin_token})
    def unavailable(*args):
        raise RuntimeError("C:/private/model absent")
    monkeypatch.setattr(services.embedder, "encode_texts", unavailable)
    response = client.post("/search", json={"query": "question"})
    assert response.status_code == 503
    assert "private" not in response.text
    monkeypatch.setattr(services, "stats", unavailable)
    response = client.get("/stats")
    assert response.status_code == 500
    assert "private" not in response.text


def test_manifest_permission_denied_has_safe_diagnostic(api, monkeypatch):
    from pathlib import Path
    client, services, settings = api
    manifest_path = settings.artifact_directory / "manifest.json"
    original = Path.read_bytes
    def denied(path):
        if path == manifest_path:
            raise PermissionError(13, "Permission denied", str(path))
        return original(path)
    monkeypatch.setattr(Path, "read_bytes", denied)
    response = client.post("/search", json={"query": "ransomware", "top_k": 3})
    assert response.status_code == 503
    assert response.json()["code"] == "artifact_access_denied"
    assert str(manifest_path) not in response.text
    assert "Traceback" not in response.text
    assert services.embedder.model.calls == 0
    assert services.searcher is None


def test_manifest_invalid_is_not_hidden_by_collection(api):
    client, services, settings = api
    assert client.post("/index", headers={"X-Admin-Token": settings.admin_token}).status_code == 200
    (settings.artifact_directory / "manifest.json").write_text("{invalid", encoding="utf-8")
    assert client.get("/stats").json()["vectors"] == 3
    response = client.post("/search", json={"query": "ransomware"})
    assert response.status_code == 503
    assert "invalid" not in response.text
    assert services.embedder.model.calls == 0


def test_lazy_model_and_manifest_are_shared_without_reindexing(api, monkeypatch):
    from src.vectorization.local_embedder import LocalEmbedder
    client, services, settings = api
    assert client.post("/index", headers={"X-Admin-Token": settings.admin_token}).status_code == 200
    fake_model = services.embedder.model
    services.embedder = LocalEmbedder()
    loads, manifests = [], []
    def lazy_load():
        if services.embedder.model is None:
            loads.append(True)
            services.embedder.model = fake_model
        return services.embedder.model
    original_manifest = services.indexer.load_manifest
    def read_manifest():
        manifests.append(True)
        return original_manifest()
    def no_reindex():
        raise AssertionError("Une recherche ne doit pas réindexer")
    monkeypatch.setattr(services.embedder, "load_model", lazy_load)
    monkeypatch.setattr(services.indexer, "load_manifest", read_manifest)
    monkeypatch.setattr(services.indexer, "index_documents", no_reindex)
    assert client.get("/health").json()["model_loaded"] is False
    for _ in range(2):
        response = client.post("/search", json={"query": "ransomware", "top_k": 3})
        assert response.status_code == 200
        assert response.json()["total_results"] == 3
    assert client.get("/health").json()["model_loaded"] is True
    assert len(loads) == len(manifests) == 1


def test_dependency_failure_does_not_leak_details(api, monkeypatch):
    import sys
    from types import SimpleNamespace
    client, services, settings = api
    assert client.post("/index", headers={"X-Admin-Token": settings.admin_token}).status_code == 200
    services.embedder.model = None
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False)))
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    response = client.post("/search", json={"query": "ransomware"})
    assert response.status_code == 503
    assert "private" not in response.text and "Traceback" not in response.text


def test_manifest_access_failure_can_be_retried(api, monkeypatch):
    from src.services.indexing_service import ArtifactAccessError
    client, services, settings = api
    assert client.post("/index", headers={"X-Admin-Token": settings.admin_token}).status_code == 200
    original = services.indexer.load_manifest
    def denied():
        raise ArtifactAccessError("Lecture refusée simulée")
    monkeypatch.setattr(services.indexer, "load_manifest", denied)
    assert client.post("/search", json={"query": "ransomware"}).status_code == 503
    monkeypatch.setattr(services.indexer, "load_manifest", original)
    assert client.post("/search", json={"query": "ransomware"}).status_code == 200
