"""Interface et résultat communs à tous les formats."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from functools import wraps
from pathlib import Path
from zipfile import BadZipFile
from lxml.etree import XMLSyntaxError
from docx.opc.exceptions import PackageNotFoundError
from pdfminer.pdfparser import PDFSyntaxError
from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect
from pdfplumber.utils.exceptions import PdfminerException


class ExtractionError(ValueError):
    """Erreur contextualisée, affichée une seule fois par le pipeline."""


def contextual_errors(method):
    """Ajoute le nom de méthode et le fichier aux erreurs attendues."""
    @wraps(method)
    def wrapped(self, file_path, *args, **kwargs):
        try:
            return method(self, file_path, *args, **kwargs)
        except ExtractionError:
            raise
        except (OSError, UnicodeError, ValueError, TypeError, BadZipFile,
                XMLSyntaxError, PackageNotFoundError, PDFSyntaxError,
                PDFEncryptionError, PDFPasswordIncorrect, PdfminerException) as error:
            message = f"{type(self).__name__}.{method.__name__} [{file_path}] : {error}"
            if isinstance(error, FileNotFoundError):
                raise FileNotFoundError(message) from error
            if isinstance(error, PermissionError):
                raise PermissionError(message) from error
            raise ExtractionError(message) from error
    return wrapped


@dataclass
class ExtractionResult:
    """Texte, pages et observations produits par un extracteur."""

    raw_text: str
    pages: list[dict] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


class BaseExtractor(ABC):
    """Définit l'interface commune des quatre extracteurs."""

    @abstractmethod
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extrait le texte ou propage une exception contextualisée."""
