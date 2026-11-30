"""Portabilité : ne dépend pas des rapports personnels ni de la production."""
from pathlib import Path
import pytest
from scripts import start_local


def test_portable_copy_without_historical_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(start_local, "ROOT", tmp_path)
    copy = tmp_path / "data/demo_chroma"
    copy.mkdir(parents=True)
    (copy / "chroma.sqlite3").write_bytes(b"fixture-not-opened")
    assert start_local.resolve_database(None) == copy.resolve()


def test_explicit_copy_outside_project(tmp_path, monkeypatch):
    monkeypatch.setattr(start_local, "ROOT", tmp_path / "project")
    copy = tmp_path / "copy"
    copy.mkdir()
    (copy / "chroma.sqlite3").write_bytes(b"fixture-not-opened")
    assert start_local.resolve_database(copy) == copy.resolve()


@pytest.mark.parametrize("child", ["", "nested"])
def test_production_and_descendant_refused(tmp_path, monkeypatch, child):
    monkeypatch.setattr(start_local, "ROOT", tmp_path)
    target = tmp_path / "data/chroma_db" / child
    target.mkdir(parents=True)
    (target / "chroma.sqlite3").write_bytes(b"fixture-not-opened")
    with pytest.raises(ValueError, match="production"):
        start_local.resolve_database(target)


def test_fresh_checkout_missing_copy_has_actionable_error(tmp_path, monkeypatch):
    monkeypatch.setattr(start_local, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="--db"):
        start_local.resolve_database(None)
