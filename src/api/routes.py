"""Routes REST synchrones : les opérations bloquantes utilisent le pool FastAPI."""

from fastapi import APIRouter, Depends
from src.api.dependencies import get_services, require_local_admin
from src.api.schemas import HealthResponse, StatsResponse, SearchRequest, SearchResponse, IndexResponse, AskRequest, AskResponse
from src.database.chroma_store import NotReadyError

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health(services=Depends(get_services)):
    """Confirme que l'API répond et indique séparément si l'index est prêt."""
    ready = False
    try:
        with services.lock:
            services.get_indexer()
            metadata = services.store.collection_metadata()
            ready = metadata.get("wce_state") == "complete" and services.store.count() == metadata.get("wce_expected")
    except NotReadyError:
        pass
    return {"status": "ok", "index_ready": ready,
            "model_loaded": services.embedder is not None and services.embedder.model is not None}


@router.get("/stats", response_model=StatsResponse)
def stats(services=Depends(get_services)):
    """Retourne les compteurs de la collection réelle."""
    return services.stats()


@router.post("/search", response_model=SearchResponse)
def search(body: SearchRequest, services=Depends(get_services)):
    """Retourne les passages voisins, sans génération de réponse."""
    with services.lock:
        results = services.get_searcher().semantic_search(body.query, body.top_k)
    return {"query": body.query, "total_results": len(results), "results": results}


@router.post("/index", response_model=IndexResponse, dependencies=[Depends(require_local_admin)])
def index(services=Depends(get_services)):
    """Déclenche explicitement l'indexation des artefacts locaux configurés."""
    with services.lock:
        return services.get_indexer().index_documents()


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, services=Depends(get_services)):
    """Génère localement une réponse sur passages retenus, ou s'abstient."""
    with services.lock:
        return services.get_rag().answer_question(body.question, body.top_k)
