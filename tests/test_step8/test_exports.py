"""Export : valeurs réellement sélectionnées et sûreté des cellules de tableur."""
from io import BytesIO
import pandas as pd
from frontend.dashboard import Dashboard
from src.analytics import AnalyticsService
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_export_matches_filtered_document_values():
    service = AnalyticsService(ROOT / "data/processed", ROOT / "data/vectorized/size_500_overlap_100")
    data = service.get_analytics(formats=["PDF"])
    exported = pd.read_csv(BytesIO(Dashboard.csv_bytes(data["documents"])))
    assert len(exported) == 12
    assert exported["characters"].sum() == 708381
    assert exported["chunks"].sum() == 2174
    assert set(exported["format"]) == {"PDF"}


def test_csv_spreadsheet_formulas_quotes_accents_and_numbers():
    rows = [{"document": ' =HYPERLINK("url")', "text": 'Été, "preuve"\nligne', "count": 12}]
    data = Dashboard.csv_bytes(rows)
    assert data.startswith(b"\xef\xbb\xbf")
    decoded = pd.read_csv(BytesIO(data)).iloc[0]
    assert decoded["document"].startswith("'")
    assert decoded["text"] == rows[0]["text"] and decoded["count"] == 12
