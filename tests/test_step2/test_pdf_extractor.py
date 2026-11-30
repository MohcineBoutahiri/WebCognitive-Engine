import pytest
from src.ingestion.pdf_extractor import PDFExtractor
from src.ingestion.base_extractor import ExtractionError


def test_pages_and_empty(tmp_path, pdf_factory):
    result = PDFExtractor().extract(pdf_factory(tmp_path / "test.pdf", ["Ransomware", ""]))
    assert result.pages[0]["page_number"] == 1
    assert "Ransomware" in result.pages[0]["raw_text"]
    assert result.metadata["empty_pages"] == [2]
    assert result.metadata["pages"] == 2
    assert result.warnings


def test_repeated_margins_conserved(tmp_path, pdf_factory):
    result = PDFExtractor().extract(pdf_factory(tmp_path / "test.pdf", ["CERT-FR"] * 3))
    assert result.metadata["repeated_margins"] == ["CERT-FR"]
    assert result.raw_text.count("CERT-FR") == 3


def test_corrupt(tmp_path):
    path = tmp_path / "bad.pdf"
    path.write_bytes(b"not PDF")
    with pytest.raises(ExtractionError, match="PDFExtractor"):
        PDFExtractor().extract(path)
