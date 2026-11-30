"""Point d'entrée PowerShell, indépendant du dossier de lancement."""

import argparse
import logging
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ingestion import IngestionPipeline


def main() -> int:
    """Configure le journal et lance uniquement l'étape 2."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT / "data/raw")
    args = parser.parse_args()
    try:
        (ROOT / "logs").mkdir(exist_ok=True)
        logging.basicConfig(level=logging.INFO, format="%(message)s", handlers=[
            logging.StreamHandler(), logging.FileHandler(ROOT / "logs/step2.log", encoding="utf-8")])
        logging.getLogger("pdfminer").setLevel(logging.ERROR)
        pipeline = IngestionPipeline(args.raw, ROOT / "data/processed", ROOT / "reports/step2_extraction_report.csv")
        frame = pipeline.process_all()
        pipeline.display_summary()
        return 1 if (frame["status"] == "échec").any() or frame.empty else 0
    except (OSError, ValueError) as error:
        logging.error("[ERREUR] run_step2.main : %s", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
