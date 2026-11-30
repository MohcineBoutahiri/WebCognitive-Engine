"""Client de consultation analytique, utilisant le transport local déjà validé."""
from urllib.parse import urlencode
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from frontend.api_client import APIClient, APIClientError


class AnalyticsSummary(BaseModel):
    model_config = ConfigDict(strict=True)
    documents: int = Field(ge=0)
    characters: int = Field(ge=0)
    mean_document_characters: float | None
    chunks: int | None = Field(ge=0)
    indexed_vectors: int | None = Field(ge=0)
    analyzed_tokens: int = Field(ge=0)


class AnalyticsReply(BaseModel):
    model_config = ConfigDict(strict=True)
    analytics_revision: str
    analytics_instance: str
    summary: AnalyticsSummary
    available_documents: list[dict]
    documents: list[dict]
    format_distribution: list[dict]
    chunk_statistics: dict | None
    chunk_histogram: list[dict]
    chunks_per_document: list[dict]
    keyword_frequencies: list[dict]
    theme_frequencies: list[dict]
    keyword_documents: list[dict]
    configurations: list[dict]
    warnings: list[str]
    provenance: dict[str, str]
    availability: dict = Field(default_factory=dict)
    applied_filters: dict = Field(default_factory=dict)
    top_documents_by_volume: list[dict] = Field(default_factory=list)


class AnalyticsClient:
    def __init__(self, client: APIClient):
        self.client = client

    def get_analytics(self, formats: list[str] | None = None, document_ids: list[str] | None = None,
                      keyword: str = "", top_n: int = 15) -> dict:
        params = {"keyword": keyword, "top_n": top_n}
        if formats is not None:
            params["formats"] = ",".join(formats)
        if document_ids is not None:
            params["document_ids"] = ",".join(document_ids)
        try:
            payload = self.client._request("GET", "/analytics?" + urlencode(params))
            if isinstance(payload, dict) and payload.get("analytics_revision") != "step7.3":
                raise APIClientError("Les analyses proviennent d'une ancienne version du serveur. Redémarrez le back-end corrigé et vérifiez l'API indiquée dans la barre latérale.", "analytics_version")
            return AnalyticsReply.model_validate(payload).model_dump()
        except APIClientError as error:
            if error.category == "analytics_version":
                raise
            raise APIClientError("Les analyses du corpus sont indisponibles. Vérifiez FastAPI et les artefacts documentaires, puis actualisez les analyses.", "analytics") from error
        except (ValidationError, TypeError) as error:
            raise APIClientError("Les analyses du corpus sont indisponibles. Vérifiez FastAPI et les artefacts documentaires, puis actualisez les analyses.",
                                 "analytics") from error
