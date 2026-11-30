from frontend.api_client import Source
from frontend.source_renderer import SourceRenderer


def test_preserves_reported_pages_and_missing_page(reply_payload):
    source = Source.model_validate(reply_payload["sources"][0])
    assert SourceRenderer.page_label(source) == "Page 9"
    source.page = None
    source.pages = [{"page_number": 4}, {"page_number": 9}, {"page_number": 4}]
    assert SourceRenderer.page_label(source) == "Pages 4, 9"
    source.pages = [{"page_number": None}, {"page_number": True}, {"page_number": -1}, {"page_number": "7"}]
    assert SourceRenderer.page_label(source) == "Page non renseignée"


def test_format_comes_from_name_not_chunk_or_page(reply_payload):
    source = Source.model_validate(reply_payload["sources"][0])
    assert SourceRenderer.format_label(source) == "PDF"
    source.document = "document.TXT"
    assert SourceRenderer.format_label(source) == "TXT"
    source.document = "sans_extension"
    assert SourceRenderer.format_label(source) == "Format non renseigné"
