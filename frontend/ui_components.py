"""Composants Streamlit natifs ; le CSS chargé est un fichier local de confiance."""
from pathlib import Path
import streamlit as st
from .source_renderer import SourceRenderer

EXAMPLES = [
    ("Prévenir une attaque", "Comment prévenir une attaque par rançongiciel ?"),
    ("Protéger les sauvegardes", "Comment protéger les sauvegardes contre les rançongiciels ?"),
    ("Réagir à une attaque", "Quelles preuves faut-il conserver après une attaque ?"),
    ("Comprendre le risque du paiement", "Pourquoi le paiement d'une rançon est-il déconseillé ?"),
]


class UIComponents:
    def __init__(self):
        self.sources = SourceRenderer()

    @staticmethod
    def styles() -> None:
        """Charge exclusivement les styles locaux, jamais des contenus documentaires."""
        st.markdown("<style>" + Path(__file__).with_name("style.css").read_text(encoding="utf-8") + "</style>", unsafe_allow_html=True)

    @staticmethod
    def navigation(controller) -> str:
        """Navigation native : libellés accessibles et sélection persistante."""
        with st.sidebar:
            with st.container(key="brand"):
                st.markdown(":material/security: **WebCognitive Engine**")
                
            st.divider()
            return st.radio("Navigation", ["Assistant IA", "Dashboard"],
                            key="wce_navigation", disabled=controller.busy,
                            format_func=lambda page: (":material/forum: " if page == "Assistant IA" else ":material/analytics: ") + page)

    @staticmethod
    def header() -> None:
        st.title("WebCognitive")
        st.write("Posez vos questions.")

    def sidebar(self, connection, controller, refresh, page="Assistant IA"):
        with st.sidebar:
            st.divider()
            st.caption("OUTILS")
            st.button("Nouvelle conversation", icon=":material/add_comment:", on_click=controller.reset,
                      disabled=controller.busy or not controller.messages, width="stretch")
            if page == "Assistant IA":
                def save_top_k():
                    st.session_state["wce_top_k"] = st.session_state["wce_top_k_widget"]
                st.slider("Sources maximum", 1, 20, st.session_state.get("wce_top_k", 5),
                          key="wce_top_k_widget", on_change=save_top_k, disabled=controller.busy,
                          help="Limite des sources citées. Le moteur peut en utiliser moins ; ce réglage ne garantit pas une réponse plus complète.")
            else:
                from .dashboard import Dashboard
                st.button("Actualiser les analyses", icon=":material/refresh:", width="stretch",
                          on_click=Dashboard.refresh_analytics)
            st.divider()
            st.caption("EXÉCUTION LOCALE")
            if connection["connected"]:
                st.badge("FastAPI connecté", icon=":material/check_circle:", color="green")
                if not connection["ready"]:
                    st.warning("L’index n’est pas encore prêt.")
            else:
                st.badge("FastAPI indisponible", icon=":material/cloud_off:", color="orange")
                st.caption(connection["message"])
            if connection.get("stats"):
                stats = connection["stats"]
                st.text(f"{stats['vectors']:,} passages · {stats['source_documents']} documents".replace(",", " "))
            if connection["connected"] and connection.get("message"):
                st.caption(connection["message"])
            st.caption("État au dernier contrôle : " + connection["checked_at"])
            st.caption("Ollama : état non vérifié par /health.")
            st.button("Vérifier la connexion", icon=":material/refresh:", on_click=refresh, disabled=controller.busy, width="stretch")
            

    def availability(self, available):
        st.badge("Moteur disponible" if available else "Moteur indisponible",
                 color="green" if available else "orange",
                 icon=":material/check_circle:" if available else ":material/cloud_off:")

    def welcome(self, controller, available):
        with st.container(border=True, key="welcome"):
            st.markdown("### Une question, des sources pour comprendre")
            st.write("Commencez par une suggestion ou écrivez votre propre question. Chaque réponse vous permet de consulter ses passages d’origine.")
            columns = st.columns(2)
            for i, (label, question) in enumerate(EXAMPLES):
                with columns[i % 2]:
                    st.button(label, key=f"example_{i}", icon=":material/arrow_forward:", width="stretch",
                              disabled=not available or controller.busy,
                              on_click=lambda q=question: controller.enqueue(q, st.session_state.get("wce_top_k", 5)))
        st.caption("L’historique reste dans cette session. ")

    def history(self, messages):
        for message in messages:
            if message["role"] == "user":
                with st.chat_message("user", avatar=":material/person:"):
                    st.text(message["content"])
                continue
            with st.chat_message("assistant", avatar=":material/security:"):
                status = message["status"]
                if status == "error":
                    st.error(message["answer"])
                    continue
                if status == "insufficient_evidence":
                    st.info("Informations insuffisantes dans les passages disponibles.")
                elif status == "generation_rejected":
                    st.warning("Le moteur n’a pas pu valider une réponse suffisamment étayée.")
                st.text(message["answer"])
                if status == "answered":
                    self.sources.render(message["sources"])
                total = message["elapsed_seconds"]
                retrieval = message["retrieval_seconds"]
                generation = message["generation_seconds"]
                st.caption(f"Total {total:.1f} s · Recherche {retrieval:.1f} s · Génération {generation:.1f} s".replace(".", ","))
