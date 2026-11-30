import pytest
from src.vectorization import TextChunker


@pytest.mark.parametrize("size,overlap", [(300, 60), (500, 100), (800, 160), (2, 1), (100, 0)])
def test_coverage_order_and_stability(make_document, size, overlap):
    text = "Prévention des rançongiciels.\n\n" * 120
    document = make_document(text)
    chunker = TextChunker(size, overlap)
    chunks = chunker.create_chunks(document)
    assert chunks == chunker.create_chunks(document)
    assert chunker.validate_chunks(chunks, document)["missing_non_whitespace"] == 0
    assert len({c["chunk_id"] for c in chunks}) == len(chunks)
    assert all(0 < c["length"] <= size for c in chunks)
    assert [c["text"] for c in chunks] == chunker.split_text(text)


@pytest.mark.parametrize("text", ["", " \n\t", "court", "x" * 3000, " \n" * 1000 + "fin"])
def test_short_empty_and_unbroken(make_document, text):
    chunker = TextChunker(30, 29)
    chunks = chunker.create_chunks(make_document(text))
    assert chunker.validate_chunks(chunks, make_document(text))["valid"]
    assert bool(chunks) == bool(text.strip())


@pytest.mark.parametrize("size,overlap", [(0, 0), (100, -1), (100, 100), (100, 101), (True, 0), (30.5, 2)])
def test_invalid_parameters(size, overlap):
    with pytest.raises(ValueError, match="TextChunker"):
        TextChunker(size, overlap)


def test_provenance_and_documents(make_document):
    document = make_document("Page une.\n\nPage deux.")
    document["pages"] = [{"page_number": 1, "cleaned_start": 0, "cleaned_end": 9},
                         {"page_number": 2, "cleaned_start": 11, "cleaned_end": 21}]
    document["sections"] = [{"title": "Origine"}]
    chunk = TextChunker().create_chunks(document)[0]
    assert [p["page_number"] for p in chunk["pages"]] == [1, 2]
    assert chunk["metadata"] == document["metadata"]
    assert chunk["sections"] == document["sections"]
    assert chunk["source_path"] == document["source_path"]
    other = dict(document, document_id="doc2")
    assert TextChunker().create_chunks(other)[0]["chunk_id"] != chunk["chunk_id"]


def test_loss_and_duplicate_detected(make_document):
    document = make_document()
    chunker = TextChunker()
    chunks = chunker.create_chunks(document)
    with pytest.raises(ValueError, match="Perte"):
        chunker.validate_chunks(chunks[1:], document)
    with pytest.raises(ValueError, match="dupliqué"):
        chunker.validate_chunks(chunks + chunks[:1])
    with pytest.raises(ValueError, match="split_text"):
        chunker.split_text(None)
