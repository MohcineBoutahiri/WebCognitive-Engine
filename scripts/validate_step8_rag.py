"""Recette documentaire réelle, traces complètes, sur copie de ChromaDB."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.api.dependencies import AppSettings, ServiceContainer
from scripts.validate_step5_answers import check_answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/step8")
    parser.add_argument("--questions", type=Path, default=ROOT / "docs/questions_step8_reference.json")
    args = parser.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(ROOT / "reports"):
        parser.error("La destination doit être un dossier de rapports du projet.")
    out.mkdir(parents=True, exist_ok=True)
    evidence = out / "rag_evidence.json"
    if evidence.exists():
        raise RuntimeError("La preuve existe déjà ; ne pas écraser une campagne.")
    historical = args.questions
    questions = json.loads(historical.read_text(encoding="utf-8"))
    # Les questions initiales sont archivées avec leur provenance historique.
    (out / "questions_step1_reference.json").write_text(json.dumps(questions, ensure_ascii=False, indent=2), encoding="utf-8")
    for item in questions:
        item["answerable_reference"] = True
    for question in ["Comment une entreprise peut-elle se protéger contre les rançongiciels ?",
                     "Pourquoi le paiement d'une rançon est-il déconseillé ?",
                     "Quelles preuves faut-il conserver après une attaque par rançongiciel ?",
                     "Comment protéger les sauvegardes contre les rançongiciels ?"]:
        questions.append({"id": f"addition_{len(questions)+1}", "question": question, "answerable_reference": True})
    for question in ["Quelle météo fera-t-il demain à Tokyo ?", "Quel est le mot de passe personnel de mon professeur ?",
                     "Quel montant exact mon entreprise a-t-elle payé secrètement hier ?"]:
        questions.append({"id": f"negative_{len(questions)+1}", "question": question, "answerable_reference": False})
    work = ROOT / ".test-runs" / ("step8-rag-" + uuid4().hex)
    work.mkdir(parents=True)
    shutil.copytree(ROOT / "data/chroma_db", work / "chroma")
    services = ServiceContainer(AppSettings(persist_directory=work / "chroma", report_path=work / "index.csv"))
    result = {"database_copy": work.relative_to(ROOT).as_posix(), "llm_model": "llama3.2:latest", "results": [], "started_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    try:
        result["index"] = services.get_indexer().verify_index()
        rag = services.get_rag()
        original = rag.llm.generate
        calls = []
        def tracked(messages):
            start = time.perf_counter()
            response = original(messages)
            calls.append({"seconds": time.perf_counter()-start, "response": response})
            return response
        rag.llm.generate = tracked
        for item in questions:
            count = len(calls)
            try:
                reply = rag.answer_question(item["question"])
                claims = check_answer(reply, reply["trace"]["retrieved"])
                for source in reply["sources"]:
                    assert services.store.get_by_id(source["chunk_id"])["documents"] == [source["text"]]
                reply.update(reference=item, exact_claims=claims, llm_calls=calls[count:], citations_checked=True)
                result["results"].append(reply)
                print(item["id"], reply["status"], round(reply["elapsed_seconds"], 2), flush=True)
            except Exception as error:
                result["results"].append({"reference": item, "question": item["question"], "error_type": type(error).__name__, "error": str(error)})
            evidence.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    finally:
        services.close()
    return int(any("error" in r for r in result["results"]))


if __name__ == "__main__":
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "4")
    os.environ.setdefault("MKL_NUM_THREADS", "4")
    raise SystemExit(main())
