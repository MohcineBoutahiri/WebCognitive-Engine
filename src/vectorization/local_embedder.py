"""Encodage local en lots et validation numérique explicite."""

import logging
import numpy as np

LOGGER = logging.getLogger("step3")
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class LocalEmbedder:
    """Charge MiniLM et produit un vecteur float32 normalisé par chunk."""

    def __init__(self, model_name: str = MODEL_NAME, batch_size: int = 32,
                 offline: bool = True, cache_folder=None, device: str | None = None,
                 model=None, dimension: int = 384):
        if type(batch_size) is not int or batch_size < 1 or type(dimension) is not int or dimension < 1:
            raise ValueError("LocalEmbedder.__init__ : batch_size et dimension doivent être des entiers positifs")
        if device not in {None, "cpu", "cuda"}:
            raise ValueError("LocalEmbedder.__init__ : device doit être cpu ou cuda")
        self.model_name, self.batch_size, self.dimension = model_name, batch_size, dimension
        self.offline, self.cache_folder, self.device = offline, cache_folder, device
        self.model = model
        self.long_texts = 0
        self.window_count = 0

    def load_model(self):
        """Charge uniquement le cache en mode hors ligne, sans service d'IA distant."""
        try:
            if self.model is None:
                import torch
                from sentence_transformers import SentenceTransformer
                self.device = self.device or ("cuda" if torch.cuda.is_available() else "cpu")
                if self.device == "cuda" and not torch.cuda.is_available():
                    raise ValueError("CUDA demandé mais indisponible")
                LOGGER.info("[INFO] LocalEmbedder.load_model [%s] : %s, offline=%s", self.model_name, self.device, self.offline)
                self.model = SentenceTransformer(self.model_name, device=self.device,
                                                 cache_folder=self.cache_folder,
                                                 local_files_only=self.offline, trust_remote_code=False)
            get_dimension = getattr(self.model, "get_embedding_dimension", None) or self.model.get_sentence_embedding_dimension
            actual_dimension = get_dimension()
            if actual_dimension != self.dimension:
                raise ValueError(f"Dimension attendue : {self.dimension}, modèle : {actual_dimension}")
            return self.model
        except ImportError as error:
            raise RuntimeError("LocalEmbedder.load_model : dépendance absente ; installer requirements.txt") from error
        except (OSError, ValueError, RuntimeError) as error:
            raise RuntimeError(f"LocalEmbedder.load_model [{self.model_name}] : modèle absent/incompatible ou accès impossible. Télécharger une fois avec --allow-download, puis utiliser --offline. Détails : {error}") from error

    def _windows(self, text: str) -> list[str]:
        tokenizer = getattr(self.model, "tokenizer", None)
        limit = getattr(self.model, "max_seq_length", None)
        if tokenizer is None or not limit:
            return [text]
        pending, windows = [text], []
        while pending:
            part = pending.pop()
            tokens = tokenizer.encode(part, add_special_tokens=True, truncation=False, verbose=False)
            if len(tokens) <= limit:
                windows.append(part)
                continue
            if len(part) < 2:
                raise ValueError("Impossible de respecter la limite de tokens du modèle")
            middle = len(part) // 2
            boundary = part.rfind(" ", 1, middle + 1)
            middle = boundary + 1 if boundary > 0 else middle
            # Pile LIFO : partie gauche traitée avant la partie droite.
            pending.extend([part[middle:], part[:middle]])
        return windows

    def encode_texts(self, texts: list[str]) -> np.ndarray:
        """Encode en lots ; les longues entrées sont moyennées par fenêtres sans troncature."""
        try:
            if not isinstance(texts, list) or not texts or any(not isinstance(t, str) or not t.strip() for t in texts):
                raise ValueError("Une liste non vide de textes non vides est requise")
            self.load_model()
            self.long_texts = self.window_count = 0
            vectors = []
            for start in range(0, len(texts), self.batch_size):
                pieces, groups = [], []
                for text in texts[start:start + self.batch_size]:
                    windows = self._windows(text)
                    self.long_texts += len(windows) > 1
                    groups.append((len(pieces), len(pieces) + len(windows), [len(w) for w in windows]))
                    pieces.extend(windows)
                encoded_parts = []
                for offset in range(0, len(pieces), self.batch_size):
                    encoded = np.asarray(self.model.encode(pieces[offset:offset + self.batch_size],
                                         batch_size=self.batch_size, convert_to_numpy=True,
                                         normalize_embeddings=False, show_progress_bar=False), dtype=np.float32)
                    self.validate_embeddings(encoded, normalized=False)
                    if len(encoded) != len(pieces[offset:offset + self.batch_size]):
                        raise ValueError("Le modèle a changé le nombre de lignes")
                    encoded_parts.append(encoded)
                encoded = np.concatenate(encoded_parts)
                for first, last, weights in groups:
                    vectors.append(np.average(encoded[first:last], axis=0, weights=weights))
                self.window_count += len(pieces)
                LOGGER.info("[INFO] LocalEmbedder.encode_texts : chunks %s à %s / %s", start, start + len(groups), len(texts))
            if self.long_texts:
                LOGGER.warning("[WARNING] LocalEmbedder.encode_texts : %s chunks longs, %s fenêtres au total, moyenne pondérée par caractères", self.long_texts, self.window_count)
            result = self.normalize_vectors(np.asarray(vectors, dtype=np.float32))
            self.validate_embeddings(result)
            return result
        except (TypeError, ValueError, OSError, RuntimeError) as error:
            raise RuntimeError(f"LocalEmbedder.encode_texts [{self.model_name}] : {error}") from error

    def normalize_vectors(self, vectors: np.ndarray) -> np.ndarray:
        """Normalise en L2 après contrôle des valeurs et vecteurs nuls."""
        try:
            values = np.asarray(vectors, dtype=np.float32)
            self.validate_embeddings(values, normalized=False)
            norms = np.linalg.norm(values.astype(np.float64), axis=1, keepdims=True)
            return (values / norms).astype(np.float32)
        except (TypeError, ValueError) as error:
            raise ValueError(f"LocalEmbedder.normalize_vectors : {error}") from error

    def validate_embeddings(self, vectors: np.ndarray, normalized: bool = True) -> dict:
        """Refuse dimension, type, NaN, infinis et normes incompatibles."""
        try:
            if not isinstance(vectors, np.ndarray) or vectors.ndim != 2 or vectors.shape[0] == 0 or vectors.shape[1] != self.dimension:
                raise ValueError(f"Matrice non vide attendue de dimension (*, {self.dimension})")
            if vectors.dtype != np.float32 or not np.isfinite(vectors).all():
                raise ValueError("Valeurs float32 finies requises")
            norms = np.linalg.norm(vectors.astype(np.float64), axis=1)
            if (norms <= 1e-12).any():
                raise ValueError("Vecteur nul ou quasi nul")
            if normalized and not np.allclose(norms, 1, atol=1e-5, rtol=1e-5):
                raise ValueError("Normes L2 différentes de 1")
            return {"valid": True, "rows": len(vectors), "dimension": self.dimension,
                    "norm_min": float(norms.min()), "norm_max": float(norms.max())}
        except (TypeError, ValueError) as error:
            raise ValueError(f"LocalEmbedder.validate_embeddings : {error}") from error
