import json
import os
from pathlib import Path
import pytest


@pytest.mark.real_frontend
@pytest.mark.skipif(os.environ.get("WEBCOGNITIVE_REAL_FRONTEND") != "1", reason="Activer explicitement FastAPI et Ollama locaux")
def test_streamlit_over_real_http_and_ollama(tmp_path):
    from scripts.validate_step6 import validate_frontend
    report = validate_frontend(tmp_path)
    assert report["success"]
    assert report["copy_verified"]["vectors"] == 2768
    assert report["changed_protected_files"] == []
    destination = Path(os.environ.get("WEBCOGNITIVE_FRONTEND_REPORT",
                                     Path(__file__).resolve().parents[2] / "reports/step6_real_validation.json"))
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
