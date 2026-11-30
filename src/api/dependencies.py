"""Configuration locale et services partagés, sans indexation au démarrage."""

from collections import Counter
from dataclasses import dataclass, field
import os
from pathlib import Path
import secrets
from threading import RLock
from fastapi import HTTPException, Request
from src.database.chroma_store import ChromaStore, NotReadyError
from src.services.indexing_service import IndexingService
from src.services.search_service import SearchService
from src.vectorization.local_embedder import LocalEmbedder
from src.llm.ollama_client import OllamaClient
from src.services.rag_service import RAGService

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class AppSettings:
    """Chemins locaux et activation administrative explicite."""

    artifact_directory: Path = field(default_factory=lambda: ROOT / "data/vectorized/size_500_overlap_100")
    persist_directory: Path = field(default_factory=lambda: ROOT / "data/chroma_db")
    report_path: Path = field(default_factory=lambda: ROOT / "reports/step4_indexing_report.csv")
    collection_name: str = "webcognitive_500_100"
    dimension: int = 384
    batch_size: int = 256
    allow_index: bool = False
    admin_token: str = ""
    cache_folder: str | None = None
    llm_model: str = "llama3.2:latest"
    ollama_url: str = "http://127.0.0.1:11434"

    @classmethod
    def from_environment(cls):
        """Lit uniquement les réglages documentés, sans exposer les secrets."""
        try:
            return cls(artifact_directory=Path(os.environ.get("WEBCOGNITIVE_ARTIFACTS", ROOT / "data/vectorized/size_500_overlap_100")),
                       persist_directory=Path(os.environ.get("WEBCOGNITIVE_CHROMA_PATH", ROOT / "data/chroma_db")),
                       collection_name=os.environ.get("WEBCOGNITIVE_COLLECTION", "webcognitive_500_100"),
                       allow_index=os.environ.get("WEBCOGNITIVE_ALLOW_INDEX") == "1",
                       admin_token=os.environ.get("WEBCOGNITIVE_ADMIN_TOKEN", ""),
                       cache_folder=os.environ.get("WEBCOGNITIVE_MODEL_CACHE"),
                       llm_model=os.environ.get("WEBCOGNITIVE_LLM_MODEL", "llama3.2:latest"),
                       ollama_url=os.environ.get("WEBCOGNITIVE_OLLAMA_URL", "http://127.0.0.1:11434"))
        except (TypeError, ValueError) as error:
            raise ValueError(f"AppSettings.from_environment : {error}") from error


class ServiceContainer:
    """Conserve un client, un indexeur et un encodeur partagés par processus."""

    def __init__(self, settings, embedder=None):
        self.settings = settings
        self.store = None
        self.indexer = None
        self.searcher = None
        self.embedder = embedder
        self.rag = None
        self.lock = RLock()

    def get_indexer(self):
        """Ouvre la base à la demande, sans créer de collection ni indexer."""
        with self.lock:
            if self.indexer is None:
                self.store = ChromaStore(self.settings.persist_directory, self.settings.collection_name,
                                         self.settings.dimension, self.settings.batch_size)
                self.indexer = IndexingService(self.store, self.settings.artifact_directory, self.settings.report_path)
            return self.indexer

    def get_searcher(self):
        """Construit une seule fois l'encodeur du manifeste, chargé à la première recherche."""
        with self.lock:
            indexer = self.get_indexer()
            if self.searcher is None:
                manifest = indexer.load_manifest()
                self.embedder = self.embedder or LocalEmbedder(model_name=manifest["model"], dimension=manifest["dimension"],
                                                              offline=True, cache_folder=self.settings.cache_folder)
                self.searcher = SearchService(self.store, self.embedder, indexer.bundle_signature)
            return self.searcher

    def get_rag(self):
        """Partage le RAG ; aucun chargement ni téléchargement du LLM à la construction."""
        with self.lock:
            if self.rag is None:
                self.rag = RAGService(self.get_searcher(), OllamaClient(self.settings.llm_model, self.settings.ollama_url))
            return self.rag

    def stats(self):
        """Compte les sources à partir des métadonnées effectivement présentes."""
        with self.lock:
            self.get_indexer()
            metadata = self.store.collection_metadata()
            counts = Counter()
            total = self.store.count()
            for offset in range(0, total, self.store.batch_size):
                records = self.store.read_records(offset=offset, limit=self.store.batch_size)
                counts.update(item["document_id"] for item in records["metadatas"])
            return {"collection": self.store.collection_name, "vectors": total, "source_documents": len(counts),
                    "dimension": self.store.dimension, "model": metadata.get("wce_model"), "distance": "cosine",
                    "state": metadata.get("wce_state", "unindexed"), "chunks_per_document": dict(counts)}

    def close(self):
        """Libère le client à l'arrêt de l'application."""
        if self.store is not None:
            self.store.close()
            self.store = self.indexer = self.searcher = None
            self.rag = None


def get_services(request: Request):
    """Dépendance FastAPI remplaçable dans les tests."""
    return request.app.state.services


def require_local_admin(request: Request):
    """Refuse /index sans activation, secret et client local ; aucun proxy de confiance."""
    settings = request.app.state.services.settings
    if not settings.allow_index or len(settings.admin_token) < 16:
        raise HTTPException(status_code=403, detail="Indexation administrative désactivée")
    host = request.client.host if request.client else ""
    if host not in {"127.0.0.1", "::1"} or request.url.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise HTTPException(status_code=403, detail="Accès local requis")
    if request.headers.get("origin"):
        raise HTTPException(status_code=403, detail="Utiliser un client administratif local")
    token = request.headers.get("x-admin-token", "")
    if not secrets.compare_digest(token.encode("utf-8"), settings.admin_token.encode("utf-8")):
        raise HTTPException(status_code=403, detail="Jeton administratif invalide")
