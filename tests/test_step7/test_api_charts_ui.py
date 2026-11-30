import json
from pathlib import Path
from unittest.mock import Mock
import httpx
import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest
from frontend.analytics_client import AnalyticsClient
from frontend.api_client import APIClient, APIClientError, Health, Stats
from frontend.chart_components import ChartComponents
from frontend.dashboard import fetch_analytics
from src.api.main import create_app

APP = Path(__file__).resolve().parents[2] / "frontend/app.py"


def test_analytics_api_does_not_open_database(analytics_service):
    app = create_app()
    app.state.analytics = analytics_service
    services = app.state.services
    services.get_indexer = Mock(side_effect=AssertionError("ChromaDB ne doit pas être ouvert"))
    with TestClient(app) as client:
        response = client.get("/analytics", params={"formats": "PDF", "keyword": "sauvegarde"})
        assert response.status_code == 200
        data = response.json()
        assert data["summary"]["documents"] == 1 and data["summary"]["chunks"] == 2
        assert not any(key in response.text for key in ("cleaned_text", "source_path", str(APP.parent)))
        assert client.get("/analytics?formats=EXE").status_code == 422
        assert client.get("/analytics?document_ids=unknown").status_code == 422
        assert client.get("/analytics?top_n=999").status_code == 422
        assert client.get("/analytics?formats=").json()["summary"]["documents"] == 0
        assert client.post("/index").status_code == 403
    services.get_indexer.assert_not_called()


def test_analytics_failure_does_not_break_health(analytics_service, analytics_data):
    app = create_app(); app.state.analytics = analytics_service
    for p in analytics_data[0].glob("*.json"): p.unlink()
    # A fake index state isolates /health from any database access.
    services = app.state.services
    services.get_indexer = Mock()
    services.store = Mock()
    services.store.collection_metadata.return_value = {"wce_state": "complete", "wce_expected": 3}
    services.store.count.return_value = 3
    with TestClient(app) as client:
        assert client.get("/analytics").status_code == 503
        assert client.get("/health").json()["index_ready"] is True


def test_analytics_http_client_query_and_no_secrets(analytics_service):
    def handle(request):
        assert request.method == "GET" and request.url.path == "/analytics"
        assert request.url.params["formats"] == "PDF"
        assert "X-Admin-Token" not in request.headers
        return httpx.Response(200, json=analytics_service.get_analytics(formats=["PDF"]))
    client = AnalyticsClient(APIClient(transport=httpx.MockTransport(handle)))
    assert client.get_analytics(formats=["PDF"])["summary"]["documents"] == 1


@pytest.mark.parametrize("payload", [{}, {"summary": "bad"}])
def test_client_rejects_malformed_analytics(payload):
    client = AnalyticsClient(APIClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload))))
    with pytest.raises(APIClientError, match="analyses"): client.get_analytics()


@pytest.mark.parametrize("kind", ["formats", "volumes", "document_bars", "chunk_histogram", "keywords", "configurations"])
def test_plotly_figures_match_real_values(analytics_service, kind):
    data = analytics_service.get_analytics()
    keys = {"formats": "format_distribution", "volumes": "format_distribution", "document_bars": "chunks_per_document",
            "chunk_histogram": "chunk_histogram", "keywords": "keyword_frequencies", "configurations": "configurations"}
    fig = getattr(ChartComponents(), kind)(data[keys[kind]])
    assert fig.data and fig.layout.meta["accessible_title"]
    if kind == "formats": assert sum(fig.data[0].values) == 2
    if kind == "chunk_histogram": assert sum(fig.data[0].y) == 3 and fig.data[0].type == "histogram"
    assert json.loads(fig.to_json())["layout"]["font"]["size"] >= 12


