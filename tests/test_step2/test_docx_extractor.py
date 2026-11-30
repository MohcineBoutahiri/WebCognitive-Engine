import pytest
from docx import Document
from src.ingestion.docx_extractor import DOCXExtractor
from src.ingestion.base_extractor import ExtractionError


def test_blocks(tmp_path, docx_factory):
    path = docx_factory(tmp_path / "test.docx")
    extractor = DOCXExtractor()
    result = extractor.extract(path)
    for phrase in ["Paragraphe classique", "Cellule A", "Cellule B", "Contenu zone dessin"]:
        assert result.raw_text.count(phrase) == 1
    assert result.raw_text.index("Cellule A") < result.raw_text.index("Contenu zone dessin")
    assert extractor.extract_textboxes(path)[0].strip() == "Contenu zone dessin"
    assert extractor.extract_paragraphs(Document(path))[0] == "Paragraphe classique"
    assert "Cellule A" in extractor.extract_tables(Document(path))[0]


def test_invalid(tmp_path):
    path = tmp_path / "bad.docx"
    path.write_bytes(b"bad")
    with pytest.raises(ExtractionError, match="DOCXExtractor"):
        DOCXExtractor().extract(path)
