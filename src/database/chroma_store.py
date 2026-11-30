"""Adaptateur ChromaDB 1.5.9 : persistance, validations et distance cosinus."""

from functools import wraps
import logging
from pathlib import Path
import chromadb
from chromadb.config import Settings
from chromadb.errors import ChromaError, NotFoundError
import numpy as np

LOGGER = logging.getLogger("step4")


class StoreError(RuntimeError):
    """Échec d'une opération ChromaDB, avec contexte pour le journal."""


class NotReadyError(RuntimeError):
    """Collection absente, vide ou index incomplet."""


def store_operation(method):
    """Contextualise les erreurs sans les journaliser plusieurs fois."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except (NotReadyError, StoreError):
            raise
        except (ChromaError, OSError, ValueError, TypeError, RuntimeError) as error:
            raise StoreError(f"ChromaStore.{method.__name__} [{self.collection_name}] : {error}") from error
    return wrapped


class ChromaStore:
    """Communique uniquement avec une collection persistante, sans modèle implicite."""

    @store_operation
    def __init__(self, persist_directory, collection_name="webcognitive_500_100", dimension=384, batch_size=256):
        self.collection_name = collection_name
        if type(dimension) is not int or dimension < 1 or type(batch_size) is not int or batch_size < 1:
            raise ValueError("Dimension et batch_size entiers positifs requis")
        self.dimension, self.batch_size = dimension, batch_size
        self.persist_directory = Path(persist_directory).resolve()
        self.client = chromadb.PersistentClient(path=str(self.persist_directory), settings=Settings(anonymized_telemetry=False))

    def _check_collection(self, collection):
        if collection.configuration_json.get("hnsw", {}).get("space") != "cosine":
            raise ValueError("Collection existante avec une distance différente de cosine")
        dimension = (collection.metadata or {}).get("wce_dimension")
        if dimension is not None and dimension != self.dimension:
            raise ValueError(f"Dimension de collection incompatible : {dimension}")
        return collection

    @store_operation
    def create_collection(self):
        """Crée/récupère la collection, sans écraser sa configuration existante."""
        collection = self.client.get_or_create_collection(
            name=self.collection_name, embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}}, metadata={"wce_dimension": self.dimension})
        return self._check_collection(collection)

    @store_operation
    def get_collection(self):
        """Ouvre une collection existante ; ne la crée jamais implicitement."""
        try:
            collection = self.client.get_collection(self.collection_name, embedding_function=None)
        except NotFoundError as error:
            raise NotReadyError(f"ChromaStore.get_collection [{self.collection_name}] : collection absente") from error
        return self._check_collection(collection)

    def _validate_vectors(self, embeddings):
        values = np.asarray(embeddings, dtype=np.float32)
        if values.ndim != 2 or not len(values) or values.shape[1] != self.dimension:
            raise ValueError(f"Matrice non vide (*, {self.dimension}) requise")
        norms = np.linalg.norm(values.astype(np.float64), axis=1)
        if not np.isfinite(values).all() or (norms <= 1e-12).any():
            raise ValueError("Vecteurs NaN, infinis ou nuls refusés")
        return values

    @store_operation
    def upsert_vectors(self, ids, embeddings, texts, metadatas):
        """Valide le lot complet avant insertion, puis effectue les upserts par batches."""
        values = self._validate_vectors(embeddings)
        if not len(ids) == len(values) == len(texts) == len(metadatas):
            raise ValueError("Longueurs ids/embeddings/texts/metadatas différentes")
        if any(not isinstance(identifier, str) or not identifier for identifier in ids) or len(set(ids)) != len(ids):
            raise ValueError("Identifiants vides, invalides ou dupliqués")
        if any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ValueError("Textes non vides requis")
        for metadata in metadatas:
            if not isinstance(metadata, dict) or not metadata:
                raise ValueError("Métadonnées non vides requises")
            for key, value in metadata.items():
                if not isinstance(key, str) or type(value) not in {str, int, float, bool}:
                    raise ValueError("Métadonnées : clés str et valeurs scalaires sans None requises")
                if type(value) is float and not np.isfinite(value):
                    raise ValueError("Métadonnée numérique non finie")
        collection = self.get_collection()
        batch_size = min(self.batch_size, self.client.get_max_batch_size())
        inserted = 0
        for start in range(0, len(ids), batch_size):
            end = min(start + batch_size, len(ids))
            try:
                collection.upsert(ids=ids[start:end], embeddings=values[start:end],
                                  documents=texts[start:end], metadatas=metadatas[start:end])
            except (ChromaError, OSError, RuntimeError, ValueError) as error:
                raise StoreError(f"ChromaStore.upsert_vectors [{self.collection_name}] lot [{start}:{end}], "
                                 f"premier ID {ids[start]}, indexation potentiellement partielle ({inserted} confirmés) : {error}") from error
            inserted += end - start
            LOGGER.info("[INFO] ChromaStore.upsert_vectors [%s] : lot [%s:%s], %s vecteurs", self.collection_name, start, end, len(ids))
        return inserted

    @store_operation
    def search(self, query_embedding, top_k=5):
        """Retourne des distances cosinus ; une collection vide donne une liste explicite."""
        if type(top_k) is not int or not 1 <= top_k <= 100:
            raise ValueError("top_k entier entre 1 et 100 requis")
        query = self._validate_vectors(np.asarray(query_embedding).reshape(1, -1))
        collection = self.get_collection()
        total = collection.count()
        if not total:
            return []
        result = collection.query(query_embeddings=query, n_results=min(top_k, total),
                                  include=["documents", "metadatas", "distances"])
        return [{"chunk_id": identifier, "text": text, "metadata": metadata, "distance": float(distance)}
                for identifier, text, metadata, distance in zip(result["ids"][0], result["documents"][0],
                                                                 result["metadatas"][0], result["distances"][0])]

    @store_operation
    def count(self):
        """Retourne le nombre réel d'entrées de la collection existante."""
        return self.get_collection().count()

    @store_operation
    def get_by_id(self, chunk_id):
        """Retourne les listes Chroma, vides si l'identifiant demandé n'existe pas."""
        return self.get_collection().get(ids=[chunk_id], include=["documents", "metadatas", "embeddings"])

    @store_operation
    def read_records(self, ids=None, offset=0, limit=None):
        """Lit un lot pour vérifier identités, textes, métadonnées et vecteurs."""
        return self.get_collection().get(ids=ids, offset=offset, limit=limit,
                                         include=["documents", "metadatas", "embeddings"])

    @store_operation
    def collection_metadata(self):
        """Expose les informations de compatibilité de la collection."""
        return self.get_collection().metadata or {}

    @store_operation
    def update_metadata(self, metadata):
        """Ajoute les marqueurs du service sans supprimer les autres métadonnées."""
        collection = self.get_collection()
        collection.modify(metadata={**(collection.metadata or {}), **metadata})

    @store_operation
    def delete_collection(self, confirmation=None):
        """Supprime uniquement après confirmation explicite du nom exact."""
        if confirmation != self.collection_name:
            raise ValueError("Suppression refusée : fournir confirmation=nom_exact_collection")
        self.client.delete_collection(self.collection_name)

    @store_operation
    def close(self):
        """Ferme le client avec l'API publique de ChromaDB 1.5.9."""
        self.client.close()
