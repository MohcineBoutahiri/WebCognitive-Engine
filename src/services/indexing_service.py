"""Vérification des artefacts existants puis indexation sans recalcul des vecteurs."""

from collections import Counter
from functools import wraps
import hashlib
import json
import logging
from pathlib import Path
from threading import RLock
import numpy as np
import pandas as pd
from src.database.chroma_store import StoreError, NotReadyError
from src.vectorization.local_embedder import LocalEmbedder

LOGGER = logging.getLogger("step4")


class ArtifactError(ValueError):
    """Artefact absent, altéré ou incohérent : aucune écriture autorisée."""


class ArtifactAccessError(ArtifactError):
    """Lecture refusée par le système ; ne doit jamais déclencher un repli silencieux."""


class IndexingError(RuntimeError):
    """Indexation échouée ou partielle, à ne jamais présenter comme prête."""


def artifact_operation(method):
    """Ajoute le nom de méthode et le dossier aux erreurs de chargement."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except ArtifactError:
            raise
        except PermissionError as error:
            raise ArtifactAccessError(
                f"IndexingService.{method.__name__} [{self.artifact_directory}] : lecture des artefacts refusée"
            ) from error
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise ArtifactError(f"IndexingService.{method.__name__} [{self.artifact_directory}] : {error}") from error
    return wrapped


class IndexingService:
    """Coordonne artefacts, provenance, batches et vérification exhaustive de l'index."""

    def __init__(self, chroma_store, artifact_directory, report_path="reports/step4_indexing_report.csv"):
        self.store = chroma_store
        self.artifact_directory = Path(artifact_directory).resolve()
        self.report_path = Path(report_path).resolve()
        self.manifest = None
        self.chunks, self.embeddings = [], None
        self.bundle_signature = None
        self.lock = RLock()

    @artifact_operation
    def load_manifest(self):
        """Lit un manifeste complet et lie le bundle à son empreinte SHA-256."""
        manifest_path = self.artifact_directory / "manifest.json"
        try:
            data = manifest_path.read_bytes()
        except PermissionError as error:
            raise ArtifactAccessError(
                f"IndexingService.load_manifest [{manifest_path}] : lecture refusée ; "
                "vérifier les ACL du fichier et le compte exécutant l'API. "
                "Le modèle n'a pas encore été chargé."
            ) from error
        manifest = json.loads(data.decode("utf-8"))
        if manifest["status"] != "complete" or manifest["mode"] != "all" or manifest.get("errors"):
            raise ValueError("Bundle incomplet ou sans embeddings")
        if type(manifest["chunks"]) is not int or manifest["chunks"] < 1:
            raise ValueError("Nombre de chunks invalide")
        if type(manifest["dimension"]) is not int or manifest["dimension"] != self.store.dimension:
            raise ValueError("Dimension du manifeste incompatible avec la collection")
        if not isinstance(manifest["model"], str) or not manifest["model"] or manifest["dtype"] != "float32" or manifest["normalized"] is not True:
            raise ValueError("Modèle, dtype ou normalisation invalides")
        for name in ("chunks.jsonl", "embeddings.npy"):
            if not isinstance(manifest["artifacts"][name], str):
                raise ValueError(f"Empreinte absente : {name}")
        self.manifest = manifest
        self.bundle_signature = hashlib.sha256(data).hexdigest()
        return manifest

    def _verified_bytes(self, filename):
        if self.manifest is None:
            self.load_manifest()
        data = (self.artifact_directory / filename).read_bytes()
        if hashlib.sha256(data).hexdigest() != self.manifest["artifacts"][filename]:
            raise ValueError(f"Empreinte incorrecte : {filename}")
        return data

    @artifact_operation
    def load_chunks(self):
        """Charge les lignes JSONL dans leur ordre vérifié, sans nouveau chunking."""
        self.chunks = [json.loads(line) for line in self._verified_bytes("chunks.jsonl").decode("utf-8").splitlines()]
        return self.chunks

    @artifact_operation
    def load_embeddings(self):
        """Vérifie l'empreinte puis charge la matrice existante, sans pickle."""
        from io import BytesIO
        self.embeddings = np.load(BytesIO(self._verified_bytes("embeddings.npy")), allow_pickle=False)
        return self.embeddings

    @artifact_operation
    def validate_alignment(self):
        """Vérifie effectifs, IDs, ordre, schéma et normalisation des vecteurs existants."""
        if not self.manifest or self.embeddings is None:
            raise ValueError("Charger manifeste, chunks et embeddings avant validation")
        ids = [chunk["chunk_id"] for chunk in self.chunks]
        if len(ids) != self.manifest["chunks"] or len(self.embeddings) != len(ids):
            raise ValueError("Nombre de chunks/vecteurs/manifeste différent")
        if len(set(ids)) != len(ids) or ids != self.manifest["chunk_ids"]:
            raise ValueError("Identifiants dupliqués ou ordre différent du manifeste")
        for chunk in self.chunks:
            for key in ("chunk_id", "document_id", "source", "source_path", "format", "text"):
                if not isinstance(chunk[key], str) or not chunk[key].strip():
                    raise ValueError(f"Chunk {chunk.get('chunk_id')} : champ {key} invalide")
            if not isinstance(chunk["metadata"], dict) or not isinstance(chunk["pages"], list) or not isinstance(chunk.get("sections", []), list):
                raise ValueError("Métadonnées/pages/sections invalides")
            start, end = chunk["start_char"], chunk["end_char"]
            if type(start) is not int or type(end) is not int or not 0 <= start < end or len(chunk["text"]) != end - start:
                raise ValueError("Positions ou texte de chunk incohérents")
            for page in chunk["pages"]:
                if type(page["page_number"]) is not int or page["page_number"] < 1:
                    raise ValueError("Page invalide")
        documents = len({chunk["document_id"] for chunk in self.chunks})
        if documents != self.manifest["documents"]:
            raise ValueError("Nombre de documents incohérent")
        # Réutilise le validateur numérique de l'étape 3, sans charger son modèle.
        validation = LocalEmbedder(dimension=self.store.dimension).validate_embeddings(self.embeddings)
        return {**validation, "documents": documents, "chunks": len(ids)}

    @staticmethod
    def prepare_metadata(chunk):
        """Conserve les valeurs imbriquées/None en JSON, sans inventer de page."""
        try:
            scalar_keys = ("document_id", "source", "source_path", "format", "chunk_index", "start_char", "end_char")
            metadata = {key: chunk[key] for key in scalar_keys}
            for key in ("metadata", "pages", "sections"):
                metadata[key + "_json"] = json.dumps(chunk.get(key, []), ensure_ascii=False, sort_keys=True, allow_nan=False)
            return metadata
        except (KeyError, ValueError, TypeError) as error:
            raise ArtifactError(f"IndexingService.prepare_metadata [{chunk.get('chunk_id', 'inconnu')}] : {error}") from error

    def _write_report(self, status, error=""):
        counts = Counter(chunk["document_id"] for chunk in self.chunks)
        sources = {chunk["document_id"]: chunk["source"] for chunk in self.chunks}
        try:
            actual = self.store.count()
        except (StoreError, NotReadyError):
            actual = None
        rows = [{"collection": self.store.collection_name, "vectors_expected": len(self.chunks),
                 "vectors_indexed": actual, "source_documents": len(counts), "dimension": self.store.dimension,
                 "model": (self.manifest or {}).get("model"), "distance": "cosine", "document_id": identity,
                 "source": sources[identity], "chunks_per_document": total, "status": status, "error": error}
                for identity, total in counts.items()]
        if not rows:
            rows = [{"collection": self.store.collection_name, "status": status, "error": error}]
        self.report_path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_csv(self.report_path, index=False, encoding="utf-8-sig")

    def index_documents(self):
        """Contrôle le bundle entier puis upsert ; un échec laisse l'index non prêt."""
        with self.lock:
            try:
                LOGGER.info("[INFO] IndexingService.index_documents [%s] : lecture des artefacts", self.store.collection_name)
                self.load_manifest()
                self.load_chunks()
                self.load_embeddings()
                validation = self.validate_alignment()
                metadatas = [self.prepare_metadata(chunk) for chunk in self.chunks]
                try:
                    existing = self.store.collection_metadata()
                except NotReadyError:
                    self.store.create_collection()
                    existing = self.store.collection_metadata()
                if self.store.count() and existing.get("wce_bundle_sha256") != self.bundle_signature:
                    raise ArtifactError("Collection non vide liée à un autre bundle ; choisir un nouveau nom, aucune suppression automatique")
                if existing.get("wce_state") == "complete":
                    # Une collection annoncée complète est vérifiée, jamais
                    # réparée ou réécrite implicitement en cas d'incohérence.
                    verification = self.verify_index()
                    self._write_report("success")
                    LOGGER.info("[OK] IndexingService.index_documents [%s] : collection déjà complète, aucune écriture ChromaDB",
                                self.store.collection_name)
                    return {**validation, **verification, "status": "success", "model": self.manifest["model"]}
                self.store.update_metadata({"wce_bundle_sha256": self.bundle_signature,
                                            "wce_model": self.manifest["model"], "wce_dimension": self.store.dimension,
                                            "wce_expected": len(self.chunks), "wce_state": "indexing"})
                self.store.upsert_vectors([c["chunk_id"] for c in self.chunks], self.embeddings,
                                          [c["text"] for c in self.chunks], metadatas)
                verification = self.verify_index(require_ready=False)
                self.store.update_metadata({"wce_state": "complete"})
                self._write_report("success")
                LOGGER.info("[OK] IndexingService.index_documents [%s] : %s vecteurs vérifiés", self.store.collection_name, verification["vectors"])
                return {**validation, **verification, "status": "success", "model": self.manifest["model"]}
            except (RuntimeError, OSError, ValueError) as error:
                try:
                    self._write_report("failure", str(error))
                except (OSError, ValueError) as report_error:
                    LOGGER.warning("[WARNING] IndexingService.index_documents : rapport impossible : %s", report_error)
                raise IndexingError(f"IndexingService.index_documents [{self.store.collection_name}] : échec, index potentiellement partiel : {error}") from error

    def verify_index(self, require_ready=True):
        """Compare exhaustivement IDs, textes, métadonnées et vecteurs par lots."""
        try:
            if self.embeddings is None:
                self.load_manifest()
                self.load_chunks()
                self.load_embeddings()
                self.validate_alignment()
            metadata = self.store.collection_metadata()
            if metadata.get("wce_bundle_sha256") != self.bundle_signature or metadata.get("wce_model") != self.manifest["model"]:
                raise ValueError("Métadonnées de collection incompatibles avec le bundle")
            if require_ready and metadata.get("wce_state") != "complete":
                raise ValueError("Index incomplet ou non marqué comme prêt")
            if self.store.count() != len(self.chunks):
                raise ValueError("Index incomplet ou entrées supplémentaires")
            for start in range(0, len(self.chunks), self.store.batch_size):
                chunks = self.chunks[start:start + self.store.batch_size]
                records = self.store.read_records(ids=[c["chunk_id"] for c in chunks])
                positions = {identifier: i for i, identifier in enumerate(records["ids"])}
                if set(positions) != {c["chunk_id"] for c in chunks}:
                    raise ValueError(f"Identifiants manquants dans le lot {start}")
                for offset, chunk in enumerate(chunks):
                    index = positions[chunk["chunk_id"]]
                    if records["documents"][index] != chunk["text"] or records["metadatas"][index] != self.prepare_metadata(chunk):
                        raise ValueError(f"Texte/métadonnées incorrects : {chunk['chunk_id']}")
                    if not np.allclose(records["embeddings"][index], self.embeddings[start + offset], atol=1e-6, rtol=1e-5):
                        raise ValueError(f"Vecteur différent : {chunk['chunk_id']}")
            return {"collection": self.store.collection_name, "vectors": len(self.chunks), "verified": True}
        except (StoreError, NotReadyError, ArtifactError, ValueError, TypeError, KeyError) as error:
            raise RuntimeError(f"IndexingService.verify_index [{self.store.collection_name}] : {error}") from error
