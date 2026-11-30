import hashlib
import json
from pathlib import Path
import pandas as pd
import pytest
from src.analytics import AnalyticsError, CorpusAnalyzer, ChunkAnalyzer, KeywordAnalyzer, AnalyticsService


def test_document_loading_lengths_and_formats(analytics_data):
    analyzer = CorpusAnalyzer(analytics_data[0])
    documents = analyzer.load_documents()
    frame = analyzer.build_dataframe()
    assert len(documents) == 2 and frame.characters.sum() == sum(len(d["cleaned_text"]) for d in documents)
    stats = analyzer.calculate_format_statistics(frame).set_index("format")
    assert stats.loc["PDF", "documents"] == 1 and stats.loc["HTML", "documents"] == 0
    assert stats.loc["PDF", "characters"] == frame.iloc[0].characters
    assert frame.iloc[0].file_bytes == 200


@pytest.mark.parametrize("mutation", ["json", "schema", "length", "duplicate", "numeric", "empty_directory"])
def test_invalid_documents_fail_clearly(analytics_data, mutation):
    processed, _ = analytics_data
    p = processed / "a.json"
    d = json.loads(p.read_text())
    if mutation == "json": p.write_text("{broken")
    elif mutation == "schema": p.write_text("[]")
    elif mutation == "length": d["nombre_caracteres"] = -1; p.write_text(json.dumps(d))
    elif mutation == "duplicate": (processed / "duplicate.json").write_text(json.dumps(d))
    elif mutation == "numeric": d["metadata"]["file_size"] = "bad"; p.write_text(json.dumps(d))
    else:
        for file in processed.glob("*.json"): file.unlink()
    with pytest.raises(AnalyticsError): CorpusAnalyzer(processed).load_documents()


def test_chunk_distribution_and_counts(analytics_data):
    analyzer = ChunkAnalyzer(analytics_data[1])
    frame = analyzer.load_chunk_metadata()
    stats = analyzer.calculate_distribution(frame)
    assert stats == {"count": 3, "mean": 34 / 3, "minimum": 9, "maximum": 15, "median": 10.0}
    assert dict(analyzer.chunks_per_document(frame).values) == {"a": 2, "b": 1}
    assert analyzer.calculate_distribution(frame.iloc[:0])["mean"] is None


@pytest.mark.parametrize("mutation", ["missing", "hash", "order", "duplicate", "offset", "length", "configuration", "status"])
def test_invalid_chunks_degrade_without_losing_corpus(analytics_data, mutation):
    processed, bundle = analytics_data
    p = bundle / "manifest.json"
    m = json.loads(p.read_text())
    c = bundle / "chunks.jsonl"
    if mutation == "missing": c.unlink()
    elif mutation == "hash": c.write_text("broken")
    elif mutation == "order": m["chunk_ids"].reverse()
    elif mutation == "configuration": m["configuration"]["overlap"] = 999
    elif mutation == "status": m["status"] = "indexing"
    else:
        rows = [json.loads(line) for line in c.read_text().splitlines()]
        if mutation == "duplicate": rows[1]["chunk_id"] = rows[0]["chunk_id"]
        elif mutation == "offset": rows[0]["end_char"] = 999
        else: rows[0]["length"] = 999
        raw = "\n".join(json.dumps(row) for row in rows).encode()
        c.write_bytes(raw)
        m["artifacts"]["chunks.jsonl"] = hashlib.sha256(raw).hexdigest()
    p.write_text(json.dumps(m))
    result = AnalyticsService(processed, bundle).get_analytics()
    assert result["summary"]["documents"] == 2 and result["summary"]["chunks"] is None
    assert result["warnings"] and result["chunk_statistics"] is None
    assert result["keyword_frequencies"]


@pytest.mark.parametrize("text,expected", [
    ("L’hameçonnage et l'hameçonnage", {"hameçonnage": 2}),
    ("RANÇONGICIELS rançongiciel", {"rançongiciel": 2}),
    ("pre\u0301vention prévention", {"prévention": 2}),
    ("Sauvegarde sauvegardes ransomware phishing", {"sauvegarde": 2, "ransomware": 1, "phishing": 1}),
    ("le la les de des du et pour avec 123", {}),
])
def test_french_keywords(text, expected):
    assert KeywordAnalyzer().count_keywords(text) == expected


