"""Validation HTTP réelle de /index, exclusivement dans une base isolée.

Réutilise les artefacts existants. Ne transmet jamais une requête /index à la
production. Le jeton est créé en mémoire et n'est ni affiché ni enregistré.
"""
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import logging
from pathlib import Path
import secrets
import socket
import shutil
import sqlite3
import sys
from threading import Thread
from time import monotonic, sleep
import httpx
import numpy as np
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.api.dependencies import AppSettings, ServiceContainer
from src.api.main import create_app, configure_logging


def fingerprints():
    """Empreintes physiques du corpus, des artefacts et de la base de production."""
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for folder in ("data/raw", "data/processed", "data/vectorized", "data/chroma_db")
            for path in sorted((ROOT / folder).rglob("*")) if path.is_file()}


def records_digest(store):
    """Identités, textes, métadonnées et vecteurs, indépendamment de l'ordre de lecture."""
    records = store.read_records()
    digest = hashlib.sha256()
    for i in sorted(range(len(records["ids"])), key=lambda n: records["ids"][n]):
        digest.update(json.dumps([records["ids"][i], records["documents"][i], records["metadatas"][i]],
                                 sort_keys=True, ensure_ascii=False).encode("utf-8"))
        digest.update(np.asarray(records["embeddings"][i], dtype="<f4").tobytes())
    return digest.hexdigest(), len(records["ids"]), len(set(records["ids"]))


def sqlite_tables(path):
    """Résumé logique SQLite en lecture seule, sans ouvrir un client Chroma."""
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as connection:
        tables = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        result = {}
        for table in tables:
            quoted = '"' + table.replace('"', '""') + '"'
            rows = sorted(repr(row) for row in connection.execute("SELECT * FROM " + quoted))
            result[table] = {"rows": len(rows), "sha256": hashlib.sha256("\n".join(rows).encode()).hexdigest()}
        return result


