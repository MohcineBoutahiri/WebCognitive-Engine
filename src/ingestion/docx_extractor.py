"""Lecture Word avec parcours XML incluant les zones de dessin."""

from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
from .base_extractor import BaseExtractor, ExtractionResult, contextual_errors


class DOCXExtractor(BaseExtractor):
    """Lit chaque nœud textuel une seule fois dans l'ordre XML."""

    def _walk(self, node):
        if node.tag.endswith("}AlternateContent"):
            # Choice et Fallback représentent le même dessin : une seule version.
            children = list(node)
            if children:
                yield from self._walk(children[0])
            return
        if node.tag == qn("w:t"):
            yield node.text or ""
        elif node.tag == qn("w:tab"):
            yield "\t"
        elif node.tag in {qn("w:br"), qn("w:cr")}:
            yield "\n"
        for child in node:
            yield from self._walk(child)
        if node.tag in {qn("w:p"), qn("w:tr")}:
            yield "\n\n"
        elif node.tag == qn("w:tc"):
            yield "\t"

    def extract_paragraphs(self, document) -> list[str]:
        """Expose les paragraphes classiques pour l'inspection pédagogique."""
        return [p.text for p in document.paragraphs]

    def extract_tables(self, document) -> list[str]:
        """Expose les tableaux sans répéter les cellules fusionnées."""
        return ["".join(self._walk(table._tbl)) for table in document.tables]

    @contextual_errors
    def extract_textboxes(self, file_path: Path) -> list[str]:
        """Lit les zones de texte directement dans l'arbre XML Word."""
        document = Document(file_path)
        return ["".join(self._walk(box)) for box in document.element.body.iter(qn("w:txbxContent"))]

    @contextual_errors
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extrait paragraphes, tableaux et dessins sans les concaténer deux fois."""
        document = Document(file_path)
        boxes = list(document.element.body.iter(qn("w:txbxContent")))
        return ExtractionResult("".join(self._walk(document.element.body)), metadata={"textboxes": len(boxes)})
