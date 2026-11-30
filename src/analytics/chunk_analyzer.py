"""Vérification des chunks existants ; aucun accès à la matrice ou à ChromaDB."""
import hashlib
import json
import logging
from pathlib import Path
import pandas as pd
from .corpus_analyzer import AnalyticsError, read_json

LOGGER = logging.getLogger("step7")


class ChunkAnalyzer:
    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.manifest: dict = {}

    def load_chunk_metadata(self) -> pd.DataFrame:
        """Vérifie empreinte, IDs ordonnés, offsets, longueurs et compteurs."""
        try:
            manifest = read_json(self.directory / "manifest.json")
        except AnalyticsError as error:
            raise AnalyticsError("Manifeste des chunks : " + str(error), error.code) from error
        try:
            config = manifest["configuration"]
            if (manifest["status"] != "complete" or config["unit"] != "characters"
                    or type(config["size"]) is not int or config["size"] <= 0
                    or type(config["overlap"]) is not int or not 0 <= config["overlap"] < config["size"]):
                raise ValueError("Configuration invalide")
            raw = (self.directory / "chunks.jsonl").read_bytes()
            if hashlib.sha256(raw).hexdigest() != manifest["artifacts"]["chunks.jsonl"]:
                raise ValueError("Empreinte incorrecte")
            chunks = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
            ids = []
            rows = []
            for c in chunks:
                if (not isinstance(c, dict) or not isinstance(c.get("text"), str)
                        or not isinstance(c.get("document_id"), str) or not c["document_id"]
                        or not isinstance(c.get("chunk_id"), str) or not c["chunk_id"]
                        or type(c.get("length")) is not int or c["length"] != len(c["text"])
                        or not 0 < c["length"] <= config["size"]
                        or type(c.get("start_char")) is not int or c["start_char"] < 0
                        or type(c.get("end_char")) is not int or c["end_char"] - c["start_char"] != c["length"]):
                    raise ValueError("Chunk invalide")
                ids.append(c["chunk_id"])
                rows.append({"chunk_id": c["chunk_id"], "document_id": c["document_id"], "length": c["length"]})
            if (not rows or len(ids) != len(set(ids)) or ids != manifest["chunk_ids"]
                    or len(ids) != manifest["chunks"]
                    or len({r["document_id"] for r in rows}) != manifest["documents"]):
                raise ValueError("Inventaire incohérent")
            self.manifest = manifest
            return pd.DataFrame(rows)
        except PermissionError as error:
            LOGGER.warning("Lecture des chunks refusée : compte FastAPI sans droit de lecture")
            raise AnalyticsError("Accès refusé aux chunks. Le fichier existe peut-être : vérifier les droits du compte FastAPI.", "access_denied") from error
        except FileNotFoundError as error:
            raise AnalyticsError("Le fichier de chunks est absent du dossier configuré.", "missing") from error
        except OSError as error:
            raise AnalyticsError("Le fichier de chunks ne peut pas être lu (erreur d'entrée/sortie).", "io_error") from error
        except (ValueError, UnicodeError, KeyError, TypeError) as error:
            LOGGER.warning("Chunks analytiques invalides (%s)", type(error).__name__)
            raise AnalyticsError("Les chunks ou leur manifeste sont invalides ou incohérents. Consulter le diagnostic local.", "inconsistent") from error

    @staticmethod
    def calculate_distribution(frame: pd.DataFrame) -> dict:
        if frame.empty:
            return {"count": 0, "mean": None, "minimum": None, "maximum": None, "median": None}
        values = frame["length"]
        return {"count": len(frame), "mean": float(values.mean()), "minimum": int(values.min()),
                "maximum": int(values.max()), "median": float(values.median())}

    @staticmethod
    def chunks_per_document(frame: pd.DataFrame) -> pd.DataFrame:
        return frame.groupby("document_id").size().rename("chunks").reset_index()
