import pytest
from src.ingestion.text_cleaner import TextCleaner


def test_spaces_accents_and_paragraphs():
    assert TextCleaner().clean("  Se\u0301curité\t  française\r\n\r\nSuite\x00 ") == "Sécurité française\n\nSuite"


def test_wrapped_line():
    line = "Cette phrase traite de la protection des organisations contre les attaques informatiques"
    assert TextCleaner().clean(line + "\nsuite de la phrase") == line + " suite de la phrase"


def test_technical_data():
    text = "https://cert.ssi.gouv.fr/ 192.168.0.1 v2.4.1 CERTFR-2025-CTI-003 18/10/2026"
    assert TextCleaner().clean(text) == text


@pytest.mark.parametrize("value", [None, 3, b"texte", []])
def test_invalid(value):
    with pytest.raises(TypeError, match="TextCleaner.clean"):
        TextCleaner().clean(value)
