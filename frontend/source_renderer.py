"""Affichage sans HTML, lien local ni invention de métadonnées."""
from pathlib import PureWindowsPath
import streamlit as st
from .api_client import Source


class SourceRenderer:
    @staticmethod
    def page_label(source):
        pages = set()
        if source.page is not None:
            pages.add(source.page)
        for item in source.pages:
            value = item.get("page_number")
            if type(value) is int and value > 0:
                pages.add(value)
        if not pages:
            return "Page non renseignée"
        return ("Page " if len(pages) == 1 else "Pages ") + ", ".join(str(n) for n in sorted(pages))

    @staticmethod
    def format_label(source):
        extension = PureWindowsPath(source.document).suffix.lower()
        return {".pdf": "PDF", ".html": "HTML", ".htm": "HTML", ".docx": "DOCX", ".txt": "TXT"}.get(extension, "Format non renseigné")

    def render(self, sources):
        if not sources:
            return
        st.markdown("**Sources consultées**")
        st.caption("Ouvrez une référence pour lire le passage exact et copier son texte.")
        for payload in sources:
            source = Source.model_validate(payload)
            # Le libellé n'inclut aucun nom de fichier documentaire non fiable.
            label = f"[{source.citation_id}] · {self.format_label(source)} · {self.page_label(source)}"
            with st.expander(label):
                st.text(source.document)
                st.caption(self.page_label(source))
                # st.text retire les blancs périphériques. Le widget code brut
                # conserve l'extrait, y compris ses espaces et retours à la ligne.
                # Les deux retours ajoutés compensent ceux retirés par st.code.
                st.code("\n" + source.text + "\n", language=None, wrap_lines=True)
                st.caption("Identifiant du passage")
                st.text(source.chunk_id)
