"""Recherche de passages ; aucune génération de réponse."""

import json
import logging
import math
from collections import Counter
from threading import Lock
import numpy as np
from src.database.chroma_store import NotReadyError, StoreError

LOGGER = logging.getLogger("step4")


class ModelUnavailableError(RuntimeError):
    """Modèle local absent ou incompatible avec l'index."""


class SearchService:
    """Réutilise un encodeur partagé et retourne les distances et la provenance."""

    def __init__(self, chroma_store, embedder, bundle_signature=None):
        self.store, self.embedder = chroma_store, embedder
        self.bundle_signature = bundle_signature
        self.lock = Lock()
        self._lexical_records = None

    def rag_candidates(self, query, top_k=50):
        """Complète les voisins par recouvrement IDF en mémoire, sans encoder le corpus.

        Les distances des candidats lexicaux sont calculées avec leurs vecteurs
        existants. /search conserve son contrat et son classement sémantique.
        """
        from .passage_selector import words
        if not self._check_ready():
            return []
        vector = self.encode_query(query)
        dense = self.format_results(self.store.search(vector, top_k))
        if self._lexical_records is None:
            records = self.store.read_records()
            self._lexical_records = records
        records = self._lexical_records
        bodies = [words(text + " " + metadata["source"]) for text,metadata in zip(records["documents"],records["metadatas"])]
        terms = words(query)
        frequencies = Counter(term for body in bodies for term in body & terms)
        weights = {term: math.log(1+(len(bodies)-frequencies[term]+.5)/(frequencies[term]+.5)) for term in terms}
        # Recouvrement IDF : les noms et actions rares dépassent les thèmes généraux.
        scores = [sum(weights[t] for t in body & terms)/max(1,sum(weights.values())) for body in bodies]
        best = sorted(range(len(scores)), key=lambda i: (-scores[i], records["ids"][i]))[:30]
        seen = {p["chunk_id"] for p in dense}
        by_document = {}
        for i, metadata in enumerate(records["metadatas"]):
            by_document.setdefault(metadata["document_id"],[]).append(i)
        neighbours = []
        seeds = set(best) | {i for i,identifier in enumerate(records["ids"]) if identifier in seen}
        for indices in by_document.values():
            indices.sort(key=lambda i:records["metadatas"][i]["start_char"])
            for position,index in enumerate(indices):
                if index in seeds:
                    neighbours.extend(indices[max(0,position-1):position+2])
        best = list(dict.fromkeys(best+neighbours))
        for i in best:
            if (scores[i] < .05 and i not in neighbours) or records["ids"][i] in seen:
                continue
            existing = np.asarray(records["embeddings"][i], dtype=np.float64)
            distance = 1-float(np.dot(existing,vector)/(np.linalg.norm(existing)*np.linalg.norm(vector)))
            dense.extend(self.format_results([{"chunk_id": records["ids"][i], "text": records["documents"][i],
                                               "metadata": records["metadatas"][i], "distance": distance}]))
            seen.add(records["ids"][i])
        LOGGER.info("[OK] SearchService.rag_candidates : %s passages hybrides, aucune écriture", len(dense))
        return dense

    def _check_ready(self):
        metadata = self.store.collection_metadata()
        count = self.store.count()
        if not count and not metadata.get("wce_expected"):
            return False
        if metadata.get("wce_state") != "complete" or count != metadata.get("wce_expected"):
            raise NotReadyError("SearchService : index absent, incomplet ou en cours d'indexation")
        if metadata.get("wce_model") != self.embedder.model_name or metadata.get("wce_dimension") != self.embedder.dimension:
            raise ModelUnavailableError("SearchService : modèle/dimension différents de ceux de l'index")
        if self.bundle_signature and metadata.get("wce_bundle_sha256") != self.bundle_signature:
            raise NotReadyError("SearchService : manifeste différent du bundle indexé")
        return True

    def encode_query(self, query):
        """Valide et encode une question avec la même politique que l'étape 3."""
        if not isinstance(query, str) or not query.strip() or len(query) > 10000:
            raise ValueError("SearchService.encode_query : question non vide, 10 000 caractères maximum")
        try:
            LOGGER.info("[INFO] SearchService.encode_query [%s] : %s caractères", self.embedder.model_name, len(query.strip()))
            with self.lock:
                vectors = self.embedder.encode_texts([query.strip()])
                self.embedder.validate_embeddings(vectors)
            if vectors.shape != (1, self.store.dimension):
                raise ValueError("Dimension de la requête incompatible")
            return vectors[0]
        except (RuntimeError, ValueError, OSError) as error:
            raise ModelUnavailableError(f"SearchService.encode_query : {error}") from error

    def semantic_search(self, query, top_k=5):
        """Retourne les voisins par distance croissante, sans score de confiance."""
        if not isinstance(query, str) or not query.strip() or len(query) > 10000:
            raise ValueError("SearchService.semantic_search : question vide ou trop longue")
        if type(top_k) is not int or not 1 <= top_k <= 100:
            raise ValueError("SearchService.semantic_search : top_k entier entre 1 et 100 requis")
        try:
            if not self._check_ready():
                LOGGER.warning("[WARNING] SearchService.semantic_search [%s] : collection vide", self.store.collection_name)
                return []
            query_vector = self.encode_query(query)
            passages = self.format_results(self.store.search(query_vector, top_k))
            LOGGER.info("[OK] SearchService.semantic_search [%s] : %s passages", self.store.collection_name, len(passages))
            return passages
        except (NotReadyError, StoreError, ModelUnavailableError):
            raise
        except (ValueError, TypeError, KeyError) as error:
            raise RuntimeError(f"SearchService.semantic_search : {error}") from error

    def format_results(self, results):
        """Restitue les métadonnées JSON et les pages ; page scalaire seulement si unique."""
        try:
            formatted = []
            for result in sorted(results, key=lambda item: item["distance"]):
                metadata = result["metadata"]
                pages = json.loads(metadata["pages_json"])
                numbers = list(dict.fromkeys(page["page_number"] for page in pages))
                distance = result["distance"]
                if not np.isfinite(distance):
                    raise ValueError("Distance non finie")
                formatted.append({"chunk_id": result["chunk_id"], "text": result["text"],
                                  "document_id": metadata["document_id"], "source": metadata["source"],
                                  "source_path": metadata["source_path"], "format": metadata["format"],
                                  "page": numbers[0] if len(numbers) == 1 else None, "pages": pages,
                                  "sections": json.loads(metadata["sections_json"]),
                                  "metadata": json.loads(metadata["metadata_json"]),
                                  "start_char": metadata["start_char"], "end_char": metadata["end_char"],
                                  "distance": float(distance)})
            return formatted
        except (KeyError, TypeError, ValueError) as error:
            raise RuntimeError(f"SearchService.format_results : métadonnées invalides : {error}") from error
