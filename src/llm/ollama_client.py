"""API Ollama locale avec délais, format structuré et aucun téléchargement implicite."""

from urllib.parse import urlparse
import logging
import re
import httpx

LOGGER = logging.getLogger("step5")


class OllamaError(RuntimeError):
    """Service, modèle ou réponse Ollama indisponible."""


class OllamaClient:
    """Accède uniquement à une adresse de boucle locale, sans proxy ni redirection."""

    def __init__(self, model="llama3.2:latest", base_url="http://127.0.0.1:11434", timeout=180,
                 temperature=0.0, max_tokens=500, transport=None):
        url = urlparse(base_url)
        if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"} or url.username or url.password:
            raise ValueError("OllamaClient : URL HTTP locale sans identifiants requise")
        if timeout <= 0 or not 0 <= temperature <= 2 or type(max_tokens) is not int or max_tokens < 1:
            raise ValueError("OllamaClient : paramètres de génération invalides")
        self.model, self.base_url = model, base_url
        self.timeout, self.temperature, self.max_tokens = timeout, temperature, max_tokens
        self.transport = transport

    def _request(self, method, endpoint, payload=None):
        try:
            with httpx.Client(base_url=self.base_url, timeout=self.timeout, trust_env=False, follow_redirects=False, transport=self.transport) as client:
                response = client.request(method, endpoint, json=payload)
                response.raise_for_status()
                return response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise OllamaError(f"OllamaClient.{endpoint} [{self.model}] : service arrêté, modèle absent, délai ou format invalide : {error}") from error

    def check_connection(self):
        """Retourne vrai uniquement si le service répond avec sa liste de modèles."""
        self.list_models()
        return True

    def list_models(self):
        """Liste les modèles réellement installés ; ne télécharge rien."""
        try:
            response = self._request("GET", "/api/tags")
            models = response["models"]
            if not isinstance(models, list) or any(not isinstance(m.get("name"), str) for m in models):
                raise ValueError("Liste de modèles invalide")
            return models
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise OllamaError(f"OllamaClient.list_models : {error}") from error

    def load_model(self):
        """Vérifie la présence puis précharge le modèle existant, sans pull."""
        if self.model not in {m["name"] for m in self.list_models()}:
            raise OllamaError(f"OllamaClient.load_model : modèle local absent : {self.model}")
        response = self._request("POST", "/api/generate", {"model": self.model, "prompt": "", "stream": False})
        if response.get("done") is not True:
            raise OllamaError("OllamaClient.load_model : chargement incomplet")
        return True

    def generate(self, messages):
        """Génère une réponse JSON structurée avec le modèle local choisi."""
        if self.model not in {m["name"] for m in self.list_models()}:
            raise OllamaError(f"OllamaClient.generate : modèle absent : {self.model}")
        LOGGER.info("[INFO] OllamaClient.generate [%s]", self.model)
        identifiers = list(dict.fromkeys(re.findall(r"(?m)^(E[1-9][0-9]*) \(S[1-9][0-9]*\):",messages[-1]["content"]))) if messages else []
        items = {"type":"string", "enum":identifiers} if identifiers else {"type":"string", "pattern":"^E[1-9][0-9]*$"}
        response = self._request("POST", "/api/chat", {
            "model": self.model, "messages": messages, "stream": False,
            "format": {"type": "object", "properties": {
                        "selections": {"type": "array", "items": items, "maxItems": 3},
                        "insufficient": {"type": "boolean"}},
                       "required": ["selections", "insufficient"], "additionalProperties": False},
            "options": {"temperature": self.temperature, "num_predict": self.max_tokens, "num_ctx": 4096, "seed": 42},
        })
        return self.check_response(response)

    def check_response(self, response):
        """Refuse réponse vide, format inattendu et génération interrompue."""
        try:
            if response.get("done") is not True or response.get("done_reason") == "length":
                raise ValueError("Génération incomplète ou limite atteinte")
            content = response["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Réponse vide")
            return content
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise OllamaError(f"OllamaClient.check_response : {error}") from error
