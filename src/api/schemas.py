"""Contrats JSON de l'API, validés par Pydantic."""

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class SearchRequest(BaseModel):
    """Question et limite de résultats ; champs inconnus refusés."""

    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=10000, strict=True)
    top_k: int = Field(default=5, ge=1, le=100, strict=True)

    @field_validator("query")
    @classmethod
    def non_empty_query(cls, value):
        """Refuse une question composée uniquement d'espaces."""
        if not value.strip():
            raise ValueError("Question vide")
        return value.strip()


class Passage(BaseModel):
    """Passage retrouvé, avec sa distance cosinus et sa provenance."""

    chunk_id: str
    document_id: str
    text: str
    source: str
    source_path: str
    format: str
    page: int | None
    pages: list[dict[str, Any]]
    sections: list[Any]
    metadata: dict[str, Any]
    start_char: int
    end_char: int
    distance: float = Field(allow_inf_nan=False)


class SearchResponse(BaseModel):
    """Liste de passages ; aucune réponse conversationnelle."""

    query: str
    total_results: int
    results: list[Passage]


class HealthResponse(BaseModel):
    """État du processus et disponibilité de la collection, sans chargement du modèle."""

    status: str
    index_ready: bool
    model_loaded: bool


class StatsResponse(BaseModel):
    """Statistiques réelles de la collection."""

    collection: str
    vectors: int
    source_documents: int
    dimension: int
    model: str | None
    distance: str
    state: str
    chunks_per_document: dict[str, int]


class IndexResponse(BaseModel):
    """Résumé d'une indexation explicitement autorisée."""

    status: str
    collection: str
    vectors: int
    documents: int
    dimension: int
    verified: bool
    model: str


class AskRequest(BaseModel):
    """Question RAG ; top_k borne le nombre de sources effectivement citées."""
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=4000, strict=True)
    top_k: int = Field(default=5, ge=1, le=20, strict=True)

    @field_validator("question")
    @classmethod
    def non_blank(cls, value):
        if not value.strip():
            raise ValueError("Question vide")
        return value.strip()


class RAGSource(BaseModel):
    """Source citée, obligatoirement issue du contexte transmis au modèle."""
    citation_id: str
    chunk_id: str
    document: str
    source_path: str
    page: int | None
    pages: list[dict[str, Any]]
    text: str


class AskResponse(BaseModel):
    """Réponse citée ou abstention explicite ; aucune confiance artificielle."""
    question: str
    answer: str
    sources: list[RAGSource]
    status: Literal["answered", "insufficient_evidence", "generation_rejected"]
    elapsed_seconds: float = Field(ge=0, allow_inf_nan=False)
    retrieval_seconds: float = Field(ge=0, allow_inf_nan=False)
    generation_seconds: float = Field(ge=0, allow_inf_nan=False)
