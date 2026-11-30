import json
import pytest
from src.ingestion.document_processor import DocumentProcessor
from src.ingestion.base_extractor import ExtractionError


def test_metadata_stability_and_export(tmp_path):
    path = tmp_path / "test.txt"
    path.write_text("Sécurité", encoding="utf-8")
    processor = DocumentProcessor(tmp_path)
    first = processor.process_document(path)
    assert first["document_id"] == processor.process_document(path)["document_id"]
    assert first["metadata"]["file_size"] == path.stat().st_size
    assert first["metadata"]["pages"] is None
    output = tmp_path / "out.json"
    processor.save_json(first, output)
    assert json.loads(output.read_text(encoding="utf-8"))["cleaned_text"] == "Sécurité"
    with pytest.raises(ExtractionError, match="Format"):
        processor.detect_format(tmp_path / "file.exe")


def test_pdf_offsets(tmp_path, pdf_factory):
    path = pdf_factory(tmp_path / "test.pdf", ["First", "Second"])
    document = DocumentProcessor(tmp_path).process_document(path)
    for page in document["pages"]:
        assert document["cleaned_text"][page["cleaned_start"]:page["cleaned_end"]] == page["cleaned_text"]