def test_keywords_use_document_text_not_overlapping_chunks(analytics_service):
    result = analytics_service.get_analytics(keyword="sauvegardes")
    assert result["keyword_frequencies"][0]["occurrences"] == 3
    assert result["keyword_frequencies"][0]["documents"] == 2
    themes = {r["keyword"]: r["occurrences"] for r in result["theme_frequencies"]}
    assert themes["rançongiciel"] == 1 and themes["ransomware"] == 1 and themes["cyberattaque"] == 0


@pytest.mark.parametrize("formats,ids,expected", [(["PDF"], None, 1), (["TXT"], ["a"], 0), ([], None, 0), (None, [], 0), (None, ["b"], 1)])
def test_filters_and_empty_selection(analytics_service, formats, ids, expected):
    result = analytics_service.get_analytics(formats=formats, document_ids=ids)
    assert result["summary"]["documents"] == expected
    assert sum(r["documents"] for r in result["format_distribution"]) == expected
    assert sum(r["characters"] for r in result["documents"]) == result["summary"]["characters"]
    assert sum(r["count"] for r in result["chunk_histogram"]) == result["summary"]["chunks"]


@pytest.mark.parametrize("kwargs", [{"formats": ["EXE"]}, {"document_ids": ["../secret"]}, {"top_n": 0}, {"top_n": 51}, {"keyword": "x"*101}])
def test_invalid_filters(analytics_service, kwargs):
    with pytest.raises(ValueError): analytics_service.get_analytics(**kwargs)


def test_limit_filter_scope_and_cache_invalidation(analytics_service, analytics_data):
    first = analytics_service.get_analytics(top_n=1, keyword="sauvegarde")
    assert len(first["keyword_frequencies"]) == 1 and len(first["chunks_per_document"]) == 1
    assert first["summary"]["documents"] == 2
    signature = analytics_service._signature
    assert analytics_service.get_analytics()["summary"] == first["summary"]
    assert signature == analytics_service._signature
    p = analytics_data[0] / "b.json"
    d = json.loads(p.read_text()); d["cleaned_text"] += " supplémentaire"; d["nombre_caracteres"] = len(d["cleaned_text"])
    p.write_text(json.dumps(d))
    assert analytics_service.get_analytics()["summary"]["characters"] > first["summary"]["characters"]
    assert analytics_service._signature != signature


def test_exports_and_source_integrity(analytics_service, analytics_data, tmp_path):
    files = list(tmp_path.rglob("*.json")) + list(tmp_path.rglob("*.jsonl"))
    before = {p: p.read_bytes() for p in files}
    names = analytics_service.generate_reports(tmp_path / "reports")
    assert len(names) == 8
    assert pd.read_csv(tmp_path / "reports/corpus_summary.csv").iloc[0].documents == 2
    assert {p: p.read_bytes() for p in files} == before
    with pytest.raises(AnalyticsError): analytics_service.generate_reports(analytics_data[0])


@pytest.mark.integration
def test_real_artifacts_read_only_and_consistent():
    root = Path(__file__).resolve().parents[2]
    files = [p for p in (root / "data").rglob("*") if p.is_file()]
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    service = AnalyticsService(root / "data/processed", root / "data/vectorized/size_500_overlap_100")
    data = service.get_analytics(top_n=50)
    assert data["summary"]["documents"] == 30 and data["summary"]["chunks"] == 2768
    assert data["summary"]["characters"] == 894958 and data["summary"]["indexed_vectors"] is None
    assert {r["format"]: r["documents"] for r in data["format_distribution"]} == {"PDF": 12, "HTML": 11, "DOCX": 4, "TXT": 3}
    assert [r["chunks"] for r in data["configurations"]] == [4526, 2768, 1672]
    assert data["chunk_statistics"]["minimum"] == 137 and data["chunk_statistics"]["maximum"] == 500
    assert not data["warnings"]
    assert {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in files} == before
