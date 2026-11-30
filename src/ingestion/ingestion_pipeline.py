"""Orchestration du corpus et rapport Pandas."""

from collections import Counter
import logging
from pathlib import Path
import pandas as pd
from .document_processor import DocumentProcessor

LOGGER = logging.getLogger("step2")


class IngestionPipeline:
    """Isole chaque échec documentaire et rend le bilan vérifiable."""

    COLUMNS = ["document", "source_path", "format", "file_size", "pages", "raw_characters",
               "cleaned_characters", "status", "error", "warnings", "json_path"]

    def __init__(self, raw_directory="data/raw", output_directory="data/processed",
                 report_path="reports/step2_extraction_report.csv"):
        self.raw_directory = Path(raw_directory).resolve()
        self.output_directory = Path(output_directory).resolve()
        self.report_path = Path(report_path).resolve()
        for target in (self.output_directory, self.report_path):
            if target == self.raw_directory or self.raw_directory in target.parents:
                raise ValueError("Les sorties doivent être situées hors du corpus brut")
        self.processor = DocumentProcessor(self.raw_directory)
        self.rows = []

    def discover_files(self) -> list[Path]:
        """Découvre récursivement les formats compatibles, sans liens symboliques."""
        try:
            if not self.raw_directory.is_dir():
                raise FileNotFoundError(self.raw_directory)
            paths = []
            for path in sorted(self.raw_directory.rglob("*")):
                if path.is_symlink() or not path.is_file():
                    continue
                if path.suffix.lower() in {".pdf", ".html", ".htm", ".docx", ".txt"}:
                    paths.append(path)
                else:
                    LOGGER.warning("[WARNING] IngestionPipeline.discover_files [%s] : format ignoré", path)
            return paths
        except OSError as error:
            raise OSError(f"IngestionPipeline.discover_files [{self.raw_directory}] : {error}") from error

    def process_all(self) -> pd.DataFrame:
        """Traite tous les fichiers ; une erreur ne bloque pas les suivants."""
        self.rows = []
        for path in self.discover_files():
            LOGGER.info("[INFO] IngestionPipeline.process_all [%s]", path)
            relative = path.relative_to(self.raw_directory)
            # Le suffixe original est conservé : a.pdf.json et a.txt.json sont distincts.
            output = self.output_directory / relative.parent / (relative.name + ".json")
            row = dict.fromkeys(self.COLUMNS)
            row.update(document=path.name, source_path=relative.as_posix(),
                       format=self.processor.detect_format(path), status="échec", error="", warnings="")
            try:
                document = self.processor.process_document(path)
                self.processor.save_json(document, output)
                row.update(file_size=document["metadata"]["file_size"], pages=document["metadata"]["pages"],
                           raw_characters=len(document["raw_text"]), cleaned_characters=document["nombre_caracteres"],
                           status="avertissement" if document["warnings"] else "succès",
                           warnings=" | ".join(document["warnings"]), json_path=str(output))
                LOGGER.info("[%s] IngestionPipeline.process_all [%s] : %s caractères %s",
                            "WARNING" if document["warnings"] else "OK", path,
                            document["nombre_caracteres"], row["warnings"])
            except Exception as error:
                # Frontière du lot : même une erreur inattendue est isolée, avec traceback.
                row["error"] = f"{type(error).__name__}: {error}"
                LOGGER.error("[ERREUR] IngestionPipeline.process_all [%s] : %s", path, row["error"], exc_info=True)
                try:
                    row["file_size"] = path.stat().st_size
                    # Écarte l'export périmé d'une précédente exécution réussie.
                    output.unlink(missing_ok=True)
                except OSError as cleanup_error:
                    row["error"] += f" ; nettoyage export : {cleanup_error}"
            self.rows.append(row)
        return self.generate_report()

    def generate_report(self) -> pd.DataFrame:
        """Exporte un DataFrame, y compris lorsque le corpus est vide."""
        try:
            frame = pd.DataFrame(self.rows, columns=self.COLUMNS)
            self.report_path.parent.mkdir(parents=True, exist_ok=True)
            frame.to_csv(self.report_path, index=False, encoding="utf-8-sig")
            return frame
        except (OSError, ValueError) as error:
            raise OSError(f"IngestionPipeline.generate_report [{self.report_path}] : {error}") from error

    def display_summary(self) -> None:
        """Affiche les compteurs calculés à partir des traitements réels."""
        counts = Counter(row["format"] for row in self.rows)
        print("\n===== WEBCOGNITIVE — ÉTAPE 2 =====")
        print(f"Documents trouvés : {len(self.rows)}")
        for format_name in self.processor.EXTRACTORS:
            print(f"{format_name.upper()} : {counts[format_name]}")
        failures = sum(row["status"] == "échec" for row in self.rows)
        print(f"Extraction réussie : {len(self.rows) - failures}")
        print(f"Extraction échouée : {failures}")
        print(f"Documents vides : {sum(row['cleaned_characters'] == 0 for row in self.rows)}")
        print(f"Rapport : {self.report_path}")
