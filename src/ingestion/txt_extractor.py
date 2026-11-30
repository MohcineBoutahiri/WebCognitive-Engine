"""Lecture stricte des fichiers texte locaux."""

from pathlib import Path
from .base_extractor import BaseExtractor, ExtractionResult, contextual_errors


class TXTExtractor(BaseExtractor):
    """Reconnaît UTF-8, UTF-8 BOM puis Windows-1252."""

    @contextual_errors
    def read_with_encoding(self, file_path: Path) -> tuple[str, str]:
        """Retourne le texte et l'encodage sans remplacement de caractères."""
        data = Path(file_path).read_bytes()
        try:
            return data.decode("utf-8-sig"), "utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf-8"
        except UnicodeDecodeError:
            return data.decode("cp1252", errors="strict"), "windows-1252"

    @contextual_errors
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extrait le fichier et signale un encodage de repli."""
        text, encoding = self.read_with_encoding(file_path)
        warnings = ["Décodage de repli Windows-1252 ; encodage à vérifier."] if encoding == "windows-1252" else []
        return ExtractionResult(text, metadata={"encoding": encoding}, warnings=warnings)
