import httpx
import pytest
from src.llm.ollama_client import OllamaClient, OllamaError


def client_for(handler):
    return OllamaClient(transport=httpx.MockTransport(handler))


def test_connection_and_generation():
    def handler(request):
        if request.url.path == "/api/tags": return httpx.Response(200, json={"models": [{"name": "llama3.2:latest"}]})
        if request.url.path == "/api/generate": return httpx.Response(200, json={"done": True})
        return httpx.Response(200, json={"done": True, "message": {"content": "Réponse"}})
    client = client_for(handler)
    assert client.check_connection()
    assert client.load_model()
    assert client.generate([{"role": "user", "content": "question"}]) == "Réponse"


@pytest.mark.parametrize("kind", ["missing", "timeout", "network", "empty", "format", "length"])
def test_ollama_failures(kind):
    def handler(request):
        if kind == "timeout": raise httpx.ReadTimeout("délai")
        if kind == "network": raise httpx.ConnectError("service arrêté")
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [] if kind == "missing" else [{"name": "llama3.2:latest"}]})
        if kind == "format": return httpx.Response(200, json={"done": True})
        return httpx.Response(200, json={"done": True, "done_reason": "length" if kind == "length" else "stop", "message": {"content": ""}})
    with pytest.raises(OllamaError): client_for(handler).generate([])


@pytest.mark.parametrize("url", ["https://example.org", "http://192.168.1.2:11434", "http://user:pass@localhost:11434"])
def test_cloud_or_credentials_refused(url):
    with pytest.raises(ValueError): OllamaClient(base_url=url)
