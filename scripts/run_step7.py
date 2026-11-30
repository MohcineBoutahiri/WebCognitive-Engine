"""Calcule les rapports Pandas à partir des artefacts existants, en lecture seule."""
import argparse
import json
import logging
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.analytics import AnalyticsError, AnalyticsService


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/step7")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        service = AnalyticsService(ROOT / "data/processed", ROOT / "data/vectorized/size_500_overlap_100")
        service.generate_reports(args.output)
        print(json.dumps(service.get_analytics()["summary"], ensure_ascii=False, indent=2))
        return 0
    except AnalyticsError as error:
        logging.error("Analyse : %s", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
