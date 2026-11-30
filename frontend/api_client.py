"""Client local et contrats de transport, sans import du back-end ni accès aux données."""
import logging
import math
import os
import re
from typing import Any, Literal
from urllib.parse import urlparse
import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

LOGGER = logging.getLogger("step6")


class APIClientError(RuntimeError):
    """Message public prédéfini ; aucune réponse HTTP brute dans l'interface."""
    def __init__(self, message, category="unavailable"):
        super().__init__(message)
        self.category = category


class Source(BaseModel):
    """Source transmise par /ask ; aucune citation ou page synthétisée."""
    model_config = ConfigDict(strict=True, extra="ignore")
    citation_id: str = Field(pattern=r"^S[1-9]\d*$")
    chunk_id: str = Field(min_length=1)
    document: str = Field(min_length=1)
    source_path: str
    page: int | None = Field(ge=1)
    pages: list[dict[str, Any]]
    text: str = Field(min_length=1)


class RAGReply(BaseModel):
    """Contrat HTTP vérifié localement, sans charger FastAPI ou le modèle."""
    model_config = ConfigDict(strict=True, extra="ignore")
    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)
    sources: list[Source]
    status: Literal["answered", "insufficient_evidence", "generation_rejected"]
    elapsed_seconds: float = Field(ge=0, allow_inf_nan=False)
    retrieval_seconds: float = Field(ge=0, allow_inf_nan=False)
    generation_seconds: float = Field(ge=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def check_references(self):
        if not self.answer.strip() or not self.question.strip():
            raise ValueError("Réponse vide")
        identifiers = [source.citation_id for source in self.sources]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("Références dupliquées")
        citations = set(re.findall(r"\[(S\d+)\]", self.answer))
        if self.status == "answered":
            if not identifiers or citations != set(identifiers):
                raise ValueError("Citations et sources incohérentes")
        elif self.sources or citations:
            raise ValueError("Abstention avec références")
        return self


class Health(BaseModel):
    model_config = ConfigDict(strict=True)
    status: Literal["ok"]
    index_ready: bool
    model_loaded: bool


class Stats(BaseModel):
    model_config = ConfigDict(strict=True, extra="ignore")
    collection: str | None = None
    vectors: int = Field(ge=0)
    source_documents: int = Field(ge=0)
    state: str


class APIClient:
    """Trois opérations HTTP autorisées, avec délais bornés et sans proxy."""
    def __init__(self, base_url="http://127.0.0.1:8000", timeout=180.0, transport=None):
        try:
            url = urlparse(base_url)
            if (url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}
                    or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment):
                raise ValueError("URL locale requise")
            if url.port is not None and not 1 <= url.port <= 65535:
                raise ValueError("Port incorrect")
            timeout = float(timeout)
            if not math.isfinite(timeout) or not 5 <= timeout <= 600:
                raise ValueError("Délai incorrect")
        except (ValueError, TypeError, AttributeError) as error:
            raise APIClientError("La configuration de connexion est incorrecte. Vérifiez l’URL locale et le délai du front-end.",
                                 "configuration") from error
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.transport = transport

    @classmethod
    def from_environment(cls):
        return cls(os.environ.get("WEBCOGNITIVE_API_URL", "http://127.0.0.1:8000"),
                   os.environ.get("WEBCOGNITIVE_API_TIMEOUT", "180"))

    def _request(self, method, path, payload=None, quick=False):
        try:
            timeout = httpx.Timeout(3.0 if quick else self.timeout, connect=3.0, write=10.0, pool=3.0)
            with httpx.Client(base_url=self.base_url, timeout=timeout, trust_env=False,
                              follow_redirects=False, transport=self.transport) as client:
                response = client.request(method, path, json=payload)
            if response.status_code != 200:
                category = "unavailable"
                message = "Le moteur est indisponible. Vérifiez FastAPI, son index et Ollama."
                try:
                    body = response.json()
                    code = body.get("code") if isinstance(body, dict) else None
                except ValueError:
                    code = None
                if code == "llm_unavailable":
                    category, message = "model", "Le modèle local est indisponible. Vérifiez qu’Ollama est démarré."
                elif code == "artifact_access_denied":
                    category, message = "access", "Le moteur ne peut pas lire ses documents. Vérifiez les droits du compte qui lance FastAPI."
                elif response.status_code == 422:
                    category, message = "question", "La question n’a pas été acceptée. Vérifiez son contenu et le nombre de sources demandé."
                LOGGER.warning("HTTP %s %s : status=%s, catégorie=%s", method, path, response.status_code, category)
                raise APIClientError(message, category)
            return response.json()
        except httpx.TimeoutException as error:
            LOGGER.warning("Délai HTTP dépassé : %s", path)
            raise APIClientError("Le moteur local met trop de temps à répondre. Patientez un moment avant de réessayer ; il peut encore traiter la demande.", "timeout") from error
        except httpx.HTTPError as error:
            LOGGER.warning("Connexion HTTP indisponible : %s", path)
            raise APIClientError("Le serveur WebCognitive est indisponible. Vérifiez que FastAPI est démarré.", "connection") from error
        except ValueError as error:
            LOGGER.warning("Réponse HTTP non JSON : %s", path)
            raise APIClientError("Le serveur a renvoyé une réponse illisible. Réessayez ou vérifiez FastAPI.", "response") from error

    def _validate(self, model, payload):
        try:
            return model.model_validate(payload)
        except (ValidationError, TypeError) as error:
            LOGGER.warning("Contrat de réponse HTTP non respecté : %s", model.__name__)
            raise APIClientError("La réponse reçue est incomplète ou ses références sont incohérentes. Aucune réponse non vérifiée n’est affichée.", "response") from error

    def check_health(self):
        return self._validate(Health, self._request("GET", "/health", quick=True))

    def get_stats(self):
        return self._validate(Stats, self._request("GET", "/stats", quick=True))

    def ask(self, question, top_k=5):
        if not isinstance(question, str) or not question.strip() or len(question) > 4000:
            raise APIClientError("Écrivez une question de 1 à 4 000 caractères.", "question")
        if type(top_k) is not int or not 1 <= top_k <= 20:
            raise APIClientError("Choisissez entre 1 et 20 sources maximum.", "question")
        question = question.strip()
        reply = self._validate(RAGReply, self._request("POST", "/ask", {"question": question, "top_k": top_k}))
        if reply.question != question or len(reply.sources) > top_k:
            raise APIClientError("La réponse reçue ne correspond pas à votre demande. Réessayez.", "response")
        return reply
