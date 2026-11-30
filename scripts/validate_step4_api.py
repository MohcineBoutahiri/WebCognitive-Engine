"""Exécute les cinq recherches de contrôle sur une API locale déjà démarrée."""

import argparse
import json
from pathlib import Path
import sys
from urllib.parse import urlparse
import httpx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ["Qu'est-ce qu'un rançongiciel ?", "Comment prévenir les attaques par rançongiciel ?",
             "Pourquoi les sauvegardes sont-elles importantes ?",
             "Que doit faire une organisation après une cyberattaque ?",
             "Quel est le rôle du phishing dans les infections ?"]


def main():
    """Conserve chaque résultat réel et les statuts HTTP, sans conclure à la pertinence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    try:
        url = urlparse(args.base_url)
        if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Une URL HTTP locale est requise")
        evidence, rows = {"base_url": args.base_url, "checks": {}, "searches": []}, []
        with httpx.Client(base_url=args.base_url, timeout=180, trust_env=False) as client:
            for path in ("/health", "/stats", "/docs", "/openapi.json"):
                response = client.get(path)
                response.raise_for_status()
                evidence["checks"][path] = {"status": response.status_code}
                if path in {"/health", "/stats"}:
                    evidence["checks"][path]["response"] = response.json()
            for query in QUESTIONS:
                response = client.post("/search", json={"query": query, "top_k": 5})
                response.raise_for_status()
                body = response.json()
                if body["total_results"] != 5 or len(body["results"]) != 5:
                    raise ValueError(f"Cinq passages attendus : {query}")
                evidence["searches"].append(body)
                for rank, passage in enumerate(body["results"], 1):
                    rows.append({"query": query, "rank": rank, "chunk_id": passage["chunk_id"],
                                 "excerpt": " ".join(passage["text"].split())[:250], "source": passage["source"],
                                 "page": passage["page"], "pages": json.dumps(passage["pages"], ensure_ascii=False),
                                 "distance": passage["distance"]})
            evidence["checks"]["/index_without_token"] = {"status": client.post("/index").status_code}
            if evidence["checks"]["/index_without_token"]["status"] != 403:
                raise ValueError("/index doit refuser une requête non autorisée")
            response = client.get("/health")
            response.raise_for_status()
            evidence["checks"]["/health_after_search"] = {"status": response.status_code, "response": response.json()}
            if not response.json()["model_loaded"]:
                raise ValueError("Le modèle partagé doit être chargé après les recherches")
        reports = ROOT / "reports"
        reports.mkdir(exist_ok=True)
        (reports / "step4_api_validation.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
        frame = pd.DataFrame(rows)
        frame.to_csv(reports / "step4_search_results.csv", index=False, encoding="utf-8-sig")
        print(frame.to_string(index=False))
        return 0
    except (OSError, ValueError, KeyError, httpx.HTTPError) as error:
        print(f"[ERREUR] validate_step4_api.main : {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
