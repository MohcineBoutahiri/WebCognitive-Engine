"""Interface de l'étape 3 : chunking, comparaison et embeddings locaux."""

import argparse
import logging
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.vectorization import LocalEmbedder, VectorizationPipeline
from src.vectorization.local_embedder import MODEL_NAME


def main() -> int:
    """Lance le mode choisi et renvoie un code non nul en cas d'échec."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["chunking", "compare", "embeddings", "all"], default="all")
    parser.add_argument("--size", type=int, default=500)
    parser.add_argument("--overlap", type=int, default=100)
    parser.add_argument("--model", default=MODEL_NAME)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--input", type=Path, default=ROOT / "data/processed")
    parser.add_argument("--output", type=Path, default=ROOT / "data/vectorized")
    parser.add_argument("--cache-folder", type=str)
    parser.add_argument("--device", choices=["cpu", "cuda"])
    network = parser.add_mutually_exclusive_group()
    network.add_argument("--offline", action="store_true", help="Cache local uniquement (défaut)")
    network.add_argument("--allow-download", action="store_true", help="Autorise le téléchargement des poids, jamais d'inférence distante")
    args = parser.parse_args()
    try:
        (ROOT / "logs").mkdir(exist_ok=True)
        logging.basicConfig(level=logging.INFO, format="%(message)s", handlers=[logging.StreamHandler(),
            logging.FileHandler(ROOT / "logs/step3.log", encoding="utf-8")])
        embedder = LocalEmbedder(args.model, args.batch_size, offline=not args.allow_download,
                                 cache_folder=args.cache_folder, device=args.device)
        pipeline = VectorizationPipeline(args.input, args.output, ROOT / "reports", args.size, args.overlap, embedder)
        if args.mode == "compare":
            frame = pipeline.compare_configurations()
            print(frame.to_string(index=False))
            return int((frame.errors > 0).any())
        pipeline.process_all(args.mode)
        pipeline.display_summary()
        return int(bool(pipeline.errors))
    except (OSError, ValueError, RuntimeError) as error:
        logging.error("[ERREUR] run_step3.main : %s", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
