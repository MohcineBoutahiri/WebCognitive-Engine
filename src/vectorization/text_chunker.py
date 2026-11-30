"""Découpage déterministe avec positions exactes dans le texte nettoyé."""

import hashlib
import json
import re


class TextChunker:
    """Découpe en caractères, sans effacer ni réécrire le texte source."""

    def __init__(self, size: int = 500, overlap: int = 100):
        if type(size) is not int or type(overlap) is not int or size < 2 or not 0 <= overlap < size:
            raise ValueError("TextChunker.__init__ : size >= 2 et 0 <= overlap < size, entiers requis")
        self.size, self.overlap = size, overlap

    def _spans(self, text: str) -> list[tuple[int, int]]:
        if not isinstance(text, str):
            raise TypeError("Le texte doit être une chaîne str")
        if not text.strip():
            return []
        spans = []
        start = 0
        while start < len(text):
            end = min(start + self.size, len(text))
            if end < len(text):
                # Une frontière trop proche du début nuirait à la progression.
                minimum = start + max(self.overlap + 1, self.size // 2)
                window = text[start:end]
                for pattern in (r"\n\n", r"[.!?](?:[ \t]+|\n)", r"\s+"):
                    candidates = [start + m.end() for m in re.finditer(pattern, window)
                                  if start + m.end() >= minimum]
                    if candidates:
                        end = candidates[-1]
                        break
            if text[start:end].strip():
                spans.append((start, end))
            if end == len(text):
                break
            next_start = max(start + 1, end - self.overlap)
            # Déplace le début vers la fin du mot, sans créer de trou de couverture.
            while next_start < end and next_start > 0 and not text[next_start - 1].isspace() and not text[next_start].isspace():
                next_start += 1
            start = next_start
        return spans

    def split_text(self, text: str) -> list[str]:
        """Retourne les segments dans l'ordre ; un texte vide produit zéro segment."""
        try:
            return [text[start:end] for start, end in self._spans(text)]
        except (TypeError, ValueError) as error:
            raise ValueError(f"TextChunker.split_text : {error}") from error

    def create_chunks(self, document: dict) -> list[dict]:
        """Conserve métadonnées, pages intersectées et positions documentaires."""
        try:
            text = document["cleaned_text"]
            chunks = []
            for index, (start, end) in enumerate(self._spans(text)):
                identifier = json.dumps([document["document_id"], self.size, self.overlap,
                                         start, end, text[start:end]], ensure_ascii=False)
                pages = [{"page_number": p["page_number"],
                          "document_start": max(start, p["cleaned_start"]),
                          "document_end": min(end, p["cleaned_end"])}
                         for p in document.get("pages", [])
                         if max(start, p["cleaned_start"]) < min(end, p["cleaned_end"])]
                chunks.append({"chunk_id": hashlib.sha256(identifier.encode("utf-8")).hexdigest(),
                               "document_id": document["document_id"], "chunk_index": index,
                               "source": document["source"], "source_path": document["source_path"],
                               "format": document["format"], "metadata": document["metadata"].copy(),
                               "sections": document.get("sections", []), "pages": pages,
                               "start_char": start, "end_char": end,
                               "text": text[start:end], "length": end - start})
            self.validate_chunks(chunks, document)
            return chunks
        except (KeyError, TypeError, ValueError) as error:
            name = document.get("source", "inconnu") if isinstance(document, dict) else "inconnu"
            raise ValueError(f"TextChunker.create_chunks [{name}] : {error}") from error

    def validate_chunks(self, chunks: list[dict], document: dict | None = None) -> dict:
        """Vérifie ordre, unicité, taille et couverture de tout caractère non blanc."""
        try:
            ids = set()
            previous = {}
            coverage = bytearray(len(document["cleaned_text"])) if document else None
            for chunk in chunks:
                if not chunk["text"].strip() or not 0 < chunk["length"] <= self.size:
                    raise ValueError(f"Chunk vide ou trop grand : {chunk['chunk_id']}")
                if chunk["chunk_id"] in ids:
                    raise ValueError(f"Identifiant dupliqué : {chunk['chunk_id']}")
                ids.add(chunk["chunk_id"])
                doc_id = chunk["document_id"]
                if doc_id in previous and chunk["start_char"] <= previous[doc_id]:
                    raise ValueError(f"Ordre invalide : {chunk['chunk_id']}")
                previous[doc_id] = chunk["start_char"]
                if document:
                    start, end = chunk["start_char"], chunk["end_char"]
                    if doc_id != document["document_id"] or not 0 <= start < end <= len(coverage):
                        raise ValueError("Provenance ou positions invalides")
                    if document["cleaned_text"][start:end] != chunk["text"]:
                        raise ValueError("Texte différent de la source")
                    coverage[start:end] = b"\x01" * (end - start)
            missing = sum(not coverage[i] and not char.isspace() for i, char in enumerate(document["cleaned_text"])) if document else None
            if missing:
                raise ValueError(f"Perte de {missing} caractères non blancs")
            return {"valid": True, "chunks": len(chunks), "missing_non_whitespace": missing}
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"TextChunker.validate_chunks : {error}") from error
