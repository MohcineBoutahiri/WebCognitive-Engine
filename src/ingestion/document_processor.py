"""Coordination de l'extraction, du nettoyage et de la provenance."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
from .base_extractor import contextual_errors
from .pdf_extractor import PDFExtractor
from .html_extractor import HTMLExtractor
from .docx_extractor import DOCXExtractor
from .txt_extractor import TXTExtractor
from .text_cleaner import TextCleaner


class DocumentProcessor:
    """Construit un document JSON indépendant des futures étapes."""

    EXTRACTORS = {"pdf": PDFExtractor, "html": HTMLExtractor, "docx": DOCXExtractor, "txt": TXTExtractor}

    def __init__(self, raw_directory: Path):
        self.raw_directory = Path(raw_directory).resolve()
        self.cleaner = TextCleaner()

    @contextual_errors
    def detect_format(self, file_path: Path) -> str:
        """Sélectionne le format par extension ; le parseur valide le contenu."""
        extension = Path(file_path).suffix.lower().lstrip(".")
        format_name = "html" if extension == "htm" else extension
        if format_name not in self.EXTRACTORS:
            raise ValueError(f"Format non pris en charge : {extension}")
        return format_name

    @contextual_errors
    def build_metadata(self, file_path: Path) -> dict:
        """Calcule taille et SHA-256 à partir du fichier original."""
        path = Path(file_path)
        return {"file_size": path.stat().st_size, "pages": None,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

    @contextual_errors
    def process_document(self, file_path: Path) -> dict:
        """Extrait puis nettoie et conserve les pages avec leurs positions."""
        path = Path(file_path).resolve()
        relative = path.relative_to(self.raw_directory).as_posix()
        format_name = self.detect_format(path)
        metadata = self.build_metadata(path)
        result = self.EXTRACTORS[format_name]().extract(path)
        metadata.update(result.metadata)
        pages = []
        parts = []
        offset = 0
        for page in result.pages:
            cleaned = self.cleaner.clean(page["raw_text"])
            pages.append({**page, "cleaned_text": cleaned, "cleaned_start": offset,
                          "cleaned_end": offset + len(cleaned)})
            parts.append(cleaned)
            offset += len(cleaned) + 2
        cleaned_text = "\n\n".join(parts) if pages else self.cleaner.clean(result.raw_text)
        warnings = list(result.warnings)
        if not cleaned_text.strip():
            cleaned_text = ""
            warnings.append("Document vide après extraction et nettoyage.")
        document = {
            "document_id": hashlib.sha256(relative.encode("utf-8")).hexdigest(),
            "source": path.name, "source_path": relative, "format": format_name,
            "date_traitement": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata, "raw_text": result.raw_text, "cleaned_text": cleaned_text,
            "nombre_caracteres": len(cleaned_text), "warnings": warnings,
        }
        if pages:
            document["pages"] = pages
        return document

    def save_json(self, document: dict, output_path: Path) -> None:
        """Écrit atomiquement le JSON UTF-8 pour éviter un export incomplet."""
        temporary = None
        try:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output_path.parent,
                                             suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
                json.dump(document, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
            os.replace(temporary, output_path)
        except (OSError, TypeError, ValueError) as error:
            raise OSError(f"DocumentProcessor.save_json [{output_path}] : {error}") from error
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()
