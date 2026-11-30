"""Régressions du diagnostic Windows et de la reprise sans changement d'ACL en test."""
from pathlib import Path
import shutil
import pytest
from src.analytics import AnalyticsError, ChunkAnalyzer


@pytest.mark.parametrize("problem,code", [(PermissionError, "access_denied"), (FileNotFoundError, "missing"), (OSError, "io_error")])
@pytest.mark.parametrize("filename", ["manifest.json", "chunks.jsonl"])
def test_distinguishes_file_access_errors(analytics_data, monkeypatch, problem, code, filename):
    bundle = analytics_data[1]
    method = "read_text" if filename == "manifest.json" else "read_bytes"
    original = getattr(Path, method)
    def fail(path, *args, **kwargs):
        if path == bundle / filename:
            raise problem("private-local-path")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, method, fail)
    with pytest.raises(AnalyticsError) as caught:
        ChunkAnalyzer(bundle).load_chunk_metadata()
    assert caught.value.code == code
    assert "private-local-path" not in str(caught.value)


def test_access_recovery_without_size_or_mtime_change(analytics_service, analytics_data, monkeypatch):
    target = analytics_data[1] / "chunks.jsonl"
    original = Path.read_bytes
    denied = True
    def read(path, *args, **kwargs):
        if denied and path == target:
            raise PermissionError("denied")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "read_bytes", read)
    first = analytics_service.get_analytics()
    signature = analytics_service._signature
    assert first["summary"]["chunks"] is None
    assert first["availability"]["chunks"]["status"] == "access_denied"
    assert first["keyword_frequencies"]
    denied = False
    recovered = analytics_service.get_analytics()
    assert analytics_service._signature == signature
    assert recovered["summary"]["chunks"] == 3 and not recovered["warnings"]


def test_unavailable_history_is_grouped(analytics_service, analytics_data, monkeypatch):
    bundle = analytics_data[1]
    for name in ("size_300_overlap_60", "size_800_overlap_160"):
        shutil.copytree(bundle, bundle.parent / name)
    original = Path.read_bytes
    def fail(path, *args, **kwargs):
        if path.name == "chunks.jsonl": raise PermissionError("denied")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "read_bytes", fail)
    data = analytics_service.get_analytics()
    assert len(data["warnings"]) == 2
    assert len(data["availability"]["configurations"]) == 3
    assert all(c["status"] == "access_denied" for c in data["availability"]["configurations"])
    assert not data["configurations"] and data["summary"]["documents"] == 2


@pytest.mark.parametrize("filters,documents,has_keywords", [({}, 2, True), ({"formats": ["PDF"]}, 1, True),
                    ({"document_ids": ["b"]}, 1, True), ({"keyword": "sauvegarde"}, 2, True),
                    ({"keyword": "introuvablexyz"}, 2, False)])
def test_filter_context_and_real_counts(analytics_service, filters, documents, has_keywords):
    result = analytics_service.get_analytics(**filters)
    assert result["summary"]["documents"] == documents
    assert bool(result["keyword_frequencies"]) is has_keywords
    assert result["applied_filters"]["keyword"] == filters.get("keyword", "")
    volumes = result["top_documents_by_volume"]
    assert len(volumes) <= 10 and len(volumes) == documents
    assert [r["characters"] for r in volumes] == sorted((r["characters"] for r in result["documents"]), reverse=True)
    assert analytics_service.get_analytics()["keyword_frequencies"]  # retour sans filtre
