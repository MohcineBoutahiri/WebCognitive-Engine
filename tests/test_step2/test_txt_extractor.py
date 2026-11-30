import pytest
from src.ingestion.txt_extractor import TXTExtractor
from src.ingestion.base_extractor import ExtractionError


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1252"])
def test_encodings(tmp_path, encoding):
    path = tmp_path / "texte.txt"
    path.write_bytes("Sécurité à Paris".encode(encoding))
    assert TXTExtractor().extract(path).raw_text == "Sécurité à Paris"


def test_missing(tmp_path):
    with pytest.raises(FileNotFoundError, match="read_with_encoding"):
        TXTExtractor().extract(tmp_path / "absent.txt")


def test_invalid_encoding(tmp_path):
    path = tmp_path / "bad.txt"
    path.write_bytes(b"\x81")
    with pytest.raises(ExtractionError, match="read_with_encoding"):
        TXTExtractor().extract(path)