@pytest.fixture
def dashboard_client(monkeypatch, analytics_service):
    client = Mock()
    client.base_url = "http://127.0.0.1:8000"; client.timeout = 180.
    client.check_health.return_value = Health(status="ok", index_ready=True, model_loaded=False)
    client.get_stats.return_value = Stats(collection="webcognitive_500_100", vectors=3, source_documents=2, state="complete")
    monkeypatch.setattr(APIClient, "from_environment", lambda: client)
    def fetch(base_url, timeout, formats=None, document_ids=None, keyword="", top_n=15):
        return analytics_service.get_analytics(list(formats) if formats is not None else None,
                                              list(document_ids) if document_ids is not None else None, keyword, top_n)
    fetch.clear = lambda: None
    monkeypatch.setattr("frontend.dashboard.fetch_analytics", fetch)
    return client


def test_navigation_filters_reset_and_chat_preserved(dashboard_client):
    app = AppTest.from_file(APP).run()
    assert not app.exception and app.chat_input
    app.session_state["wce_messages"] = [{"role": "user", "content": "Question conservée"}]
    app.sidebar.radio[0].set_value("Dashboard").run()
    assert not app.exception and not app.chat_input
    assert any(m.label == "Documents" and m.value == "2" for m in app.metric)
    app.multiselect[0].set_value(["PDF"])
    app.text_input[0].set_value("sauvegarde")
    next(b for b in app.button if b.label == "Appliquer les filtres").click().run()
    assert not app.exception and app.metric[0].value == "1"
    next(b for b in app.button if b.label == "Réinitialiser les filtres").click().run()
    assert not app.exception and app.metric[0].value == "2"
    assert app.text_input[0].value == "" and app.multiselect[0].value == ["PDF", "HTML", "DOCX", "TXT"]
    app.sidebar.radio[0].set_value("Assistant IA").run()
    assert not app.exception and app.chat_input
    assert app.session_state["wce_messages"][0]["content"] == "Question conservée"
    dashboard_client.ask.assert_not_called()


def test_dashboard_error_leaves_chat_accessible(dashboard_client, monkeypatch):
    def fail(*args, **kwargs): raise APIClientError("Les analyses sont indisponibles.", "analytics")
    fail.clear = lambda: None
    monkeypatch.setattr("frontend.dashboard.fetch_analytics", fail)
    app = AppTest.from_file(APP).run()
    app.sidebar.radio[0].set_value("Dashboard").run()
    assert not app.exception and app.error
    app.sidebar.radio[0].set_value("Assistant IA").run()
    assert not app.exception and not app.chat_input[0].disabled


def test_empty_filter_state_is_not_a_plotly_error(dashboard_client):
    app = AppTest.from_file(APP).run()
    app.sidebar.radio[0].set_value("Dashboard").run()
    app.multiselect[0].set_value([])
    next(b for b in app.button if b.label == "Appliquer les filtres").click().run()
    assert not app.exception and app.metric[0].value == "0"
    assert any("Aucun document" in i.value for i in app.info)


def test_volume_chart_unit_and_order(analytics_service):
    payload = analytics_service.get_analytics()
    fig = ChartComponents().document_bars(payload["top_documents_by_volume"], "characters")
    assert "caractères" in fig.layout.xaxis.title.text
    assert sum(fig.data[0].x) == payload["summary"]["characters"]


def test_empty_keyword_result_explains_active_filter(dashboard_client):
    app = AppTest.from_file(APP).run()
    app.sidebar.radio[0].set_value("Dashboard").run()
    app.text_input[0].set_value("introuvablexyz")
    next(b for b in app.button if b.label == "Appliquer les filtres").click().run()
    assert not app.exception
    assert any("Filtre lexical actif : introuvablexyz" in t.value for t in app.text)
    assert any("Aucun terme ne correspond" in i.value for i in app.info)
    next(b for b in app.button if b.label == "Réinitialiser les filtres").click().run()
    assert not app.exception and app.text_input[0].value == ""
    assert not any("Aucun terme ne correspond" in i.value for i in app.info)


