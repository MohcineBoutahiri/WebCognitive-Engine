import os
import numpy as np
import pytest
from src.vectorization import LocalEmbedder


def test_batches_order_and_norms(fake_model):
    texts = [f"Texte {i}" for i in range(7)]
    embedder = LocalEmbedder(model=fake_model, batch_size=3)
    result = embedder.encode_texts(texts)
    assert [len(call) for call in fake_model.calls] == [3, 3, 1]
    assert result.shape == (7, 384)
    assert result.dtype == np.float32
    assert np.allclose(np.linalg.norm(result, axis=1), 1)
    expected = embedder.normalize_vectors(fake_model.encode(texts))
    np.testing.assert_allclose(result, expected, atol=1e-6)


@pytest.mark.parametrize("kind", ["nan", "inf", "zero", "dimension", "dtype", "empty"])
def test_invalid_vectors(kind):
    vectors = np.ones((2, 384), dtype=np.float32)
    if kind == "nan": vectors[0, 0] = np.nan
    if kind == "inf": vectors[0, 0] = np.inf
    if kind == "zero": vectors[0] = 0
    if kind == "dimension": vectors = vectors[:, :10]
    if kind == "dtype": vectors = vectors.astype(np.float64)
    if kind == "empty": vectors = vectors[:0]
    with pytest.raises(ValueError, match="validate_embeddings"):
        LocalEmbedder().validate_embeddings(vectors, normalized=False)


def test_empty_and_dimension_errors(fake_model):
    with pytest.raises(RuntimeError, match="liste non vide"):
        LocalEmbedder(model=fake_model).encode_texts([])
    with pytest.raises(RuntimeError, match="Dimension"):
        LocalEmbedder(model=fake_model, dimension=3).load_model()
    with pytest.raises(ValueError):
        LocalEmbedder(batch_size=0)


def test_long_windows_no_truncation(fake_model):
    class Tokenizer:
        def encode(self, text, **kwargs):
            assert kwargs["truncation"] is False
            return list(range(len(text) + 2))
    fake_model.tokenizer = Tokenizer()
    fake_model.max_seq_length = 12
    embedder = LocalEmbedder(model=fake_model, batch_size=2)
    text = "Un texte long dont tous les caractères doivent être traités."
    vectors = embedder.encode_texts([text])
    pieces = [piece for call in fake_model.calls for piece in call]
    assert "".join(pieces) == text
    assert max(map(len, pieces)) <= 10
    assert embedder.long_texts == 1
    assert embedder.window_count == len(pieces)
    assert vectors.shape == (1, 384)


@pytest.mark.real_model
@pytest.mark.skipif(os.environ.get("WEBCOGNITIVE_REAL_MODEL") != "1", reason="Activer WEBCOGNITIVE_REAL_MODEL=1 pour le vrai modèle local")
def test_real_local_model():
    embedder = LocalEmbedder(batch_size=2, offline=True, cache_folder=os.environ.get("WEBCOGNITIVE_MODEL_CACHE"))
    vectors = embedder.encode_texts(["Une sauvegarde protège les données.", "Les rançongiciels chiffrent les fichiers.", "Cybersécurité des organisations. " * 30])
    assert vectors.shape == (3, 384)
    assert embedder.validate_embeddings(vectors)["valid"]
    assert embedder.long_texts >= 1
