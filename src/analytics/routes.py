"""Route de consultation uniquement ; aucun service de base vectorielle invoqué."""
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query, Request
from .analytics_service import AnalyticsService
from .corpus_analyzer import AnalyticsError

router = APIRouter()
ROOT = Path(__file__).resolve().parents[2]


@router.get("/analytics")
def analytics(request: Request, formats: str | None = Query(None, max_length=40),
              document_ids: str | None = Query(None, max_length=5000),
              keyword: str = Query("", max_length=100), top_n: int = Query(15, ge=1, le=50)) -> dict:
    """Métadonnées agrégées ; filtres séparés par virgule, aucun texte ou chemin local."""
    try:
        service = request.app.state.analytics
        return service.get_analytics(formats=formats.split(",") if formats else ([] if formats == "" else None),
                                     document_ids=document_ids.split(",") if document_ids else ([] if document_ids == "" else None),
                                     keyword=keyword, top_n=top_n)
    except ValueError as error:
        raise HTTPException(422, "Filtres analytiques invalides.") from error
    except AnalyticsError as error:
        raise HTTPException(503, str(error)) from error


def create_analytics(bundle: Path) -> AnalyticsService:
    """Construction sans lecture de fichier ; chargement au premier GET /analytics."""
    return AnalyticsService(ROOT / "data/processed", bundle)
