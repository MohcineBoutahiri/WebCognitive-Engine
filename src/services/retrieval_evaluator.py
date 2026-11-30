"""Mesures sur références explicitement annotées, sans assimiler inconnu à non pertinent."""

from pathlib import Path
import json
import pandas as pd


class RetrievalEvaluator:
    """Évalue références directes (2), partielles (1), non pertinentes (0) et inconnues."""

    def calculate_precision_at_k(self, retrieved_ids, relevant_ids, k=5):
        """P@k sur références connues ; borne inférieure si jugements incomplets."""
        if type(k) is not int or k < 1:
            raise ValueError("RetrievalEvaluator : k positif requis")
        return len(set(retrieved_ids[:k]) & set(relevant_ids)) / k

    def calculate_recall_at_k(self, retrieved_ids, relevant_ids, k=5):
        """Part des références connues retrouvées, pas rappel exhaustif du corpus."""
        if not relevant_ids:
            raise ValueError("Références pertinentes requises")
        return len(set(retrieved_ids[:k]) & set(relevant_ids)) / len(set(relevant_ids))

    def calculate_mrr(self, retrieved_ids, relevant_ids):
        """Rang réciproque de la première référence directement pertinente."""
        return next((1 / rank for rank, identifier in enumerate(retrieved_ids, 1) if identifier in relevant_ids), 0.0)

    def evaluate_query(self, example, results, k=5):
        """Conserve explicitement les résultats non jugés dans les compteurs."""
        try:
            judgments = example["judgments"]
            relevant = [identifier for identifier, grade in judgments.items() if grade == 2]
            ids = [p["chunk_id"] for p in results[:k]]
            grades = [judgments.get(identifier) for identifier in ids]
            return {"question_id": example["id"], "question": example["question"],
                    "precision_at_k_lower_bound": self.calculate_precision_at_k(ids, relevant, k),
                    "recall_known_at_k": self.calculate_recall_at_k(ids, relevant, k),
                    "mrr_at_k": self.calculate_mrr(ids, relevant),
                    "direct": grades.count(2), "partial": grades.count(1), "irrelevant": grades.count(0),
                    "unjudged": grades.count(None), "returned": len(ids),
                    "judgment_coverage": sum(g is not None for g in grades) / max(1, len(grades))}
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"RetrievalEvaluator.evaluate_query [{example.get('id')}] : {error}") from error

    def evaluate_dataset(self, dataset, retrieve, k=5):
        """Exécute la même liste de questions avec un moteur injectable."""
        return pd.DataFrame([self.evaluate_query(example, retrieve(example["question"], k), k) for example in dataset])

    def generate_report(self, frame, path):
        """Exporte les mesures Pandas en UTF-8 BOM."""
        try:
            path = Path(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            frame.to_csv(path, index=False, encoding="utf-8-sig")
        except OSError as error:
            raise OSError(f"RetrievalEvaluator.generate_report [{path}] : {error}") from error
