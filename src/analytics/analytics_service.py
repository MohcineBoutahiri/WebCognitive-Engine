"""Service Pandas indépendant, cache invalidé par les signatures des fichiers sources."""
import json
import logging
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4
import pandas as pd
from .corpus_analyzer import AnalyticsError, CorpusAnalyzer, FORMATS
from .chunk_analyzer import ChunkAnalyzer
from .keyword_analyzer import KeywordAnalyzer, THEMES

LOGGER = logging.getLogger("step7")
ANALYTICS_REVISION = "step7.3"


def records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Conversion JSON sans NaN et avec types numériques standards."""
    return json.loads(frame.to_json(orient="records", force_ascii=False, double_precision=12))


class AnalyticsService:
    def __init__(self, processed: Path, bundle: Path):
        self.processed, self.bundle = Path(processed), Path(bundle)
        self.lock = RLock()
        self._signature: tuple | None = None
        self.keyword_analyzer = KeywordAnalyzer()
        self.instance_id = uuid4().hex

    def _file_signature(self) -> tuple:
        try:
            paths = sorted(self.processed.rglob("*.json"))
            paths += sorted(self.bundle.parent.glob("*/manifest.json"))
            paths += sorted(self.bundle.parent.glob("*/chunks.jsonl"))
            return tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in paths)
        except OSError as error:
            raise AnalyticsError("Les sources d'analyse sont inaccessibles.") from error

    def _load(self) -> None:
        signature = self._file_signature()
        if signature == self._signature and not self.warnings:
            return
        analyzer = CorpusAnalyzer(self.processed)
        documents = analyzer.load_documents()
        self.documents = analyzer.build_dataframe()
        self.keywords = self.keyword_analyzer.calculate_frequencies(documents)
        self.warnings: list[str] = []
        self.chunks: pd.DataFrame | None = None
        self.chunk_availability = {"status": "available", "message": "Chunks lus et vérifiés contre leur manifeste."}
        try:
            self.chunks = ChunkAnalyzer(self.bundle).load_chunk_metadata()
            if set(self.chunks.document_id) != set(self.documents.document_id):
                self.chunks = None
                raise AnalyticsError("Les documents et les chunks ne correspondent pas.")
        except AnalyticsError as error:
            self.chunk_availability = {"status": error.code, "message": str(error)}
            self.warnings.append(str(error))
        configs = []
        self.historical_availability = []
        for directory in sorted(self.bundle.parent.glob("size_*")):
            try:
                chunk_analyzer = ChunkAnalyzer(directory)
                chunk_frame = chunk_analyzer.load_chunk_metadata()
                if set(chunk_frame.document_id) != set(self.documents.document_id):
                    raise AnalyticsError("Configuration documentaire incompatible.")
                config = chunk_analyzer.manifest["configuration"]
                configs.append({"configuration": f"{config['size']} / {config['overlap']}",
                                "size": config["size"], "overlap": config["overlap"], "chunks": len(chunk_frame)})
                self.historical_availability.append({"configuration": directory.name, "status": "available", "message": "Vérifiée"})
            except AnalyticsError as error:
                self.historical_availability.append({"configuration": directory.name, "status": error.code, "message": str(error)})
        unavailable = [c for c in self.historical_availability if c["status"] != "available"]
        if unavailable:
            self.warnings.append(f"{len(unavailable)} configuration(s) historique(s) indisponible(s). Les motifs sont détaillés dans la section Configurations.")
        self.configurations = pd.DataFrame(configs, columns=["configuration", "size", "overlap", "chunks"])
        self._signature = signature
        LOGGER.info("Analyse chargée : %s documents, chunks disponibles=%s", len(self.documents), self.chunks is not None)

    def _analyze(self, formats: list[str] | None, document_ids: list[str] | None,
                 keyword: str, top_n: int) -> dict[str, Any]:
        if type(top_n) is not int or not 1 <= top_n <= 50 or not isinstance(keyword, str) or len(keyword) > 100:
            raise ValueError("Filtres analytiques invalides")
        if formats is not None and not set(formats).issubset(FORMATS):
            raise ValueError("Format inconnu")
        if document_ids is not None and not set(document_ids).issubset(set(self.documents.document_id)):
            raise ValueError("Document inconnu")
        docs = self.documents.copy()
        if formats is not None:
            docs = docs[docs.format.isin(formats)]
        if document_ids is not None:
            docs = docs[docs.document_id.isin(document_ids)]
        ids = set(docs.document_id)
        terms = self.keywords[self.keywords.document_id.isin(ids)]
        frequencies = self.keyword_analyzer.aggregate(terms)
        theme_table = frequencies.set_index("keyword").reindex(THEMES).fillna(0).reset_index()
        query = self.keyword_analyzer.normalize_text(keyword.strip())
        query = {"rançongiciels": "rançongiciel", "sauvegardes": "sauvegarde",
                 "ransomwares": "ransomware", "cyberattaques": "cyberattaque"}.get(query, query)
        if query:
            frequencies = frequencies[frequencies.keyword.str.contains(query, regex=False)]
        token_total = int(terms.occurrences.sum())
        frequencies["per_10000_tokens"] = frequencies.occurrences * (10000 / token_total if token_total else 0)
        by_keyword_document = terms.merge(docs[["document_id", "document", "format"]], on="document_id")
        if query:
            by_keyword_document = by_keyword_document[by_keyword_document.keyword.str.contains(query, regex=False)]
        else:
            by_keyword_document = by_keyword_document[by_keyword_document.keyword.isin(frequencies.head(top_n).keyword)]
        per_document = (by_keyword_document.groupby(["document_id", "document", "format"], as_index=False)
                        .occurrences.sum().sort_values(["occurrences", "document"], ascending=[False, True]).head(top_n))
        if self.chunks is not None:
            chunks = self.chunks[self.chunks.document_id.isin(ids)]
            distribution = ChunkAnalyzer.calculate_distribution(chunks)
            counts = ChunkAnalyzer.chunks_per_document(chunks)
            docs = docs.merge(counts, on="document_id", how="left").fillna({"chunks": 0})
            histogram = records(chunks.groupby("length").size().rename("count").reset_index())
        else:
            distribution, histogram = None, []
            docs["chunks"] = None
        ordered = docs.sort_values(["chunks", "document"], ascending=[False, True], na_position="last")
        return {
            "analytics_revision": ANALYTICS_REVISION, "analytics_instance": self.instance_id,
            "summary": {"documents": len(docs), "characters": int(docs.characters.sum()),
                        "mean_document_characters": float(docs.characters.mean()) if len(docs) else None,
                        "chunks": distribution["count"] if distribution else None,
                        "indexed_vectors": None, "analyzed_tokens": token_total},
            "available_documents": records(self.documents[["document_id", "document", "format"]]),
            "documents": records(ordered), "format_distribution": records(CorpusAnalyzer.calculate_format_statistics(docs)),
            "top_documents_by_volume": records(docs.sort_values(["characters", "document"], ascending=[False, True]).head(10)),
            "chunk_statistics": distribution, "chunk_histogram": histogram,
            "chunks_per_document": records(ordered[["document_id", "document", "format", "chunks"]].head(top_n)),
            "keyword_frequencies": records(frequencies.head(top_n)), "theme_frequencies": records(theme_table),
            "keyword_documents": records(per_document), "configurations": records(self.configurations),
            "warnings": self.warnings.copy(),
            "availability": {"chunks": self.chunk_availability.copy(), "configurations": self.historical_availability.copy()},
            "applied_filters": {"formats": formats, "document_ids": document_ids, "keyword": keyword.strip(),
                                "normalized_keyword": query, "top_n": top_n},
            "provenance": {"documents": "JSON nettoyés de l'étape 2", "chunks": "Chunks et manifestes de l'étape 3, empreintes contrôlées",
                           "keywords": "Texte nettoyé par document, sans répétition des chevauchements",
                           "indexed_vectors": "Non disponible : aucune ouverture de ChromaDB pour cette analyse",
                           "configurations": "Corpus complet ; comparaison indépendante des filtres",
                           "keyword_filter": "Le filtre lexical s'applique uniquement aux graphiques de mots-clés"},
        }

    def get_analytics(self, formats: list[str] | None = None, document_ids: list[str] | None = None,
                      keyword: str = "", top_n: int = 15) -> dict[str, Any]:
        with self.lock:
            self._load()
            return self._analyze(formats, document_ids, keyword, top_n)

    def generate_reports(self, directory: Path) -> list[str]:
        """Exports explicites, destinés exclusivement à un dossier de rapports séparé."""
        directory = Path(directory).resolve()
        # Un export ne doit jamais pouvoir viser une source documentaire.
        for source in (self.processed.resolve(), self.bundle.parent.resolve(), self.processed.parent.resolve()):
            if directory == source or source in directory.parents:
                raise AnalyticsError("Le dossier d'export doit être séparé des données sources.")
        with self.lock:
            payload = self.get_analytics(top_n=50)
            full_keywords = self.keyword_analyzer.aggregate(self.keywords)
            tables = {"corpus_summary": [payload["summary"]], "format_distribution": payload["format_distribution"],
                      "chunk_statistics": [payload["chunk_statistics"]] if payload["chunk_statistics"] else [],
                      "chunks_per_document": payload["documents"], "keyword_frequencies": records(full_keywords),
                      "chunk_distribution": payload["chunk_histogram"], "theme_frequencies": payload["theme_frequencies"],
                      "chunking_comparison": payload["configurations"]}
            try:
                directory.mkdir(parents=True, exist_ok=True)
                for name, rows in tables.items():
                    pd.DataFrame(rows).to_csv(directory / f"{name}.csv", index=False, encoding="utf-8-sig")
                (directory / "analytics_snapshot.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
                return list(tables)
            except OSError as error:
                LOGGER.warning("Export analytique impossible")
                raise AnalyticsError("Le dossier des rapports n'est pas accessible en écriture.") from error