@contextmanager
def local_server(services):
    """Vrai socket TCP loopback, port libre, arrêt garanti sans toucher aux autres API."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(services), host="127.0.0.1", port=port,
                                          proxy_headers=False, access_log=False, log_config=None))
    thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = monotonic() + 15
        while not server.started:
            if not thread.is_alive() or monotonic() > deadline:
                raise RuntimeError("Serveur local de validation non démarré")
            sleep(.05)
        yield f"http://127.0.0.1:{port}"
    finally:
        services.settings.allow_index = False
        services.settings.admin_token = ""
        server.should_exit = True
        thread.join(timeout=15)
        sock.close()
        if thread.is_alive():
            raise RuntimeError("Arrêt du serveur de contrôle non confirmé")


def main():
    configure_logging()
    report = {"checks": {}, "production_index_called": False}
    production = None
    try:
        before = fingerprints()
        assert before, "Empreintes de production absentes"
        root = (ROOT / ".test-runs" / ("index-http-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))).resolve()
        assert root.is_relative_to((ROOT / ".test-runs").resolve())
        root.mkdir(parents=True)
        report["isolated_directory"] = str(root.relative_to(ROOT))
        report["production_before"] = before
        # Même une ouverture Chroma en lecture applicative peut migrer SQLite.
        # Ouvrir exclusivement une copie, dont les octets sont vérifiés avant accès.
        production_copy = root / "production_copy"
        shutil.copytree(AppSettings().persist_directory, production_copy)
        for path in production_copy.rglob("*"):
            if path.is_file():
                source = str(Path("data/chroma_db") / path.relative_to(production_copy))
                assert hashlib.sha256(path.read_bytes()).hexdigest() == before[source]
        copied_before = sqlite_tables(production_copy / "chroma.sqlite3")
        report["copy_sqlite_sha256_before_open"] = hashlib.sha256((production_copy / "chroma.sqlite3").read_bytes()).hexdigest()
        production = ServiceContainer(AppSettings(persist_directory=production_copy, report_path=root / "copy_report.csv"))
        report["production_copy_index"] = production.get_indexer().verify_index()
        production.close()
        production = None
        copied_after = sqlite_tables(production_copy / "chroma.sqlite3")
        report["copy_sqlite_sha256_after_open"] = hashlib.sha256((production_copy / "chroma.sqlite3").read_bytes()).hexdigest()
        report["copy_tables_changed_on_chroma_open"] = [name for name in set(copied_before) | set(copied_after)
                                                        if copied_before.get(name) != copied_after.get(name)]
        report["copy_changed_table_summaries"] = {name: {"before": copied_before.get(name), "after": copied_after.get(name)}
                                                   for name in report["copy_tables_changed_on_chroma_open"]}
        token = secrets.token_urlsafe(32)
        settings = AppSettings(persist_directory=root / "chroma", collection_name="index_http_isolated",
                               report_path=root / "index_report.csv", admin_token=token)
        assert settings.persist_directory.resolve() != AppSettings().persist_directory.resolve()
        disabled = ServiceContainer(settings)
        with local_server(disabled) as url, httpx.Client(base_url=url, timeout=240, trust_env=False) as client:
            response = client.post("/index", headers={"X-Admin-Token": token})
            assert response.status_code == 403
            report["checks"]["disabled"] = response.status_code
            assert disabled.store is None
        settings = AppSettings(persist_directory=root / "chroma", collection_name="index_http_isolated",
                               report_path=root / "index_report.csv", allow_index=True, admin_token=token)
        services = ServiceContainer(settings)
        with local_server(services) as url, httpx.Client(base_url=url, timeout=240, trust_env=False) as client:
            for label, headers in [("missing_token", {}), ("incorrect_token", {"X-Admin-Token": "incorrect"}),
                                   ("origin", {"X-Admin-Token": token, "Origin": "https://example.org"})]:
                response = client.post("/index", headers=headers)
                assert response.status_code == 403
                report["checks"][label] = response.status_code
            assert services.store is None and not settings.persist_directory.exists()
            headers = {"X-Admin-Token": token}
            for label in ("first_index", "second_index"):
                response = client.post("/index", headers=headers)
                assert response.status_code == 200, response.text
                body = response.json()
                assert body["verified"] and body["vectors"] == 2768 and body["documents"] == 30
                digest, count, unique = records_digest(services.store)
                report["checks"][label] = {"http_status": response.status_code, "body": body,
                    "records_sha256": digest, "records": count, "unique_ids": unique}
            assert report["checks"]["first_index"]["records_sha256"] == report["checks"]["second_index"]["records_sha256"]
            for path in ("/health", "/stats"):
                response = client.get(path)
                assert response.status_code == 200
                report["checks"][path] = response.json()
            assert report["checks"]["/health"]["index_ready"]
            response = client.post("/search", json={"query": "Comment protéger les sauvegardes contre les rançongiciels ?", "top_k": 5})
            assert response.status_code == 200 and response.json()["total_results"] == 5
            report["checks"]["/search"] = {"http_status": 200, "body": response.json()}
            response = client.post("/ask", json={"question": "Pourquoi le paiement d'une rançon est-il déconseillé ?", "top_k": 5})
            assert response.status_code == 200 and response.json()["status"] == "answered", response.text
            answer = response.json()
            assert "ne garantit pas la récupération" in answer["answer"]
            for source in answer["sources"]:
                assert services.store.get_by_id(source["chunk_id"])["documents"] == [source["text"]]
            report["checks"]["/ask"] = {"http_status": 200, "body": answer}
            settings.allow_index = False
            assert client.post("/index", headers=headers).status_code == 403
            report["checks"]["disabled_after_validation"] = 403
        reopened = ServiceContainer(settings)
        try:
            report["reopened_index"] = reopened.get_indexer().verify_index()
            assert records_digest(reopened.store)[0] == report["checks"]["first_index"]["records_sha256"]
        finally:
            reopened.close()
        after = fingerprints()
        report["production_after"] = after
        report["changed_production_files"] = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
        assert not report["changed_production_files"], "Empreinte de production modifiée"
        assert token not in json.dumps(report), "Secret interdit dans le rapport"
        report["success"] = True
        print("Validation HTTP isolée réussie : 2 768 vecteurs, aucun doublon, production inchangée.")
        return 0
    except (AssertionError, OSError, ValueError, RuntimeError, KeyError, httpx.HTTPError) as error:
        report["success"] = False
        report["error"] = str(error)
        logging.error("Validation isolée /index échouée : %s", error)
        return 1
    finally:
        if production is not None:
            production.close()
        (ROOT / "reports/index_endpoint_http.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
