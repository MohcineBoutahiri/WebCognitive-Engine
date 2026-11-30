"""Application FastAPI ; l'import ne charge aucun modèle et n'indexe rien."""

from contextlib import asynccontextmanager
import logging
import getpass
import os
import sys
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from src.api.dependencies import AppSettings, ServiceContainer
from src.api.routes import router
from src.database.chroma_store import NotReadyError, StoreError
from src.services.indexing_service import ArtifactError, ArtifactAccessError, IndexingError
from src.services.search_service import ModelUnavailableError
from src.llm.ollama_client import OllamaError

LOGGER = logging.getLogger("step4")


def configure_logging():
    """Active console et journal fichier une seule fois."""
    if LOGGER.handlers:
        return
    directory = Path(__file__).resolve().parents[2] / "logs"
    directory.mkdir(exist_ok=True)
    LOGGER.setLevel(logging.INFO)
    for handler in (logging.StreamHandler(), logging.FileHandler(directory / "step4.log", encoding="utf-8")):
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        LOGGER.addHandler(handler)
    LOGGER.propagate = False
    rag_logger = logging.getLogger("step5")
    if not rag_logger.handlers:
        rag_logger.setLevel(logging.INFO)
        for handler in (logging.StreamHandler(), logging.FileHandler(directory / "step5.log", encoding="utf-8")):
            handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
            rag_logger.addHandler(handler)
        rag_logger.propagate = False


def create_app(services=None):
    """Construit une application injectable, avec services partagés et erreurs HTTP sobres."""
    container = services if services is not None else ServiceContainer(AppSettings.from_environment())

    @asynccontextmanager
    async def lifespan(application):
        configure_logging()
        LOGGER.info("[INFO] API démarrage : pid=%s python=%s prefix=%s utilisateur_env=%s",
                    os.getpid(), sys.executable, sys.prefix, getpass.getuser())
        try:
            yield
        finally:
            container.close()

    application = FastAPI(title="WebCognitive Engine — Étape 4", version="0.4.0", lifespan=lifespan)
    application.state.services = container
    application.include_router(router)
    from src.analytics.routes import router as analytics_router, create_analytics
    settings = getattr(container, "settings", None)
    application.state.analytics = create_analytics(getattr(settings, "artifact_directory", AppSettings().artifact_directory))
    application.include_router(analytics_router)

    async def unavailable(request: Request, error: Exception):
        LOGGER.error("[ERREUR] API %s : %s", request.url.path, error)
        causes, current = [], error
        while current is not None and id(current) not in {id(cause) for cause in causes}:
            causes.append(current)
            current = current.__cause__
        if any(isinstance(cause, ArtifactAccessError) for cause in causes):
            return JSONResponse(status_code=503, content={
                "detail": "Artefacts inaccessibles : vérifier les droits de lecture du compte exécutant l'API",
                "code": "artifact_access_denied",
            })
        if request.url.path == "/index":
            if any(isinstance(cause, StoreError) for cause in causes):
                return JSONResponse(status_code=503, content={"detail": "ChromaDB indisponible ; consulter le journal local",
                                                              "code": "chroma_unavailable"})
            if any(isinstance(cause, ArtifactError) for cause in causes):
                return JSONResponse(status_code=503, content={"detail": "Artefacts absents ou incohérents ; consulter le journal local",
                                                              "code": "artifact_invalid"})
            return JSONResponse(status_code=503, content={"detail": "Indexation non validée ; vérifier les artefacts et ChromaDB dans le journal local",
                                                          "code": "indexing_failed"})
        if isinstance(error, OllamaError):
            return JSONResponse(status_code=503, content={"detail": "Ollama local indisponible ou génération invalide", "code": "llm_unavailable"})
        return JSONResponse(status_code=503, content={"detail": "Service indisponible : vérifier l'index et le modèle local"})

    for error_type in (NotReadyError, StoreError, ArtifactError, ModelUnavailableError, IndexingError, OllamaError):
        application.add_exception_handler(error_type, unavailable)

    @application.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception):
        LOGGER.exception("[ERREUR] API %s : erreur interne", request.url.path, exc_info=error)
        return JSONResponse(status_code=500, content={"detail": "Erreur interne ; consulter le journal local"})

    return application


app = create_app()
