"""Contexte borné et registre de citations construit à partir des seuls passages retenus."""

import json
from .passage_selector import PassageSelector


class ContextBuilder:
    """Sélectionne des passages entiers et leur attribue S1, S2, etc."""

    def __init__(self, max_characters=6000, selector=None):
        if type(max_characters) is not int or max_characters < 100:
            raise ValueError("ContextBuilder : limite de contexte >= 100 caractères")
        self.max_characters = max_characters
        self.selector = selector or PassageSelector()

    def select_passages(self, question, passages, top_k=5):
        """Applique la sélection expérimentale sans modifier les passages."""
        return self.selector.select(question, passages, top_k)

    def remove_duplicates(self, passages):
        """Élimine les doublons exacts par ID et par texte."""
        seen_ids, seen_texts, unique = set(), set(), []
        for passage in passages:
            text = " ".join(passage["text"].split())
            if passage["chunk_id"] not in seen_ids and text not in seen_texts:
                unique.append(passage)
                seen_ids.add(passage["chunk_id"])
                seen_texts.add(text)
        return unique

    def format_sources(self, passages):
        """Associe les citations à leurs sources réelles, pages et textes transmis."""
        return [{"citation_id": f"S{i}", "chunk_id": p["chunk_id"], "document": p["source"],
                 "source_path": p["source_path"], "page": p["page"], "pages": p["pages"], "text": p["text"]}
                for i, p in enumerate(passages, 1)]

    def build_context(self, passages):
        """Ajoute des blocs entiers ; un passage trop grand est omis, jamais tronqué."""
        try:
            selected, blocks, length = [], [], 0
            for passage in self.remove_duplicates(passages):
                source = self.format_sources(selected + [passage])[-1]
                block = json.dumps(source, ensure_ascii=False)
                added = len(block) + (2 if blocks else 0)
                if length + added > self.max_characters:
                    continue
                selected.append(passage)
                blocks.append(block)
                length += added
            context = {"text": "\n\n".join(blocks), "sources": self.format_sources(selected), "passages": selected}
            self.validate_context(context)
            return context
        except (KeyError, ValueError, TypeError) as error:
            raise ValueError(f"ContextBuilder.build_context : {error}") from error

    def validate_context(self, context):
        """Contrôle la taille et la correspondance univoque des citations."""
        if len(context["text"]) > self.max_characters:
            raise ValueError("ContextBuilder.validate_context : limite dépassée")
        sources = context["sources"]
        if len({s["citation_id"] for s in sources}) != len(sources):
            raise ValueError("ContextBuilder.validate_context : citation dupliquée")
        return True
