"""Page analytique HTTP ; aucune dépendance au moteur ou aux fichiers du corpus."""
import logging
from time import monotonic
import pandas as pd
import streamlit as st
from frontend.analytics_client import AnalyticsClient
from frontend.api_client import APIClient, APIClientError
from frontend.chart_components import ChartComponents
from frontend.session_cache import AnalyticsSessionCache

LOGGER = logging.getLogger("step7")
FORMATS = ["PDF", "HTML", "DOCX", "TXT"]
INDEX_COLLECTION = "webcognitive_500_100"


def fetch_analytics(base_url: str, timeout: float, formats: tuple | None = None,
                    document_ids: tuple | None = None, keyword: str = "", top_n: int = 15) -> dict:
    """Chaque affichage consulte l'API ; les calculs sont déjà mis en cache côté serveur."""
    client = AnalyticsClient(APIClient(base_url, timeout))
    return client.get_analytics(list(formats) if formats is not None else None,
                                list(document_ids) if document_ids is not None else None, keyword, top_n)


class Dashboard:
    def __init__(self, client: APIClient):
        self.client = client
        self.charts = ChartComponents()

    @staticmethod
    def refresh_analytics() -> None:
        """Le prochain rendu refait les lectures HTTP sans toucher aux filtres."""
        AnalyticsSessionCache(st.session_state).clear()

    def load(self, formats=None, document_ids=None, keyword="", top_n=15) -> dict:
        """Clé incluant l'API, son délai et tous les paramètres effectifs."""
        key = (self.client.base_url, self.client.timeout, formats, document_ids, keyword, top_n)
        return AnalyticsSessionCache(st.session_state).get(
            key, lambda: fetch_analytics(*key))

    def load_index_count(self) -> int | None:
        """Compteur global vérifié via HTTP, succès et indisponibilité bornés à 60 s."""
        key = (self.client.base_url, self.client.timeout, INDEX_COLLECTION)
        entry = st.session_state.get("analytics_index_stats")
        if entry and entry[0] == key and monotonic() - entry[1] < 60:
            return entry[2]
        count = None
        try:
            stats = self.client.get_stats()
            if stats.collection == INDEX_COLLECTION and stats.state == "complete":
                count = stats.vectors
            else:
                LOGGER.warning("Compteur vectoriel non vérifiable : collection ou état inattendu")
        except APIClientError as error:
            LOGGER.warning("Compteur vectoriel indisponible : %s", error.category)
        # Cache distinct des vues filtrées : aucune ancienne valeur en repli.
        st.session_state["analytics_index_stats"] = (key, monotonic(), count)
        return count

    @staticmethod
    def reset_filters() -> None:
        # Un nouveau jeu d'identifiants vide aussi le buffer du formulaire navigateur.
        st.session_state["analytics_filter_revision"] = st.session_state.get("analytics_filter_revision", 0) + 1
        st.session_state.pop("analytics_saved_filters", None)

    @staticmethod
    def number(value: int | float | None, decimals: int = 0) -> str:
        if value is None:
            return "Non disponible"
        return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")

    def render_chart(self, figure, key: str) -> None:
        st.plotly_chart(figure, width="stretch", key=key, config={"displaylogo": False, "scrollZoom": False})

    def render(self) -> None:
        st.title("Dashboard analytique")
        try:
            with st.spinner("Chargement des statistiques documentaires…"):
                initial = self.load()
            with st.sidebar.expander("Version et actualisation"):
                st.text("API utilisée : " + self.client.base_url)
                st.text("Version analytique : " + initial.get("analytics_revision", "Non disponible"))
                st.text("Instance : " + initial.get("analytics_instance", "Non disponible")[:12])
                st.caption("Cache de session : 60 s maximum. Actualiser force une nouvelle lecture.")
            choices = {r["document_id"]: r["document"] for r in initial["available_documents"]}
            revision = st.session_state.get("analytics_filter_revision", 0)
            saved = st.session_state.get("analytics_saved_filters", {})
            with st.container(border=True):
                st.subheader("Filtres", anchor="filtres")
                st.caption("Formats et documents : toutes les analyses. Mot-clé : analyses lexicales uniquement.")
                with st.form(f"analytics_filters_{revision}"):
                    left, right = st.columns(2)
                    with left:
                        formats = st.multiselect("Formats documentaires", FORMATS, default=saved.get("formats", FORMATS), key=f"analytics_formats_{revision}")
                        selected = st.multiselect("Documents sources", list(choices), format_func=choices.get,
                                                   default=[d for d in saved.get("documents", []) if d in choices], key=f"analytics_documents_{revision}",
                                                   help="Laissez vide pour inclure tous les documents des formats sélectionnés.")
                    with right:
                        keyword = st.text_input("Mot-clé à explorer", value=saved.get("keyword", ""), key=f"analytics_keyword_{revision}", max_chars=100,
                                                help="Filtre les termes et leur comparaison par document. Exemples : sauvegarde, rançongiciel.")
                        limit = st.slider("Résultats maximum", 5, 50, saved.get("limit", 15), key=f"analytics_limit_{revision}")
                    st.form_submit_button("Appliquer les filtres", type="primary")
                st.button("Réinitialiser les filtres", on_click=self.reset_filters)
            st.session_state["analytics_saved_filters"] = {"formats": formats, "documents": selected,
                                                           "keyword": keyword, "limit": limit}
            # La vue par défaut est exactement celle de la première requête.
            normalized_formats = None if set(formats) == set(FORMATS) else tuple(formats)
            payload = self.load(normalized_formats, tuple(selected) if selected else None, keyword, limit)
            st.caption("Données consultées à " + st.session_state["analytics_fetched_at"] + " · Actualiser les analyses pour relire les données.")
            self.render_data(payload)
        except APIClientError as error:
            LOGGER.warning("Dashboard indisponible : %s", error.category)
            st.error(str(error))
            st.info("Vous pouvez revenir à Assistant IA avec la navigation à gauche.")

    def render_data(self, payload: dict) -> None:
        summary = payload["summary"]
        indexed_vectors = self.load_index_count()
        st.caption(f"Sélection : {summary['documents']} documents · Les tableaux ci-dessous détaillent les valeurs des graphiques.")
        for warning in payload["warnings"]:
            st.warning(warning)
        availability = payload.get("availability", {}).get("chunks", {})
        if availability.get("status") == "access_denied":
            st.info("Les chunks ne sont pas déclarés absents : leur lecture est refusée. Faites vérifier les ACL par un compte autorisé, puis cliquez sur Actualiser les analyses.")
        distribution = {r["format"]: r["documents"] for r in payload["format_distribution"]}
        with st.container(key="analytics_kpis"):
            for column, label, value in zip(st.columns(4), ["Documents", "Chunks", "Vecteurs indexés", "Caractères"],
                                            [summary["documents"], summary["chunks"], indexed_vectors, summary["characters"]]):
                column.metric(label, self.number(value), border=True)
            st.caption(" · ".join(f"{fmt} : {self.number(distribution.get(fmt, 0))}" for fmt in FORMATS))
        vector_provenance = ("Vecteurs : total global vérifié via /stats pour " + INDEX_COLLECTION +
                             " (index complet), indépendant des filtres." if indexed_vectors is not None else
                             "Vecteurs : Non disponible — /stats inaccessible, invalide, collection inattendue ou index incomplet.")
        st.caption(vector_provenance + " Longueur moyenne des documents : " +
                   self.number(summary["mean_document_characters"], 1) + " caractères.")
        if not summary["documents"]:
            st.info("Aucun document pour cette sélection. Réinitialisez les filtres ou choisissez un autre format.")
            return
        tabs = st.tabs(['Corpus', 'Passages', 'Mots-clés', 'Comparaison'])
        with tabs[0]:
            left, right = st.columns(2)
            with left:
                st.subheader("Répartition des formats", anchor="formats")
                st.caption("Nombre de documents et part de chaque format dans la sélection.")
                self.render_chart(self.charts.formats(payload["format_distribution"]), "chart_formats")
            with right:
                st.subheader("Volumes textuels")
                st.caption("Somme des caractères nettoyés ; la taille du fichier binaire est présentée dans le tableau documentaire.")
                self.render_chart(self.charts.volumes(payload["format_distribution"]), "chart_volumes")
            if payload.get("top_documents_by_volume"):
                st.subheader("Top 10 des documents par volume textuel", anchor="top-volumes")
                st.caption("Documents les plus longs de la sélection, en caractères nettoyés. Ce classement ne mesure pas leur pertinence.")
                self.render_chart(self.charts.document_bars(payload["top_documents_by_volume"], "characters"), "chart_top_volumes")
        with tabs[1]:
            st.subheader("Passages documentaires", anchor="passages")
            st.caption("Les passages correspondent aux chunks existants de la configuration retenue. Leurs chevauchements ne sont pas du texte documentaire supplémentaire.")
            stats = payload["chunk_statistics"]
            if stats is None:
                st.info("Les statistiques de chunks ne sont pas disponibles. Les autres analyses restent consultables.")
            elif stats["count"]:
                for column, label, key in zip(st.columns(4), ["Moyenne · caractères", "Minimum · caractères", "Maximum · caractères", "Médiane · caractères"],
                                            ["mean", "minimum", "maximum", "median"]):
                    column.metric(label, self.number(stats[key], 1 if key in {"mean", "median"} else 0))
                self.render_chart(self.charts.chunk_histogram(payload["chunk_histogram"]), "chart_histogram")
                st.subheader("Chunks par document")
                self.render_chart(self.charts.document_bars(payload["chunks_per_document"]), "chart_documents")
            st.subheader("Configurations de chunking", anchor="configurations")
            st.caption(payload["provenance"]["configurations"] + ". Les configurations non vectorisées sont comparées uniquement en nombre de chunks.")
            if payload["configurations"]:
                self.render_chart(self.charts.configurations(payload["configurations"]), "chart_configurations")
            else:
                st.info("Aucune configuration historique vérifiable.")
            history = payload.get("availability", {}).get("configurations", [])
            if any(c["status"] != "available" for c in history):
                with st.expander("Disponibilité des configurations — diagnostic"):
                    st.dataframe(pd.DataFrame(history).rename(columns={"configuration": "Configuration", "status": "État", "message": "Diagnostic"}),
                                 hide_index=True, width="stretch")
        with tabs[2]:
            st.subheader("Mots-clés du corpus", anchor="mots-cles")
            st.caption("Occurrences dans les textes nettoyés des documents sélectionnés. Accents conservés, mots vides exclus, certains pluriels regroupés. Une fréquence ne mesure pas une évolution dans le temps.")
            lexical_filter = payload.get("applied_filters", {}).get("keyword", "")
            if lexical_filter:
                st.text("Filtre lexical actif : " + lexical_filter)
            else:
                st.caption("Aucun filtre lexical actif : affichage des termes les plus fréquents.")
            if payload["keyword_frequencies"]:
                self.render_chart(self.charts.keywords(payload["keyword_frequencies"]), "chart_keywords")
                st.dataframe(pd.DataFrame(payload["keyword_frequencies"]).rename(columns={"keyword": "Terme", "occurrences": "Occurrences", "documents": "Documents", "per_10000_tokens": "Pour 10 000 tokens analysés"}), hide_index=True, width="stretch")
            else:
                if lexical_filter:
                    st.info("Aucun terme ne correspond au filtre lexical dans les documents sélectionnés. Effacez le mot-clé ou réinitialisez les filtres.")
                else:
                    st.info("Aucun terme exploitable dans cette sélection après exclusion des mots vides. Ce résultat est distinct d'une erreur de lecture.")
            if payload["keyword_documents"]:
                st.subheader("Comparer les documents par vocabulaire")
                st.caption("Somme des occurrences des termes affichés, ou des termes correspondant au filtre lexical.")
                self.render_chart(self.charts.document_bars(payload["keyword_documents"], "occurrences"), "chart_keyword_documents")
            with st.expander("Thèmes de cybersécurité — occurrences séparées"):
                st.caption("Ces termes restent distincts : aucun regroupement artificiel entre français et anglais.")
                st.dataframe(pd.DataFrame(payload["theme_frequencies"]).rename(columns={"keyword": "Terme", "occurrences": "Occurrences", "documents": "Documents"}), hide_index=True, width="stretch")
        with tabs[3]:
            st.subheader("Comparer les documents")
            st.caption("Choisissez les documents à comparer dans le filtre « Documents sources », puis appliquez la sélection.")
            st.dataframe(pd.DataFrame(payload["documents"])[["document", "format", "file_bytes", "pages", "characters", "chunks"]]
                         .rename(columns={"document": "Document", "format": "Format", "file_bytes": "Taille (octets)",
                                          "pages": "Pages", "characters": "Texte (caractères)", "chunks": "Chunks"}),
                         hide_index=True, width="stretch")
            with st.expander("Méthode et provenance"):
                for label, value in payload["provenance"].items():
                    st.text(f"{label} : {value}")
                st.caption("Les dates de traitement ne sont pas utilisées comme dates de publication. Les erreurs d'extraction peuvent influencer les volumes et le vocabulaire.")
            self.render_exports(payload)


    @staticmethod
    def csv_bytes(rows: list[dict]) -> bytes:
        """CSV UTF-8 BOM ; neutralise les formules dans les cellules textuelles."""
        def safe(value):
            if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                return "'" + value
            return value
        return pd.DataFrame([{key: safe(value) for key, value in row.items()} for row in rows]).to_csv(index=False).encode("utf-8-sig")

    def render_exports(self, payload: dict) -> None:
        """Télécharge les valeurs de la vue courante sans lire le système de fichiers."""
        st.subheader("Exporter les analyses")
        st.caption("Les CSV suivent la sélection affichée. Les mots-clés sont limités aux termes visibles ; les configurations décrivent le corpus entier.")
        tables = [
            ("resume", "Résumé", [payload["summary"]]),
            ("formats", "Formats", payload["format_distribution"]),
            ("statistiques_chunks", "Statistiques des chunks", [payload["chunk_statistics"]] if payload["chunk_statistics"] else []),
            ("documents", "Documents et chunks", payload["documents"]),
            ("histogramme", "Histogramme des chunks", payload["chunk_histogram"]),
            ("mots_cles_affiches", "Mots-clés affichés", payload["keyword_frequencies"]),
            ("themes", "Thèmes", payload["theme_frequencies"]),
            ("configurations", "Configurations du corpus", payload["configurations"]),
        ]
        columns = st.columns(2)
        for i, (name, label, rows) in enumerate(tables):
            with columns[i % 2]:
                st.download_button(label + " · CSV", data=self.csv_bytes(rows), file_name="webcognitive_" + name + ".csv",
                                   mime="text/csv", key="analytics_export_" + name, on_click="ignore", disabled=not rows,
                                   icon=":material/download:", width="stretch")
