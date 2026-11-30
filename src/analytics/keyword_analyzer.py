"""Comptage lexical français sur les textes documentaires, sans surcompter les overlaps."""
from collections import Counter
import re
import unicodedata
import pandas as pd

STOPWORDS = frozenset("""a à au aux avec ce ces cet cette ceux chaque comme comment dans de des du d
elle elles en entre est et eux faire fait il ils je la le les leur leurs lui l ma mais me même mes moi
mon ne nos notre nous on ont ou où par pas plus pour pourquoi qu que quel quelle quelles quels qui sa
sans se ses si son sont sous sur ta te tes toi ton tous tout toute toutes tu un une vos votre vous y
être avoir été être aussi ainsi après avant bien car cela cependant cet dont donc lorsque lors très
peut peuvent doit doivent afin notamment c j m n s t jusqu puisqu lorsqu the of to and in for is as
from with that this it or an be by at are www http https com fr org html pdf docx txt page pages
""".split())
PLURALS = {"rançongiciels": "rançongiciel", "ransomwares": "ransomware", "sauvegardes": "sauvegarde",
           "cyberattaques": "cyberattaque", "préventions": "prévention"}
THEMES = ("rançongiciel", "ransomware", "sauvegarde", "phishing", "hameçonnage", "cyberattaque", "prévention")


class KeywordAnalyzer:
    """NFC + casse uniforme, apostrophes séparées, accents conservés ; pluriels explicités."""

    @staticmethod
    def normalize_text(text: str) -> str:
        return unicodedata.normalize("NFC", text).casefold().replace("’", "'")

    def tokenize(self, text: str) -> list[str]:
        return [PLURALS.get(token, token) for token in re.findall(r"[^\W\d_]+", self.normalize_text(text), re.UNICODE)]

    @staticmethod
    def remove_stopwords(tokens: list[str]) -> list[str]:
        return [t for t in tokens if len(t) >= 3 and t not in STOPWORDS]

    def count_keywords(self, text: str) -> Counter:
        return Counter(self.remove_stopwords(self.tokenize(text)))

    def calculate_frequencies(self, documents: list[dict]) -> pd.DataFrame:
        rows = [{"document_id": d["document_id"], "keyword": word, "occurrences": count}
                for d in documents for word, count in self.count_keywords(d["cleaned_text"]).items()]
        return pd.DataFrame(rows, columns=["document_id", "keyword", "occurrences"])

    @staticmethod
    def aggregate(frame: pd.DataFrame) -> pd.DataFrame:
        return (frame.groupby("keyword", as_index=False).agg(occurrences=("occurrences", "sum"),
                  documents=("document_id", "nunique"))
                .sort_values(["occurrences", "keyword"], ascending=[False, True]).reset_index(drop=True))
