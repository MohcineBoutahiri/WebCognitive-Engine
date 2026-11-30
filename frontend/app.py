"""Entrée : python -m streamlit run frontend/app.py --server.address 127.0.0.1."""
from datetime import datetime
import logging
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st
from frontend.api_client import APIClient, APIClientError
from frontend.chat_controller import ChatController
from frontend.ui_components import UIComponents

LOGGER = logging.getLogger("step6")


def connection_state(client):
    result = {"connected": False, "ready": False, "stats": None, "message": "",
              "checked_at": datetime.now().strftime("%H:%M:%S")}
    try:
        health = client.check_health()
        result.update(connected=True, ready=health.index_ready)
        if health.index_ready:
            try:
                result["stats"] = client.get_stats().model_dump()
            except APIClientError:
                result["message"] = "Les statistiques sont momentanément indisponibles."
    except APIClientError as error:
        result["message"] = str(error)
    return result


def main():
    st.set_page_config(page_title="WebCognitive Engine", page_icon=":material/security:",
                       layout="wide", initial_sidebar_state="auto")
    controller = ChatController(st.session_state)
    ui = UIComponents()
    ui.styles()
    page = ui.navigation(controller)
    try:
        client = APIClient.from_environment()
    except APIClientError as error:
        st.error(str(error))
        return

    def refresh():
        st.session_state["wce_connection"] = connection_state(client)

    if st.session_state.get("wce_connection_api") != client.base_url:
        st.session_state.pop("wce_connection", None)
        st.session_state["wce_connection_api"] = client.base_url
    if "wce_connection" not in st.session_state:
        refresh()
    connection = st.session_state["wce_connection"]
    available = connection["connected"] and connection["ready"]
    ui.sidebar(connection, controller, refresh, page)
    if page == "Dashboard":
        from frontend.dashboard import Dashboard
        Dashboard(client).render()
        return

    ui.header()
    ui.availability(available)
    if not available:
        st.info("Démarrez le moteur et vérifiez la connexion pour poser une question. Votre historique reste consultable.")
    if not controller.messages:
        ui.welcome(controller, available)
    ui.history(controller.messages)
    if st.session_state["wce_notice"]:
        st.warning(st.session_state["wce_notice"])

    def submit():
        controller.enqueue(st.session_state.get("wce_input", ""), st.session_state.get("wce_top_k", 5))

    st.chat_input("Votre question sur la cybersécurité…", key="wce_input", max_chars=4000,
                  disabled=controller.busy or not available, submit_mode="disable", on_submit=submit)
    pending = st.session_state["wce_pending"]
    if pending is not None and pending["stage"] == "queued":
        with st.chat_message("assistant", avatar=":material/security:"):
            with st.spinner("Recherche des passages et préparation de la réponse… Cela peut prendre une minute.", show_time=True):
                controller.send_pending(client)
        st.rerun()


if __name__ == "__main__":
    main()
