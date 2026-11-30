"""Chargement contrôlé, exports associés et statistiques Pandas."""

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import tempfile
import numpy as np
import pandas as pd
from .text_chunker import TextChunker
from .local_embedder import LocalEmbedder

LOGGER = logging.getLogger("step3")


class VectorizationPipeline:
    """Associe chaque ligne de vecteurs à un chunk dans un manifeste vérifiable."""

    def __init__(self, input_directory="data/processed", output_directory="data/vectorized",
                 report_directory="reports", size=500, overlap=100, embedder=None):
        self.input_directory = Path(input_directory).resolve()
        self.output_directory = Path(output_directory).resolve()
        self.report_directory = Path(report_directory).resolve()
        for output in (self.output_directory, self.report_directory):
            if output == self.input_directory or self.input_directory in output.parents or output in self.input_directory.parents:
                raise ValueError("VectorizationPipeline : sorties séparées des entrées requises")
        self.chunker = TextChunker(size, overlap)
        self.embedder = embedder if embedder is not None else LocalEmbedder()
        self.documents, self.chunks, self.errors, self.rows = [], [], [], []
        self.input_hashes = {}
        self.vectors = None
        self.manifest = None

    @property
    def run_directory(self) -> Path:
        """Un dossier par configuration empêche de mélanger les résultats."""
        return self.output_directory / f"size_{self.chunker.size}_overlap_{self.chunker.overlap}"

    def _validate_document(self, document):
        required = {"document_id": str, "source": str, "source_path": str, "format": str,
                    "metadata": dict, "cleaned_text": str, "nombre_caracteres": int}
        if not isinstance(document, dict):
            raise ValueError("Objet JSON requis")
        for field, expected in required.items():
            if type(document.get(field)) is not expected:
                raise ValueError(f"Champ absent ou invalide : {field}")
        if not document["document_id"] or not document["source_path"] or not document["source"]:
            raise ValueError("Identité/source vide")
        text = document["cleaned_text"]
        if len(text) != document["nombre_caracteres"]:
            raise ValueError("Compteur nombre_caracteres incohérent")
        if "sections" in document and not isinstance(document["sections"], list):
            raise ValueError("sections doit être une liste")
        pages = document.get("pages", [])
        if not isinstance(pages, list):
            raise ValueError("pages doit être une liste")
        previous_end, previous_number = 0, 0
        for page in pages:
            start, end, number = page["cleaned_start"], page["cleaned_end"], page["page_number"]
            if any(type(value) is not int for value in (start, end, number)) or not 0 <= start <= end <= len(text):
                raise ValueError("Positions de page invalides")
            if start < previous_end or number <= previous_number or text[start:end] != page["cleaned_text"]:
                raise ValueError("Ordre/texte de page incohérent")
            previous_end, previous_number = end, number

    def load_documents(self) -> list[dict]:
        """Vérifie chaque schéma et isole les erreurs sans inventer de document."""
        try:
            if not self.input_directory.is_dir():
                raise FileNotFoundError(self.input_directory)
            paths = sorted(self.input_directory.rglob("*.json"))
            if not paths:
                raise ValueError("Aucun JSON d'étape 2 trouvé")
            self.documents, self.errors, self.input_hashes = [], [], {}
            ids = set()
            for path in paths:
                try:
                    data = path.read_bytes()
                    document = json.loads(data.decode("utf-8-sig"))
                    self._validate_document(document)
                    if document["document_id"] in ids:
                        raise ValueError(f"document_id dupliqué : {document['document_id']}")
                    ids.add(document["document_id"])
                    self.documents.append(document)
                    self.input_hashes[path.relative_to(self.input_directory).as_posix()] = hashlib.sha256(data).hexdigest()
                except (OSError, UnicodeError, ValueError, TypeError, KeyError) as error:
                    self.errors.append({"source": path.name, "error": f"load_documents [{path}]: {error}"})
                    LOGGER.error("[ERREUR] VectorizationPipeline.load_documents [%s] : %s", path, error)
            return self.documents
        except (OSError, ValueError) as error:
            raise RuntimeError(f"VectorizationPipeline.load_documents [{self.input_directory}] : {error}") from error

    def save_chunks(self, output_path: Path | None = None) -> None:
        """Enregistre une ligne JSON UTF-8 par chunk, dans l'ordre des vecteurs."""
        path = Path(output_path) if output_path else self.run_directory / "chunks.jsonl"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", encoding="utf-8", newline="\n") as stream:
                for chunk in self.chunks:
                    stream.write(json.dumps(chunk, ensure_ascii=False) + "\n")
        except (OSError, ValueError, TypeError) as error:
            raise RuntimeError(f"VectorizationPipeline.save_chunks [{path}] : {error}") from error

    def save_embeddings(self, output_path: Path | None = None) -> None:
        """Sauvegarde une matrice validée ; aucun pickle."""
        path = Path(output_path) if output_path else self.run_directory / "embeddings.npy"
        try:
            self.embedder.validate_embeddings(self.vectors)
            if len(self.vectors) != len(self.chunks):
                raise ValueError("Nombre de vecteurs différent du nombre de chunks")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("wb") as stream:
                np.save(stream, self.vectors, allow_pickle=False)
        except (OSError, ValueError, TypeError) as error:
            raise RuntimeError(f"VectorizationPipeline.save_embeddings [{path}] : {error}") from error

    def _reload_chunks(self):
        directory = self.run_directory
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        if manifest["input_sha256"] != self.input_hashes or manifest["errors"]:
            raise ValueError("Les documents ont changé ou le précédent lot était incomplet ; relancer --mode chunking")
        data = (directory / "chunks.jsonl").read_bytes()
        if hashlib.sha256(data).hexdigest() != manifest["artifacts"]["chunks.jsonl"]:
            raise ValueError("Empreinte des chunks incorrecte")
        chunks = [json.loads(line) for line in data.decode("utf-8").splitlines()]
        if [c["chunk_id"] for c in chunks] != manifest["chunk_ids"]:
            raise ValueError("Ordre des chunk_id différent du manifeste")
        # Recalcul déterministe : vérifie également les métadonnées et la configuration.
        expected = [c for document in self.documents for c in self.chunker.create_chunks(document)]
        if chunks != expected:
            raise ValueError("Chunks incompatibles avec la configuration ou les sources")
        self.chunks = chunks

    def _publish(self, embedded: bool):
        directory = self.run_directory
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory, prefix="staging-") as temporary:
            staging = Path(temporary)
            self.save_chunks(staging / "chunks.jsonl")
            artifacts = ["chunks.jsonl"]
            if embedded:
                self.save_embeddings(staging / "embeddings.npy")
                artifacts.append("embeddings.npy")
            self.manifest = {
                "schema_version": 1, "date_traitement": datetime.now(timezone.utc).isoformat(),
                "status": "partial" if self.errors else "complete", "mode": "all" if embedded else "chunking",
                "configuration": {"size": self.chunker.size, "overlap": self.chunker.overlap, "unit": "characters"},
                "documents": len(self.documents), "chunks": len(self.chunks),
                "model": self.embedder.model_name if embedded else None,
                "dimension": self.embedder.dimension if embedded else None,
                "dtype": "float32" if embedded else None, "normalized": embedded,
                "device": self.embedder.device if embedded else None,
                "model_max_seq_length": getattr(self.embedder.model, "max_seq_length", None) if embedded else None,
                "long_chunk_policy": "recursive_nonoverlapping_windows_character_weighted_mean_then_L2" if embedded else None,
                "long_chunks": self.embedder.long_texts if embedded else None,
                "encoded_windows": self.embedder.window_count if embedded else None,
                "embedding_validation": self.embedder.validate_embeddings(self.vectors) if embedded else None,
                "input_sha256": self.input_hashes,
                "chunk_ids": [chunk["chunk_id"] for chunk in self.chunks],
                "errors": self.errors,
                "artifacts": {name: hashlib.sha256((staging / name).read_bytes()).hexdigest() for name in artifacts},
            }
            (staging / "manifest.json").write_text(json.dumps(self.manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            # Le manifeste est le marqueur de validité : il est publié en dernier.
            (directory / "manifest.json").unlink(missing_ok=True)
            if not embedded:
                (directory / "embeddings.npy").unlink(missing_ok=True)
            for name in artifacts + ["manifest.json"]:
                os.replace(staging / name, directory / name)

    def process_all(self, mode: str = "all") -> dict:
        """Chunking seul, embeddings des chunks sauvegardés, ou pipeline complet."""
        try:
            if mode not in {"chunking", "embeddings", "all"}:
                raise ValueError(f"Mode inconnu : {mode}")
            self.chunks, self.rows, self.vectors, self.manifest = [], [], None, None
            self.load_documents()
            if not self.documents:
                self.generate_report()
                raise ValueError("Aucun document valide")
            if mode == "embeddings":
                self._reload_chunks()
            else:
                for document in self.documents:
                    chunks = self.chunker.create_chunks(document)
                    self.chunks.extend(chunks)
                    if not chunks:
                        LOGGER.warning("[WARNING] VectorizationPipeline.process_all [%s] : texte vide", document["source"])
            self.chunker.validate_chunks(self.chunks)
            self.generate_report()
            if not self.chunks:
                raise ValueError("Aucun chunk non vide à sauvegarder/vectoriser")
            if mode != "chunking":
                self.vectors = self.embedder.encode_texts([chunk["text"] for chunk in self.chunks])
                if len(self.vectors) != len(self.chunks):
                    raise ValueError("Correspondance chunks/vecteurs invalide")
                validation = self.embedder.validate_embeddings(self.vectors)
                pd.DataFrame([{**validation, "model": self.embedder.model_name,
                               "size": self.chunker.size, "overlap": self.chunker.overlap,
                               "chunks": len(self.chunks), "device": self.embedder.device,
                               "long_chunks": self.embedder.long_texts,
                               "encoded_windows": self.embedder.window_count}]).to_csv(
                    self.report_directory / f"step3_embeddings_{self.chunker.size}_{self.chunker.overlap}.csv",
                    index=False, encoding="utf-8-sig")
            self._publish(mode != "chunking")
            LOGGER.info("[OK] VectorizationPipeline.process_all [%s] : %s chunks, %s erreurs", self.run_directory, len(self.chunks), len(self.errors))
            return self.manifest
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
            LOGGER.error("[ERREUR] VectorizationPipeline.process_all [%s] : %s", self.run_directory, error)
            raise RuntimeError(f"VectorizationPipeline.process_all [{self.run_directory}] : {error}") from error

    def generate_report(self) -> pd.DataFrame:
        """Rapporte les longueurs, doublons de texte et validations par document."""
        try:
            self.rows = []
            for document in self.documents:
                chunks = [c for c in self.chunks if c["document_id"] == document["document_id"]]
                lengths = [c["length"] for c in chunks]
                validation = self.chunker.validate_chunks(chunks, document)
                self.rows.append({"document_id": document["document_id"], "source": document["source"],
                                  "source_path": document["source_path"], "format": document["format"],
                                  "size": self.chunker.size, "overlap": self.chunker.overlap,
                                  "chunks": len(chunks), "length_mean": float(np.mean(lengths)) if lengths else 0,
                                  "length_min": min(lengths, default=0), "length_max": max(lengths, default=0),
                                  "empty_chunks": sum(not c["text"].strip() for c in chunks),
                                  "duplicate_texts": len(chunks) - len({c["text"] for c in chunks}),
                                  "missing_non_whitespace": validation["missing_non_whitespace"],
                                  "status": "success" if chunks else "warning_empty", "error": ""})
            self.rows.extend({"source": item["source"], "status": "failure", "error": item["error"]} for item in self.errors)
            frame = pd.DataFrame(self.rows)
            self.report_directory.mkdir(parents=True, exist_ok=True)
            frame.to_csv(self.report_directory / f"step3_documents_{self.chunker.size}_{self.chunker.overlap}.csv", index=False, encoding="utf-8-sig")
            return frame
        except (OSError, ValueError, TypeError) as error:
            raise RuntimeError(f"VectorizationPipeline.generate_report [{self.report_directory}] : {error}") from error

    def compare_configurations(self) -> pd.DataFrame:
        """Mesure trois découpages sans charger le modèle ni désigner un optimum."""
        try:
            summaries = []
            for size, overlap in [(300, 60), (500, 100), (800, 160)]:
                pipeline = VectorizationPipeline(self.input_directory, self.output_directory,
                                                 self.report_directory, size, overlap, self.embedder)
                pipeline.process_all("chunking")
                lengths = [c["length"] for c in pipeline.chunks]
                counts = Counter(c["text"] for c in pipeline.chunks)
                summaries.append({"size": size, "overlap": overlap, "documents": len(pipeline.documents),
                                  "chunks": len(lengths), "length_mean": float(np.mean(lengths)),
                                  "length_min": min(lengths), "length_max": max(lengths), "empty_chunks": 0,
                                  "duplicate_texts": sum(n - 1 for n in counts.values()),
                                  "duplicate_ids": len(pipeline.chunks) - len({c["chunk_id"] for c in pipeline.chunks}),
                                  "missing_non_whitespace": sum(row.get("missing_non_whitespace", 0) for row in pipeline.rows),
                                  "errors": len(pipeline.errors), "validation": "partial" if pipeline.errors else "valid"})
            frame = pd.DataFrame(summaries)
            frame.to_csv(self.report_directory / "step3_comparison.csv", index=False, encoding="utf-8-sig")
            return frame
        except (OSError, ValueError, RuntimeError) as error:
            raise RuntimeError(f"VectorizationPipeline.compare_configurations : {error}") from error

    def display_summary(self) -> None:
        """Affiche uniquement les compteurs calculés par cette exécution."""
        print("\n===== WEBCOGNITIVE — ÉTAPE 3 =====")
        print(f"Documents traités : {len(self.documents)}\nChunks générés : {len(self.chunks)}")
        print(f"Taille des chunks : {self.chunker.size} caractères\nOverlap maximal : {self.chunker.overlap}")
        print(f"Modèle : {self.embedder.model_name if self.vectors is not None else 'Non exécuté'}")
        print(f"Dimension : {self.vectors.shape[1] if self.vectors is not None else 'Non exécutée'}")
        print(f"Embeddings générés : {len(self.vectors) if self.vectors is not None else 0}")
        print(f"Vecteurs normalisés : {len(self.vectors) if self.vectors is not None else 'Non exécutée'}")
        print("Tests réussis : Non exécutés par cette commande (utiliser pytest)")
        print(f"Erreurs documentaires : {len(self.errors)}")
