"""Contrôle indépendant des huit essais enregistrés et, en option, de l'API locale."""
import argparse
import hashlib
import json
import logging
from pathlib import Path
import re
import sys
import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.api.dependencies import AppSettings, ServiceContainer


def check_answer(result, retrieved=None):
    """Chaque bloc doit citer son propre extrait exact ; aucune source orpheline."""
    sources = {s["citation_id"]: s for s in result["sources"]}
    if result["status"] != "answered":
        assert not sources, "Une abstention ne doit pas porter de références"
        return 0
    assert sources, "Réponse sans source"
    used = set()
    cursor = 0
    matches = list(re.finditer(r"(.+?) \[(S\d+)\](?:\n\n|$)",result["answer"],re.DOTALL))
    assert matches, "Affirmation sans citation locale"
    for match in matches:
        assert match.start()==cursor, "Affirmation sans citation locale"
        cursor = match.end()
        quote, citation = match.groups()
        assert citation in sources, "Citation inconnue"
        assert quote in sources[citation]["text"], "Affirmation absente du passage cité"
        used.add(citation)
    assert cursor==len(result["answer"]), "Affirmation sans citation locale"
    assert used == set(sources), "Source non citée"
    if retrieved is not None:
        by_id = {p["chunk_id"]: p for p in retrieved}
        for source in sources.values():
            passage = by_id[source["chunk_id"]]
            assert source["text"] == passage["text"]
            assert source["document"] == passage["source"]
            assert source["source_path"] == passage["source_path"]
            assert source["page"] == passage["page"] and source["pages"] == passage["pages"]
    return len(matches)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", help="Serveur déjà lancé, URL locale HTTP")
    args = parser.parse_args()
    services = None
    try:
        report = {"answers": [], "api": {}}
        evidence = json.loads((ROOT / "reports/step5_rag_evidence.json").read_text(encoding="utf-8"))
        results = evidence["results"]
        assert len(results) == 8, "Cinq questions et trois abstentions attendues"
        services = ServiceContainer(AppSettings.from_environment())
        report["index"] = services.get_indexer().verify_index()
        for result in results:
            assert "error" not in result, result.get("error")
            claims = check_answer(result, result["trace"]["retrieved"])
            assert (result["status"] == "answered") == result["answerable_reference"], result["question"]
            for source in result["sources"]:
                assert services.store.get_by_id(source["chunk_id"])["documents"] == [source["text"]]
            report["answers"].append({"question": result["question"], "status": result["status"],
                                      "exact_excerpts": claims, "citations_checked": True})
        baseline = ROOT / "reports/step5_integrity_before.json"
        if baseline.exists():
            before = json.loads(baseline.read_text(encoding="utf-8"))
            after = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in before}
            assert before == after, "Un fichier protégé a changé"
            report["protected_files_unchanged"] = len(after)
        if args.api_url:
            from urllib.parse import urlparse
            url = urlparse(args.api_url)
            assert url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"}
            with httpx.Client(base_url=args.api_url, timeout=240, trust_env=False, follow_redirects=False) as client:
                requests = [("GET", "/health", None), ("GET", "/stats", None),
                            ("POST", "/search", {"query": "Comment une entreprise peut-elle se protéger contre les rançongiciels ?", "top_k": 5}),
                            ("POST", "/ask", {"question": results[1]["question"], "top_k": 5})]
                for method, path, payload in requests:
                    response = client.request(method, path, json=payload)
                    assert response.status_code == 200, (path, response.status_code, response.text)
                    body = response.json()
                    if path == "/health": assert body["index_ready"]
                    if path == "/stats": assert body["vectors"] == 2768 and body["source_documents"] == 30
                    if path == "/search": assert body["total_results"] == 5
                    if path == "/ask":
                        assert body["status"] == "answered"
                        check_answer(body)
                        for source in body["sources"]:
                            assert services.store.get_by_id(source["chunk_id"])["documents"] == [source["text"]]
                    report["api"][path] = {"http_status": response.status_code, "body": body}
        (ROOT / "reports/step5_final_checks.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (AssertionError, RuntimeError, OSError, ValueError, KeyError, httpx.HTTPError) as error:
        logging.error("[ERREUR] validate_step5_answers : %s", error)
        return 1
    finally:
        if services is not None:
            services.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
