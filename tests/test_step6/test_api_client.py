from copy import deepcopy
import json
import logging
import httpx
import pytest
from frontend.api_client import APIClient, APIClientError


def test_request_body_and_no_administrative_header(reply_payload, monkeypatch):
    monkeypatch.setenv("WEBCOGNITIVE_ADMIN_TOKEN", "private-test-sentinel-never-use")
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=reply_payload)
    client = APIClient(transport=httpx.MockTransport(handler))
    result = client.ask("  " + reply_payload["question"] + "  ", 5)
    request = requests[0]
    assert request.method == "POST" and request.url.path == "/ask"
    assert json.loads(request.content) == {"question": reply_payload["question"], "top_k": 5}
    assert "x-admin-token" not in request.headers
    assert "private-test-sentinel" not in str(request.headers)
    assert result.answer == reply_payload["answer"] and result.sources[0].page == 9
    assert request.extensions["timeout"]["read"] == 180.0


def test_health_and_stats_use_only_existing_routes():
    paths = []
    def handler(request):
        paths.append(request.url.path)
        payload = {"status": "ok", "index_ready": True, "model_loaded": False} if request.url.path == "/health" else {
            "vectors": 2768, "source_documents": 30, "state": "complete"}
        return httpx.Response(200, json=payload)
    client = APIClient(transport=httpx.MockTransport(handler))
    assert client.check_health().index_ready
    assert client.get_stats().vectors == 2768
    assert paths == ["/health", "/stats"]


@pytest.mark.parametrize("payload", [{"vectors": "2768", "source_documents": 30, "state": "complete"},
                                    {"vectors": -1, "source_documents": 30, "state": "complete"},
                                    {"collection": 1, "vectors": 2768, "source_documents": 30, "state": "complete"},
                                    {}, []])
def test_stats_rejects_invalid_json_contract(payload):
    client = APIClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload)))
    with pytest.raises(APIClientError):
        client.get_stats()


def test_stats_rejects_non_json():
    client = APIClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="not json")))
    with pytest.raises(APIClientError):
        client.get_stats()


@pytest.mark.parametrize("url", ["https://example.org", "http://192.0.2.3", "http://user:secret@localhost:8000",
                                  "http://localhost:8000/?token=secret", "http://localhost:8000/index", "http://localhost:bad"])
def test_only_local_root_urls_without_credentials(url):
    with pytest.raises(APIClientError) as caught:
        APIClient(url)
    assert "secret" not in str(caught.value)


@pytest.mark.parametrize("timeout", [0, 2, 601, "nan", "inf", "private-sentinel"])
def test_timeout_configuration_is_bounded(timeout):
    with pytest.raises(APIClientError): APIClient(timeout=timeout)


@pytest.mark.parametrize("kind,category", [("timeout", "timeout"), ("connection", "connection"), ("json", "response"),
                                           ("http", "unavailable"), ("llm", "model"), ("access", "access")])
def test_failures_are_safe_and_never_retried(kind, category, caplog):
    calls = []
    def handler(request):
        calls.append(request)
        if kind == "timeout": raise httpx.ReadTimeout("private-sentinel", request=request)
        if kind == "connection": raise httpx.ConnectError("private-sentinel", request=request)
        if kind == "json": return httpx.Response(200, text="private-sentinel-not-json")
        code = {"llm": "llm_unavailable", "access": "artifact_access_denied"}.get(kind, "private-sentinel")
        return httpx.Response(503, json={"code": code, "detail": "C:/private-sentinel/model"})
    with caplog.at_level(logging.WARNING):
        with pytest.raises(APIClientError) as caught:
            APIClient(transport=httpx.MockTransport(handler)).ask("Sauvegardes ?")
    assert caught.value.category == category
    assert len(calls) == 1
    assert "private-sentinel" not in str(caught.value) and "private-sentinel" not in caplog.text


@pytest.mark.parametrize("kind", ["empty", "missing", "unknown_citation", "orphan", "duplicate", "time", "question", "page"])
def test_invalid_replies_are_not_displayed(reply_payload, kind):
    payload = deepcopy(reply_payload)
    if kind == "empty": payload["answer"] = " "
    if kind == "missing": del payload["generation_seconds"]
    if kind == "unknown_citation": payload["answer"] = "Une affirmation. [S99]"
    if kind == "orphan": payload["answer"] = "Une affirmation sans référence."
    if kind == "duplicate": payload["sources"] *= 2
    if kind == "time": payload["elapsed_seconds"] = -1
    if kind == "question": payload["question"] = "Une autre question ?"
    if kind == "page": payload["sources"][0]["page"] = True
    client = APIClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload)))
    with pytest.raises(APIClientError): client.ask(reply_payload["question"])


@pytest.mark.parametrize("status", ["insufficient_evidence", "generation_rejected"])
def test_abstentions_have_no_sources(reply_payload, status):
    reply_payload.update(status=status, answer="Les passages ne permettent pas de répondre.", sources=[])
    client = APIClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=reply_payload)))
    assert client.ask(reply_payload["question"]).sources == []


@pytest.mark.parametrize("question,k", [(" ", 5), (None, 5), ("x" * 4001, 5), ("q", 0), ("q", 21), ("q", True)])
def test_invalid_input_never_reaches_server(question, k):
    def no_request(request): raise AssertionError("Aucun appel HTTP attendu")
    with pytest.raises(APIClientError):
        APIClient(transport=httpx.MockTransport(no_request)).ask(question, k)