def test_filters_and_source_limit_survive_navigation(dashboard_client):
    app = AppTest.from_file(APP).run()
    app.slider[0].set_value(9).run()
    app.sidebar.radio[0].set_value("Dashboard").run()
    app.multiselect[0].set_value(["PDF"])
    app.text_input[0].set_value("sauvegarde")
    next(b for b in app.button if b.label == "Appliquer les filtres").click().run()
    app.sidebar.radio[0].set_value("Assistant IA").run()
    assert app.slider[0].value == 9
    app.sidebar.radio[0].set_value("Dashboard").run()
    assert not app.exception
    assert app.multiselect[0].value == ["PDF"]
    assert app.text_input[0].value == "sauvegarde"
    assert app.metric[0].value == "1"


def test_dashboard_reuses_default_and_refresh_reads_again(dashboard_client, monkeypatch):
    import frontend.dashboard as dashboard
    original = dashboard.fetch_analytics
    fetch = Mock(wraps=original)
    monkeypatch.setattr(dashboard, "fetch_analytics", fetch)
    app = AppTest.from_file(APP).run()
    app.sidebar.radio[0].set_value("Dashboard").run()
    assert fetch.call_count == 1
    app.run()
    assert fetch.call_count == 1
    next(b for b in app.button if b.label == "Actualiser les analyses").click().run()
    assert not app.exception and fetch.call_count == 2
    assert len(app.tabs) == 4
    assert len(app.get("plotly_chart")) == 8
    assert len(app.get("download_button")) == 8


def test_verified_vectors_global_filtered_and_refresh(dashboard_client, analytics_service):
    dashboard_client.get_stats.return_value = Stats(collection="webcognitive_500_100", vectors=2768,
                                                    source_documents=30, state="complete")
    app = AppTest.from_file(APP).run()
    app.sidebar.radio[0].set_value("Dashboard").run()
    assert not app.exception
    chars = str(analytics_service.get_analytics()["summary"]["characters"])
    assert [m.value for m in app.metric[:4]] == ["2", "3", "2 768", chars]
    calls = dashboard_client.get_stats.call_count
    app.run()
    assert dashboard_client.get_stats.call_count == calls
    app.multiselect[0].set_value(["PDF"])
    next(b for b in app.button if b.label == "Appliquer les filtres").click().run()
    assert app.metric[0].value == "1" and app.metric[2].value == "2 768"
    assert dashboard_client.get_stats.call_count == calls
    dashboard_client.get_stats.return_value = Stats(collection="webcognitive_500_100", vectors=3000,
                                                    source_documents=30, state="complete")
    next(b for b in app.button if b.label == "Actualiser les analyses").click().run()
    assert not app.exception and app.metric[2].value == "3 000"
    assert dashboard_client.get_stats.call_count == calls + 1
    assert len(app.get("download_button")) == 8


@pytest.mark.parametrize("state,collection", [("building", "webcognitive_500_100"),
                                            ("complete", "other_collection"), ("complete", None)])
def test_unverified_index_keeps_other_kpis(dashboard_client, analytics_service, state, collection):
    dashboard_client.get_stats.return_value = Stats(collection=collection, vectors=2768,
                                                    source_documents=30, state=state)
    app = AppTest.from_file(APP).run()
    app.sidebar.radio[0].set_value("Dashboard").run()
    assert not app.exception
    assert app.metric[2].value == "Non disponible"
    chars = str(analytics_service.get_analytics()["summary"]["characters"])
    assert [app.metric[i].value for i in [0, 1, 3]] == ["2", "3", chars]


def test_unavailable_stats_are_bounded_and_refresh_recovers(dashboard_client):
    dashboard_client.get_stats.side_effect = APIClientError("Indisponible", "timeout")
    app = AppTest.from_file(APP).run()
    app.sidebar.radio[0].set_value("Dashboard").run()
    assert not app.exception and app.metric[2].value == "Non disponible"
    calls = dashboard_client.get_stats.call_count
    app.run()
    assert dashboard_client.get_stats.call_count == calls
    dashboard_client.get_stats.side_effect = None
    dashboard_client.get_stats.return_value = Stats(collection="webcognitive_500_100", vectors=2768,
                                                    source_documents=30, state="complete")
    next(b for b in app.button if b.label == "Actualiser les analyses").click().run()
    assert app.metric[2].value == "2 768"
