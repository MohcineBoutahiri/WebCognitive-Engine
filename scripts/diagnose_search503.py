"""Diagnostic en lecture seule du manifeste, de Python et des endpoints locaux."""

import argparse
import concurrent.futures
import getpass
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlparse
import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.api.dependencies import AppSettings

QUERIES = ["Qu'est-ce qu'un rançongiciel ?",
           "Comment protéger les sauvegardes contre les rançongiciels ?",
           "Quel rôle joue le phishing dans les infections ?"]


def main():
    """Écrit les mesures réelles ; retourne 1 si un contrôle demandé échoue."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", help="URL HTTP locale du serveur à tester")
    parser.add_argument("--output", type=Path, default=ROOT / "reports/search503_diagnostic.json")
    args = parser.parse_args()
    settings = AppSettings.from_environment()
    path = settings.artifact_directory.resolve() / "manifest.json"
    report = {"process": {"pid": os.getpid(), "python": sys.executable, "prefix": sys.prefix,
                          "user_environment": getpass.getuser(), "cwd": str(Path.cwd())},
              "manifest": {"path": str(path)}, "http": {}}
    failed = False
    try:
        if os.name == "nt":
            for label, command in [("windows_identity", ["whoami"]), ("acl", ["icacls", str(path)])]:
                result = subprocess.run(command, capture_output=True, text=True, encoding="oem", errors="replace", timeout=10)
                report[label] = {"returncode": result.returncode, "stdout": result.stdout.strip(), "stderr": result.stderr.strip()}
        try:
            report["manifest"].update(exists=path.exists(), is_file=path.is_file(), bytes=path.stat().st_size)
            from src.services.indexing_service import IndexingService
            class DimensionOnly:
                dimension = settings.dimension
            service = IndexingService(DimensionOnly(), path.parent)
            manifest = service.load_manifest()
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                threaded = pool.submit(service.load_manifest).result()
            report["manifest"].update(readable=True, json_valid=True, chunks=manifest["chunks"],
                                      model=manifest["model"], dimension=manifest["dimension"],
                                      thread_readable=threaded["chunks"] == manifest["chunks"])
        except (OSError, ValueError, RuntimeError) as error:
            failed = True
            report["manifest"].update(readable=False, error=f"{type(error).__name__}: {error}")
        if args.base_url:
            url = urlparse(args.base_url)
            if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}:
                raise ValueError("Une URL HTTP locale est requise")
            with httpx.Client(base_url=args.base_url, timeout=180, trust_env=False) as client:
                for endpoint in ("/health", "/stats"):
                    response = client.get(endpoint)
                    report["http"][endpoint] = {"status": response.status_code, "body": response.json()}
                    failed |= response.status_code != 200
                searches = []
                for query in QUERIES:
                    response = client.post("/search", json={"query": query, "top_k": 5})
                    body = response.json()
                    valid = response.status_code == 200 and body.get("total_results") == 5
                    if valid:
                        results = body.get("results", [])
                        valid = len(results) == 5 and all(
                            all(field in passage for field in ("chunk_id", "text", "source", "source_path", "distance", "metadata", "pages"))
                            and passage["chunk_id"] and passage["text"] and passage["source"] for passage in results)
                    searches.append({"query": query, "status": response.status_code, "valid": bool(valid), "body": body})
                    failed |= not valid
                report["http"]["searches"] = searches
                response = client.get("/health")
                report["http"]["health_after_search"] = {"status": response.status_code, "body": response.json()}
                response = client.post("/index")
                report["http"]["index_without_token"] = {"status": response.status_code, "body": response.json()}
                failed |= response.status_code != 403
        report["checks_passed"] = not failed
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return int(failed)
    except (OSError, ValueError, RuntimeError, httpx.HTTPError, subprocess.TimeoutExpired) as error:
        print(f"[ERREUR] diagnose_search503.main : {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
