from copy import deepcopy
import httpx
import pytest
from streamlit.testing.v1 import AppTest
from frontend.api_client import APIClient, APIClientError
from frontend.analytics_client import AnalyticsClient
from frontend.dashboard import fetch_analytics
from pathlib import Path


@pytest.mark.parametrize("revision", [None, "old-version"])
def test_old_backend_is_explicitly_rejected(analytics_service, revision):
    payload = analytics_service.get_analytics()
    if revision is None: payload.pop("analytics_revision")
    else: payload["analytics_revision"] = revision
    client = AnalyticsClient(APIClient(transport=httpx.MockTransport(lambda r: httpx.Response(200,json=payload))))
    with pytest.raises(APIClientError) as error: client.get_analytics()
    assert error.value.category == "analytics_version"
    assert "ancienne version" in str(error.value)


def test_refresh_does_not_reuse_degraded_http_payload(analytics_service, monkeypatch):
    responses = []
    normal = analytics_service.get_analytics()
    degraded = deepcopy(normal)
    degraded["summary"]["chunks"] = None
    degraded["warnings"] = ["Accès refusé"]
    def handler(request):
        responses.append(str(request.url))
        return httpx.Response(200,json=degraded if len(responses)==1 else normal)
    original = APIClient
    monkeypatch.setattr("frontend.dashboard.APIClient", lambda url,timeout: original(url,timeout,transport=httpx.MockTransport(handler)))
    assert fetch_analytics("http://127.0.0.1:8000",180)["summary"]["chunks"] is None
    assert fetch_analytics("http://127.0.0.1:8000",180)["summary"]["chunks"] == 3
    assert len(responses) == 2


def test_service_instances_are_distinguishable(analytics_service, analytics_data):
    from src.analytics import AnalyticsService
    first = analytics_service.get_analytics()
    second = AnalyticsService(*analytics_data).get_analytics()
    assert first["analytics_revision"] == second["analytics_revision"] == "step7.3"
    assert first["analytics_instance"] != second["analytics_instance"]
    assert analytics_service.get_analytics()["analytics_instance"] == first["analytics_instance"]
