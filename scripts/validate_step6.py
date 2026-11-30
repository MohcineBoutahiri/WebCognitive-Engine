"""Parcours Streamlit réel via HTTP/FastAPI/Ollama, uniquement sur copie ChromaDB."""
import hashlib
import json
import logging
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def protected_fingerprints():
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for folder in ("data/raw", "data/processed", "data/vectorized", "data/chroma_db", "src")
            for path in sorted((ROOT / folder).rglob("*")) if path.is_file() and "__pycache__" not in path.parts}


def validate_frontend(workdir):
    """AppTest pilote les vrais widgets ; aucune réponse du moteur n'est simulée."""
    from streamlit.testing.v1 import AppTest
    from src.api.dependencies import AppSettings, ServiceContainer
    # Réutilise uniquement le serveur TCP isolé, pas l'indexation administrative.
    from scripts.validate_index_endpoint import local_server
    before = protected_fingerprints()
    settings = AppSettings(persist_directory=workdir / "chroma_copy", report_path=workdir / "index_report.csv")
    shutil.copytree(AppSettings().persist_directory, settings.persist_directory)
    for path in settings.persist_directory.rglob("*"):
        if path.is_file():
            original = str(Path("data/chroma_db") / path.relative_to(settings.persist_directory))
            assert hashlib.sha256(path.read_bytes()).hexdigest() == before[original]
    services = ServiceContainer(settings)
    report = {"transport": "HTTP loopback réel", "administration_enabled": settings.allow_index,
              "production_before": before, "exchanges": []}
    previous_url = os.environ.get("WEBCOGNITIVE_API_URL")
    previous_timeout = os.environ.get("WEBCOGNITIVE_API_TIMEOUT")
    try:
        with local_server(services) as url:
            os.environ["WEBCOGNITIVE_API_URL"] = url
            os.environ["WEBCOGNITIVE_API_TIMEOUT"] = "180"
            app = AppTest.from_file(ROOT / "frontend/app.py", default_timeout=240).run()
            assert not app.exception
            assert not app.chat_input[0].disabled
            assert app.session_state["wce_connection"]["stats"]["vectors"] == 2768
            questions = [("Pourquoi le paiement d'une rançon est-il déconseillé ?", "answered"),
                         ("Comment protéger les sauvegardes contre les rançongiciels ?", "answered"),
                         ("Quelle météo fera-t-il demain à Tokyo ?", "insufficient_evidence")]
            for question, expected in questions:
                app.chat_input[0].set_value(question).run(timeout=240)
                assert not app.exception
                messages = app.session_state["wce_messages"]
                reply = messages[-1]
                assert reply["status"] == expected
                assert reply["question"] == question
                assert any(t.value == reply["answer"] for t in app.text)
                ids = {s["citation_id"] for s in reply["sources"]}
                for source in reply["sources"]:
                    assert f"[{source['citation_id']}]" in reply["answer"]
                    assert services.store.get_by_id(source["chunk_id"])["documents"] == [source["text"]]
                    assert any(t.value == source["text"] for t in app.code)
                    assert any(t.value == source["document"] for t in app.text)
                if expected == "insufficient_evidence":
                    assert not ids and app.info
                report["exchanges"].append(reply)
            assert "ne garantit pas la récupération" in report["exchanges"][0]["answer"]
            assert "finance directement les cybercriminels" in report["exchanges"][0]["answer"]
            assert any(s["page"] is not None for s in report["exchanges"][1]["sources"])
            assert len(app.chat_message) == 6
            report["history_messages_before_reset"] = len(app.chat_message)
            next(b for b in app.button if b.label == "Nouvelle conversation").click().run()
            assert not app.exception and not app.chat_message
            report["history_reset"] = True
            report["copy_verified"] = services.get_indexer().verify_index()
        # Le vrai serveur est arrêté : contrôler l'état de connexion affiché.
        offline = AppTest.from_file(ROOT / "frontend/app.py").run(timeout=30)
        assert not offline.exception and offline.chat_input[0].disabled
        assert any("indisponible" in c.value for c in offline.caption)
        report["offline_chat_disabled"] = True
    finally:
        for key, value in [("WEBCOGNITIVE_API_URL", previous_url), ("WEBCOGNITIVE_API_TIMEOUT", previous_timeout)]:
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    after = protected_fingerprints()
    report["production_after"] = after
    report["changed_protected_files"] = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
    assert not report["changed_protected_files"], "Modification d'un fichier protégé"
    report["success"] = True
    return report


def main():
    try:
        (ROOT / ".test-runs").mkdir(exist_ok=True)
        with TemporaryDirectory(prefix="step6-real-", dir=ROOT / ".test-runs") as directory:
            assert Path(directory).resolve().is_relative_to((ROOT / ".test-runs").resolve())
            report = validate_frontend(Path(directory))
        (ROOT / "reports/step6_real_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Validation Streamlit/HTTP/Ollama réussie : deux réponses citées, une abstention, historique et arrêt du serveur vérifiés.")
        return 0
    except (AssertionError, RuntimeError, OSError, ValueError, KeyError) as error:
        logging.error("Validation étape 6 échouée (%s).", type(error).__name__)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
