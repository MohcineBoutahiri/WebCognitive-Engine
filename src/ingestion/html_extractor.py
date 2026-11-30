"""Extraction du contenu principal des pages HTML locales."""

from pathlib import Path
from bs4 import BeautifulSoup
from .base_extractor import BaseExtractor, ExtractionResult, contextual_errors


class HTMLExtractor(BaseExtractor):
    """Écarte les éléments de navigation avant la lecture du contenu."""

    def remove_unwanted_tags(self, soup: BeautifulSoup) -> None:
        """Supprime scripts, styles et navigation explicite."""
        for tag in soup.select('script, style, nav, noscript, template, [role="navigation"]'):
            tag.decompose()

    def extract_main_content(self, soup: BeautifulSoup) -> str:
        """Privilégie main puis article ; conserve titres, listes et tableaux."""
        root = soup.find("main") or soup.find("article") or soup.find(attrs={"role": "main"}) or soup.body or soup
        # Les espaces entre balises inline évitent de coller deux mots.
        for br in root.find_all("br"):
            br.replace_with("\n")
        for block in root.find_all(["p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "div", "section"]):
            block.insert_before("\n\n")
            block.insert_after("\n\n")
        return root.get_text(separator=" ", strip=False)

    @contextual_errors
    def extract(self, file_path: Path) -> ExtractionResult:
        """Lit aussi les HTML mal formés avec le parseur natif."""
        soup = BeautifulSoup(Path(file_path).read_bytes(), "html.parser")
        if soup.contains_replacement_characters:
            raise UnicodeError("Décodage HTML avec perte de caractères")
        title = soup.title.get_text(" ", strip=True) if soup.title else None
        self.remove_unwanted_tags(soup)
        return ExtractionResult(self.extract_main_content(soup), metadata={"title": title, "encoding": soup.original_encoding})
