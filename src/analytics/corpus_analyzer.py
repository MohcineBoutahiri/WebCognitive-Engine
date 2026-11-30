"""Chargement strict des JSON de prétraitement, sans nouvelle extraction."""
import json
import logging
from pathlib import Path
from typing import Any
import pandas as pd

LOGGER = logging.getLogger("step7")
FORMATS = ("PDF", "HTML", "DOCX", "TXT")


class AnalyticsError(RuntimeError):
    """Erreur publique d'analyse, sans chemin local dans le message."""

    def __init__(self, message: str, code: str = "invalid_data"):
        super().__init__(message)
        self.code = code


def read_json(path: Path) -> dict[str, Any]:
    """Lit un objet JSON et convertit les erreurs techniques en message public."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("Objet JSON requis")
        return value
    except PermissionError as error:
        raise AnalyticsError("Accès refusé à un fichier d'analyse : vérifier les droits de lecture du compte FastAPI.", "access_denied") from error
    except FileNotFoundError as error:
        raise AnalyticsError("Un fichier d'analyse est absent.", "missing") from error
    except OSError as error:
        raise AnalyticsError("Un fichier d'analyse ne peut pas être lu.", "io_error") from error
    except (ValueError, UnicodeError) as error:
        LOGGER.warning("Lecture analytique impossible (%s)", type(error).__name__)
        raise AnalyticsError("Un fichier d'analyse contient un JSON malformé.", "invalid_json") from error


class CorpusAnalyzer:
    """Prépare une table par document, sans exposer son texte par HTTP."""

    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.documents: list[dict[str, Any]] = []

    def load_documents(self) -> list[dict[str, Any]]:
        try:
            paths = sorted(self.directory.rglob("*.json"))
            if not paths:
                raise AnalyticsError("Les JSON documentaires ne sont pas disponibles.")
            documents = []
            for path in paths:
                item = read_json(path)
                if (not isinstance(item.get("document_id"), str) or not item["document_id"]
                        or not isinstance(item.get("source"), str) or not item["source"]
                        or not isinstance(item.get("cleaned_text"), str)
                        or not isinstance(item.get("format"), str)
                        or item["format"].upper() not in FORMATS
                        or not isinstance(item.get("metadata", {}), dict)):
                    raise AnalyticsError("Un JSON documentaire ne respecte pas le schéma attendu.")
                if len(item["cleaned_text"]) != item.get("nombre_caracteres"):
                    raise AnalyticsError("La longueur documentaire déclarée est incohérente.")
                metadata = item.get("metadata", {})
                for field in ("file_size", "pages"):
                    value = metadata.get(field)
                    if value is not None and (type(value) is not int or value < 0):
                        raise AnalyticsError("Une métadonnée documentaire numérique est invalide.")
                documents.append(item)
            if len({d["document_id"] for d in documents}) != len(documents):
                raise AnalyticsError("Les identifiants documentaires sont dupliqués.")
            self.documents = documents
            return documents
        except OSError as error:
            LOGGER.warning("Inventaire analytique inaccessible")
            raise AnalyticsError("Le dossier documentaire est inaccessible.") from error

    def build_dataframe(self) -> pd.DataFrame:
        if not self.documents:
            self.load_documents()
        return pd.DataFrame([{
            "document_id": d["document_id"], "document": d["source"].replace("\\", "/").rsplit("/", 1)[-1],
            "format": d["format"].upper(), "characters": len(d["cleaned_text"]),
            "file_bytes": d.get("metadata", {}).get("file_size"),
            "pages": d.get("metadata", {}).get("pages"),
        } for d in self.documents])

    @staticmethod
    def calculate_format_statistics(frame: pd.DataFrame) -> pd.DataFrame:
        result = frame.groupby("format").agg(documents=("document_id", "size"),
                       characters=("characters", "sum"), mean_characters=("characters", "mean"))
        return result.reindex(FORMATS).fillna(0).reset_index()
