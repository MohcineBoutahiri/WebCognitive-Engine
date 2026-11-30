from src.ingestion.ingestion_pipeline import IngestionPipeline


def test_multipage_empty_pdf_is_reported_empty(tmp_path, pdf_factory, capsys):
    raw = tmp_path / "raw"
    raw.mkdir()
    pdf_factory(raw / "empty.pdf", ["", ""])
    pipeline = IngestionPipeline(raw, tmp_path / "out", tmp_path / "report.csv")
    frame = pipeline.process_all()
    assert frame.iloc[0].status == "avertissement"
    assert frame.iloc[0].cleaned_characters == 0
    pipeline.display_summary()
    assert "Documents vides : 1" in capsys.readouterr().out
