"""Sélection expérimentale de voisins : filtres, recouvrement lexical et diversité."""

import re
import unicodedata
import math

STOPWORDS = set("a au aux avec ce ces cette comment contre dans de des du elle en est et faire faut il ils la le les leur leurs ne nos on ou par pas peut pourquoi pour que quel quelle quels quelles qui se ses son sont sur un une vos vous votre organisation entreprise organisations entreprises".split())
STOPWORDS.update({"etre", "doivent", "existe"})
STOPWORDS.update({"trois", "modes", "cites", "conduisent"})


def words(text):
    """Normalise uniquement les clés de comparaison, jamais le texte documentaire."""
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    text = re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", text)
    tokens = set()
    for word in re.findall(r"[a-z0-9]+", text):
        if len(word) <= 2 or word in STOPWORDS:
            continue
        word = word[:-1] if len(word) > 3 and word.endswith("s") else word
        if word.startswith(("paie", "pay")):
            word = "paiement"
        if word.startswith(("proteg", "protect")):
            word = "protection"
        if word.startswith("infect"):
            word = "infection"
        if word.startswith(("correct", "corrig")):
            word = "correction"
        if word.startswith(("phish", "hamecon")):
            word = "phishing"
        if word.startswith("pilot"):
            word = "pilotage"
        if word.startswith("coupe"):
            word = "couper"
        if word.startswith(("connect", "deconn")):
            word = "connexion"
        tokens.add(word[:7])
    return tokens


class PassageSelector:
    """Reranking explicable, sans modèle supplémentaire ni vérité terrain embarquée."""

    def __init__(self, min_lexical_overlap=0.15):
        self.min_lexical_overlap = min_lexical_overlap

    @staticmethod
    def is_advice_question(query):
        """Distingue une demande de conseils d'une description de fonctionnement."""
        return bool(re.match(r"^comment\b",query,re.I) and words(query) & {"protect","preveni","securis","eviter","reagir","sauvega"})

    @staticmethod
    def is_actionable(text):
        """Reconnaît les instructions explicites, pas les constats sur une menace."""
        starts = re.findall(r"(?:^|\n)\s*(?:([•-]|\d+[.)])\s*)?(?:ne\s+|n['’])?([^\W\d_]+)",text,re.I)
        return any(len(word)>4 and (word.lower().endswith("ez") or bool(marker) and word.lower().endswith("er")) for marker,word in starts)

    def is_noise(self, passage):
        """Détecte les menus dominants ; conserve les passages mixtes substantiels."""
        text = passage["text"]
        markers = sum(text.lower().count(term) for term in ["sommaire", "retour vers le haut", "envoyer par mail", "imprimer la page", "notre support", "autres fiches", "pour plus de conseils", "pour aller plus loin", "infographie", "dailymotion"])
        long_text = sum(len(line) for line in text.splitlines() if len(line.strip()) > 120 and "?" not in line)
        return markers >= 3 or (markers >= 2 and long_text < 200) or (text.count("?") >= 3 and long_text < 200) or len(words(text)) < 4

    def _body_words(self, passage):
        # Les intitulés de liens/questions seuls ne doivent pas simuler une réponse.
        lines = [line for line in passage["text"].splitlines()
                 if not ("?" in line and len(line) < 160)
                 and not any(marker in line.lower() for marker in ["infographie", "a lire aussi", "à lire aussi", "voir l’actualité"])]
        body = words(" ".join(lines))
        return body | words(passage.get("source", ""))

    def select(self, query, passages, top_k=5):
        """Classe les candidats ; le score interne est un rang expérimental, pas une confiance."""
        try:
            if not query.strip() or type(top_k) is not int or not 1 <= top_k <= 20:
                raise ValueError("Question non vide et top_k de 1 à 20 requis")
            tokens = words(query)
            bodies = {p["chunk_id"]: self._body_words(p) for p in passages if not self.is_noise(p)}
            weights = {token: 1 + math.log((len(bodies) + 1) / (1 + sum(token in body for body in bodies.values()))) for token in tokens}
            ranked = []
            for passage in passages:
                if self.is_noise(passage):
                    continue
                overlap = sum(weights[token] for token in tokens & bodies[passage["chunk_id"]]) / max(1, sum(weights.values()))
                if overlap < self.min_lexical_overlap or passage["distance"] > 0.65:
                    continue
                score = 0.55 * (1 - passage["distance"]) + 0.45 * overlap
                if self.is_advice_question(query) and self.is_actionable(passage["text"]):
                    score += .45
                ranked.append((score, passage))
            ranked.sort(key=lambda item: (-item[0], item[1]["chunk_id"]))
            selected = []
            for _, passage in ranked:
                duplicate = False
                for previous in selected:
                    a, b = words(passage["text"]), words(previous["text"])
                    same_words = len(a & b) / max(1, len(a | b)) >= .8
                    same_span = passage["document_id"] == previous["document_id"] and max(0, min(passage["end_char"], previous["end_char"]) - max(passage["start_char"], previous["start_char"])) / min(len(passage["text"]), len(previous["text"])) >= .65
                    duplicate |= same_words or same_span
                if not duplicate:
                    selected.append(passage)
                if len(selected) == top_k:
                    break
            return selected
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise ValueError(f"PassageSelector.select : {error}") from error
