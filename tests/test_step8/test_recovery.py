"""Recette HTTP/widgets sur copie : panne Ollama simulée, arrêt et reprise API."""
import shutil
from pathlib import Path
import httpx
import pytest
from streamlit.testing.v1 import AppTest
from src.api.dependencies import AppSettings, ServiceContainer
from src.llm.ollama_client import OllamaClient
from src.services.rag_service import RAGService
from scripts.validate_index_endpoint import local_server
from scripts.validate_step6 import protected_fingerprints

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.integration
def test_http_dashboard_ollama_failure_and_api_restart(tmp_path, monkeypatch):
    before = protected_fingerprints()
    copy = tmp_path / "chroma"
    shutil.copytree(ROOT / "data/chroma_db", copy)
    settings = AppSettings(persist_directory=copy, report_path=tmp_path / "index.csv")
    # Seule la recherche de ce scénario de panne est simulée ; vraies lectures
    # Chroma, vrais sockets FastAPI, vrais widgets et vrai traitement OllamaClient.
    class Search:
        def semantic_search(self, question, count):
            return [{"chunk_id": "fixture", "document_id": "fixture", "source": "fixture.txt",
                     "source_path": "txt/fixture.txt", "format": "txt", "page": None, "pages": [],
                     "start_char": 0, "end_char": 90, "distance": 0.01,
                     "text": "Les sauvegardes isolées doivent être testées régulièrement pour protéger les données."}]
    def unavailable(request):
        raise httpx.ConnectError("simulated Ollama unavailable", request=request)
    services = ServiceContainer(settings)
    services.rag = RAGService(Search(), OllamaClient(transport=httpx.MockTransport(unavailable)))
    with local_server(services) as url:
        monkeypatch.setenv("WEBCOGNITIVE_API_URL", url)
        with httpx.Client(base_url=url, trust_env=False, timeout=15) as client:
            assert client.get("/health").json()["index_ready"]
            failed = client.post("/ask", json={"question": "Comment protéger les sauvegardes ?", "top_k": 5})
            assert failed.status_code == 503
            assert "simulated" not in failed.text
            assert client.post("/index").status_code == 403
        app = AppTest.from_file(ROOT / "frontend/app.py").run(timeout=30)
        app.chat_input[0].set_value("Comment protéger les sauvegardes ?").run(timeout=30)
        assert not app.exception and app.error
        app.sidebar.radio[0].set_value("Dashboard").run(timeout=30)
        assert not app.exception and app.metric[0].value == "30"
        assert len(app.get("download_button")) == 8
        next(b for b in app.button if b.label == "Actualiser les analyses").click().run(timeout=30)
        assert not app.exception and app.metric[1].value == "2 768"
    offline = AppTest.from_file(ROOT / "frontend/app.py").run(timeout=30)
    assert not offline.exception and offline.chat_input[0].disabled
    # Nouveau processus logique et nouvelle instance analytique après arrêt.
    with local_server(ServiceContainer(settings)) as restarted:
        monkeypatch.setenv("WEBCOGNITIVE_API_URL", restarted)
        recovered = AppTest.from_file(ROOT / "frontend/app.py").run(timeout=30)
        assert not recovered.exception and not recovered.chat_input[0].disabled
        recovered.sidebar.radio[0].set_value("Dashboard").run(timeout=30)
        assert recovered.metric[0].value == "30" and not recovered.exception
    assert before == protected_fingerprints()
