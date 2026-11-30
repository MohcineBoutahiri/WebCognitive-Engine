"""Nettoyage prudent, sans suppression des informations techniques."""

import re
import unicodedata


class TextCleaner:
    """Normalise les caractères et espaces en préservant les paragraphes."""

    def normalize_unicode(self, text: str) -> str:
        """Compose les accents sans transformation de compatibilité destructive."""
        return unicodedata.normalize("NFC", text).replace("\u00a0", " ").replace("\u202f", " ")

    def remove_extra_spaces(self, text: str) -> str:
        """Réduit les espaces horizontaux et les marges de chaque ligne."""
        return "\n".join(re.sub(r"[^\S\n]+", " ", line).strip() for line in text.split("\n"))

    def normalize_line_breaks(self, text: str) -> str:
        """Joint les lignes ordinaires ; conserve paragraphes, listes et titres courts."""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = re.sub(r"\n[ \t]*\n(?:[ \t]*\n)*", "\n\n", text)
        lines = text.split("\n")
        output = []
        for index, line in enumerate(lines):
            if index:
                previous = lines[index - 1]
                is_list = re.match(r"^(?:[-*•]|\d+[.)])\s", line)
                separator = " " if previous and line and len(previous) > 70 and not is_list else "\n"
                output.append(separator)
            output.append(line)
        return "".join(output).strip()

    def remove_control_characters(self, text: str) -> str:
        """Supprime les contrôles inutiles tout en conservant les séparateurs."""
        return "".join(c for c in text if c in "\n\r\t" or unicodedata.category(c) != "Cc").replace("\ufeff", "")

    def clean(self, text: str) -> str:
        """Applique le nettoyage ; refuse explicitement une entrée non textuelle."""
        try:
            if not isinstance(text, str):
                raise TypeError("Le texte doit être une chaîne str")
            text = self.normalize_unicode(text)
            text = self.remove_control_characters(text)
            text = text.replace("\r\n", "\n").replace("\r", "\n")
            return self.normalize_line_breaks(self.remove_extra_spaces(text))
        except (TypeError, ValueError) as error:
            raise TypeError(f"TextCleaner.clean : {error}") from error
