"""Diagnostic de lecture sous le compte courant ; aucun changement de droits ou de données."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.analytics import AnalyticsError, AnalyticsService, ChunkAnalyzer


def diagnose() -> dict:
    report = {"identity": subprocess.check_output(["whoami"], text=True).strip(),
              "checked_at": datetime.now().astimezone().isoformat(timespec="seconds"), "files": [], "bundles": []}
    for directory in sorted((ROOT / "data/vectorized").glob("size_*")):
        for name in ("manifest.json", "chunks.jsonl"):
            path = directory / name
            item = {"file": str(path.relative_to(ROOT)), "exists": None, "readable": False}
            try:
                path.stat()
                item["exists"] = True
                raw = path.read_bytes()
                item.update(readable=True, status="available", bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            except FileNotFoundError:
                item.update(exists=False, status="missing")
            except PermissionError:
                item["status"] = "access_denied"
            except OSError:
                item["status"] = "io_error"
            report["files"].append(item)
        try:
            frame = ChunkAnalyzer(directory).load_chunk_metadata()
            report["bundles"].append({"configuration": directory.name, "status": "available", "statistics": ChunkAnalyzer.calculate_distribution(frame)})
        except AnalyticsError as error:
            report["bundles"].append({"configuration": directory.name, "status": error.code, "message": str(error)})
    service = AnalyticsService(ROOT / "data/processed", ROOT / "data/vectorized/size_500_overlap_100")
    try:
        base = service.get_analytics()
        document_id = base["available_documents"][0]["document_id"]
        report["filter_checks"] = []
        for filters in ({}, {"formats": ["PDF"]}, {"document_ids": [document_id]},
                        {"keyword": "sauvegarde"}, {"keyword": "termeinexistantxyz"}, {}):
            payload = service.get_analytics(**filters)
            report["filter_checks"].append({"filters": filters, "summary": payload["summary"],
                        "keywords_displayed": len(payload["keyword_frequencies"]), "warnings": payload["warnings"]})
    except AnalyticsError as error:
        report["corpus_error"] = {"status": error.code, "message": str(error)}
    report["all_bundles_readable"] = bool(report["bundles"]) and all(b["status"] == "available" for b in report["bundles"])
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = diagnose()
    content = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        destination = args.output.resolve()
        # L'outil écrit uniquement ses diagnostics dans reports/step7.
        allowed = (ROOT / "reports/step7").resolve()
        if allowed not in destination.parents:
            parser.error("La sortie doit se trouver sous reports/step7.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8")
    print(content)
    return 0 if report["all_bundles_readable"] else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
