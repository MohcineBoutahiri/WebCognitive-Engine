import hashlib
import json
from pathlib import Path
import pandas as pd
import pytest
from src.ingestion.ingestion_pipeline import IngestionPipeline
from src.ingestion.docx_extractor import DOCXExtractor


def test_mixed_failure_and_rerun(tmp_path, pdf_factory, docx_factory):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "a_bad.pdf").write_bytes(b"bad PDF")
    (raw / "test.txt").write_text("Sécurité", encoding="utf-8")
    (raw / "test.html").write_text("<main>HTML texte</main>", encoding="utf-8")
    pdf_factory(raw / "test.pdf", ["PDF texte"])
    docx_factory(raw / "test.docx")
    sub = raw / "nested"
    sub.mkdir()
    (sub / "test.txt").write_text("Autre texte", encoding="utf-8")
    pipeline = IngestionPipeline(raw, tmp_path / "out", tmp_path / "report.csv")
    frame = pipeline.process_all()
    assert len(frame) == 6
    assert (frame.status == "échec").sum() == 1
    assert "PDFExtractor" in frame.iloc[0].error
    assert len(list((tmp_path / "out").rglob("*.json"))) == 5
    pipeline.process_all()
    assert len(list((tmp_path / "out").rglob("*.json"))) == 5
    assert len(pd.read_csv(tmp_path / "report.csv")) == 6
    pipeline.display_summary()
    # Un fichier devenu invalide ne doit pas garder un ancien JSON exploitable.
    (raw / "test.pdf").write_bytes(b"bad")
    pipeline.process_all()
    assert not (tmp_path / "out/test.pdf.json").exists()


def test_missing_and_empty(tmp_path):
    pipeline = IngestionPipeline(tmp_path / "missing", tmp_path / "out", tmp_path / "report.csv")
    with pytest.raises(OSError, match="discover_files"):
        pipeline.process_all()
    (tmp_path / "missing").mkdir()
    assert pipeline.process_all().empty
    assert pd.read_csv(tmp_path / "report.csv").empty


def test_protect_raw(tmp_path):
    with pytest.raises(ValueError, match="hors du corpus"):
        IngestionPipeline(tmp_path, tmp_path / "processed", tmp_path.parent / "report.csv")


@pytest.mark.integration
def test_real_corpus(tmp_path):
    raw = Path(__file__).resolve().parents[2] / "data/raw"
    if not raw.exists():
        pytest.skip("Corpus réel absent")
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in raw.rglob("*") if p.is_file()}
    pipeline = IngestionPipeline(raw, tmp_path / "out", tmp_path / "report.csv")
    frame = pipeline.process_all()
    assert len(frame) == 30
    assert frame["format"].value_counts().to_dict() == {"pdf": 12, "html": 11, "docx": 4, "txt": 3}
    assert not (frame.status == "échec").any()
    assert (frame.cleaned_characters > 0).all()
    special = raw / "docx/04_ANSSI_Simulation_Cahier_des_charges.docx"
    boxes = DOCXExtractor().extract_textboxes(special)
    assert boxes and any(box.strip() for box in boxes)
    output = tmp_path / "out/docx" / (special.name + ".json")
    document = json.loads(output.read_text(encoding="utf-8"))
    assert document["metadata"]["textboxes"] > 0
    for box in boxes:
        assert box.strip() in document["raw_text"]
    for path in (tmp_path / "out").rglob("*.json"):
        document = json.loads(path.read_text(encoding="utf-8"))
        assert document["metadata"]["file_size"] > 0
        assert document["nombre_caracteres"] == len(document["cleaned_text"])
        assert (raw / document["source_path"]).is_file()
    assert before == {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in raw.rglob("*") if p.is_file()}
