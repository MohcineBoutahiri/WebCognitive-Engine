"""CLI locale : indexation, vérification, comptage, recherche et serveur."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.api.dependencies import AppSettings, ServiceContainer
from src.api.main import configure_logging
from src.database.chroma_store import StoreError, NotReadyError
from src.services.indexing_service import ArtifactError, IndexingError
from src.services.search_service import ModelUnavailableError
import logging


def main():
    """Renvoie 1 si une opération échoue ; le serveur écoute seulement la boucle locale."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["index", "verify", "count", "search", "serve"], default="index")
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--db", type=Path)
    parser.add_argument("--collection")
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--query")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    services = None
    try:
        configure_logging()
        settings = AppSettings.from_environment()
        if args.artifacts: settings.artifact_directory = args.artifacts
        if args.db: settings.persist_directory = args.db
        if args.collection: settings.collection_name = args.collection
        settings.batch_size = args.batch_size
        services = ServiceContainer(settings)
        if args.mode == "serve":
            import uvicorn
            from src.api.main import create_app
            uvicorn.run(create_app(services), host="127.0.0.1", port=args.port, proxy_headers=False)
            services = None
            return 0
        indexer = services.get_indexer()
        if args.mode == "index":
            result = indexer.index_documents()
        elif args.mode == "verify":
            result = indexer.verify_index()
        elif args.mode == "count":
            result = services.stats()
        else:
            if not args.query:
                raise ValueError("--query est requis pour --mode search")
            result = services.get_searcher().semantic_search(args.query, args.top_k)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        logging.getLogger("step4").error("[ERREUR] run_step4.main : %s", error)
        return 1
    finally:
        if services is not None:
            services.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
