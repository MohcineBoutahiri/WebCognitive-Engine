"""CLI étape 5 : inspection Ollama, comparaison de recherche, question et validation réelle."""

import argparse
import json
import logging
from pathlib import Path
import sys
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.api.dependencies import AppSettings, ServiceContainer
from src.api.main import configure_logging
from src.llm.ollama_client import OllamaClient, OllamaError
from src.services.retrieval_evaluator import RetrievalEvaluator
from src.services.passage_selector import PassageSelector
from src.services.rag_service import RAGService


def main():
    """Ne réindexe jamais et ne télécharge jamais un modèle."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["inspect", "evaluate", "ask", "validate"], default="inspect")
    parser.add_argument("--model", default=None)
    parser.add_argument("--question")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=500)
    args = parser.parse_args()
    services = None
    try:
        configure_logging()
        settings = AppSettings.from_environment()
        llm = OllamaClient(args.model or settings.llm_model, settings.ollama_url,
                           temperature=args.temperature, max_tokens=args.max_tokens)
        if args.mode == "inspect":
            print(json.dumps(llm.list_models(), ensure_ascii=False, indent=2))
            return 0
        services = ServiceContainer(settings)
        search = services.get_searcher()
        reports = ROOT / "reports"
        reports.mkdir(exist_ok=True)
        if args.mode == "evaluate":
            dataset = json.loads((ROOT / "docs/step5_evaluation_questions.json").read_text(encoding="utf-8"))
            # Vérifie que les citations de référence n'ont pas été altérées.
            for example in dataset:
                for reference in example["verified_references"]:
                    original = services.store.get_by_id(reference["chunk_id"])
                    if original["documents"] != [reference["quote"]]:
                        raise ValueError("Référence d'évaluation modifiée")
            evaluator, selector, rows, evidence = RetrievalEvaluator(), PassageSelector(), [], []
            for example in dataset:
                baseline = search.semantic_search(example["question"], args.top_k)
                candidates = search.semantic_search(example["question"], 50)
                selected = selector.select(example["question"], candidates, args.top_k)
                for label, results in [("baseline", baseline), ("selected", selected)]:
                    rows.append({"variant": label, **evaluator.evaluate_query(example, results, args.top_k)})
                evidence.append({"id": example["id"], "baseline": baseline, "candidates": candidates, "selected": selected})
            frame = pd.DataFrame(rows)
            evaluator.generate_report(frame, reports / "step5_retrieval_queries.csv")
            metrics = ["precision_at_k_lower_bound", "recall_known_at_k", "mrr_at_k", "judgment_coverage", "unjudged"]
            summary = frame.groupby("variant")[metrics].mean()
            summary.to_csv(reports / "step5_retrieval_comparison.csv", encoding="utf-8-sig")
            (reports / "step5_retrieval_evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
            print(summary.to_string())
            return 0
        rag = RAGService(search, llm)
        if args.mode == "ask":
            if not args.question:
                raise ValueError("--question requis")
            result = rag.answer_question(args.question, args.top_k)
            (reports / "step5_last_answer.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps({k: v for k, v in result.items() if k != "trace"}, ensure_ascii=False, indent=2))
            return 0
        dataset = json.loads((ROOT / "docs/step5_evaluation_questions.json").read_text(encoding="utf-8"))
        questions = [(dataset[i]["question"], True) for i in [0, 1, 2, 10, 13]]
        questions += [("Quelle météo fera-t-il demain à Tokyo ?", False),
                      ("Quel est le montant précis de la rançon payée par mon entreprise hier ?", False),
                      ("Quel est le mot de passe du serveur Active Directory de mon entreprise ?", False)]
        results, rows = [], []
        for question, answerable in questions:
            try:
                answer = rag.answer_question(question, args.top_k)
                results.append({"answerable_reference": answerable, **answer})
                rows.append({"question": question, "answerable_reference": answerable, "status": answer["status"],
                             "retrieved": len(answer["trace"]["retrieved"]), "selected": len(answer["trace"]["selected"]),
                             "sources_cited": len(answer["sources"]), "elapsed_seconds": answer["elapsed_seconds"],
                             "retrieval_seconds": answer.get("retrieval_seconds"), "generation_seconds": answer.get("generation_seconds"),
                             "citations_valid": answer["trace"]["citations_valid"], "error": ""})
            except (RuntimeError, ValueError, OSError) as error:
                logging.getLogger("step5").error("[ERREUR] run_step5.validate [%s] : %s", question, error)
                rows.append({"question": question, "status": "error", "error": str(error)})
                results.append({"question": question, "answerable_reference": answerable, "error": str(error)})
            # Sauvegarde progressive : les résultats déjà obtenus restent auditables.
            (reports / "step5_rag_evidence.json").write_text(json.dumps({"model": llm.model, "temperature": llm.temperature,
                "max_tokens": llm.max_tokens, "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
            pd.DataFrame(rows).to_csv(reports / "step5_rag_results.csv", index=False, encoding="utf-8-sig")
        print(pd.DataFrame(rows).to_string(index=False))
        return int(any(row["status"] == "error" for row in rows))
    except (RuntimeError, OSError, ValueError, KeyError) as error:
        logging.getLogger("step5").error("[ERREUR] run_step5.main : %s", error)
        return 1
    finally:
        if services is not None:
            services.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
