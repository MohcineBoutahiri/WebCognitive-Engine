"""Extraction PDF page par page, sans OCR."""

from collections import Counter
from pathlib import Path
import math
import pdfplumber
from .base_extractor import BaseExtractor, ExtractionResult, contextual_errors


class PDFExtractor(BaseExtractor):
    """Préserve le texte brut et signale les marges répétées."""

    @contextual_errors
    def extract_pages(self, file_path: Path) -> list[dict]:
        """Retourne chaque page, y compris celles sans texte."""
        with pdfplumber.open(file_path) as pdf:
            return [{"page_number": number, "raw_text": page.extract_text(x_tolerance=1) or ""}
                    for number, page in enumerate(pdf.pages, 1)]

    @contextual_errors
    def extract(self, file_path: Path) -> ExtractionResult:
        """Détecte les premières/dernières lignes répétées sans les supprimer."""
        pages = self.extract_pages(file_path)
        counts = Counter()
        for page in pages:
            lines = [line.strip() for line in page["raw_text"].splitlines() if line.strip()]
            counts.update(set(lines[:1] + lines[-1:]))
        repeated = sorted(line for line, count in counts.items() if len(pages) >= 3 and count >= max(3, math.ceil(len(pages) * .6)))
        empty = [p["page_number"] for p in pages if not p["raw_text"].strip()]
        warnings = []
        if empty:
            warnings.append(f"Pages sans texte, potentiellement scannées (sans OCR) : {empty}")
        if repeated:
            warnings.append("Marges répétées détectées et conservées par prudence ; voir metadata.repeated_margins.")
        return ExtractionResult("\n\n".join(p["raw_text"] for p in pages), pages,
                                {"pages": len(pages), "empty_pages": empty, "repeated_margins": repeated}, warnings)
