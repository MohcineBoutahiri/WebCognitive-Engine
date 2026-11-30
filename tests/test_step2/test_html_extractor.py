from src.ingestion.html_extractor import HTMLExtractor


def test_main(tmp_path):
    path = tmp_path / "test.html"
    path.write_text('<title>Titre</title><nav>MENU</nav><main><h1>Sécurité</h1><p>Un <b>texte</b> utile.</p><script>BAD</script></main><footer>PIED</footer>', encoding="utf-8")
    result = HTMLExtractor().extract(path)
    assert all(word in result.raw_text for word in ["Sécurité", "texte", "utile"])
    assert all(word not in result.raw_text for word in ["MENU", "BAD", "PIED"])
    assert result.metadata["title"] == "Titre"


def test_malformed(tmp_path):
    path = tmp_path / "test.html"
    path.write_text("<article><p>Ransomware<b>attaque", encoding="utf-8")
    assert "Ransomware" in HTMLExtractor().extract(path).raw_text
