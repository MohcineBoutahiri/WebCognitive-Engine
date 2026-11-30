"""Historique par session et coordination d'une seule requête à la fois."""
import logging
from uuid import uuid4
from .api_client import APIClientError

LOGGER = logging.getLogger("step6")


class ChatController:
    """Accepte st.session_state ou un simple dictionnaire pour les tests."""
    def __init__(self, state):
        self.state = state
        state.setdefault("wce_messages", [])
        state.setdefault("wce_pending", None)
        state.setdefault("wce_notice", None)

    @property
    def messages(self):
        return self.state["wce_messages"]

    @property
    def busy(self):
        return self.state["wce_pending"] is not None

    def enqueue(self, question, top_k=5):
        if self.busy:
            return False
        if not isinstance(question, str) or not question.strip() or len(question) > 4000:
            self.state["wce_notice"] = "Écrivez une question de 1 à 4 000 caractères."
            return False
        if type(top_k) is not int or not 1 <= top_k <= 20:
            self.state["wce_notice"] = "Choisissez entre 1 et 20 sources maximum."
            return False
        pending = {"id": uuid4().hex, "question": question.strip(), "top_k": top_k, "stage": "queued"}
        self.state["wce_pending"] = pending
        self.state["wce_notice"] = None
        self.messages.append({"role": "user", "content": pending["question"], "request_id": pending["id"]})
        return True

    def send_pending(self, client):
        pending = self.state["wce_pending"]
        if pending is None or pending["stage"] != "queued":
            return False
        pending["stage"] = "inflight"
        try:
            reply = client.ask(pending["question"], pending["top_k"])
            message = {"role": "assistant", "request_id": pending["id"], **reply.model_dump()}
        except APIClientError as error:
            LOGGER.warning("Demande de chat non aboutie : catégorie=%s", error.category)
            message = {"role": "assistant", "request_id": pending["id"], "status": "error", "answer": str(error), "sources": []}
        finally:
            current = self.state["wce_pending"]
            if current is not None and current["id"] == pending["id"]:
                self.state["wce_pending"] = None
        # Une ancienne requête ne peut pas repeupler une conversation réinitialisée.
        if current is not None and current["id"] == pending["id"]:
            self.messages.append(message)
        return True

    def reset(self):
        if self.busy:
            return False
        self.state["wce_messages"] = []
        self.state["wce_notice"] = None
        return True
