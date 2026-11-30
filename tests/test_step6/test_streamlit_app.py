from copy import deepcopy
from unittest.mock import Mock
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from frontend.api_client import APIClient, APIClientError, Health, RAGReply, Stats

APP = Path(__file__).resolve().parents[2] / "frontend/app.py"


@pytest.fixture
def app_client(monkeypatch, reply_payload):
    client = Mock()
    client.check_health.return_value = Health(status="ok", index_ready=True, model_loaded=True)
    client.get_stats.return_value = Stats(vectors=2768, source_documents=30, state="complete")
    client.ask.return_value = RAGReply.model_validate(reply_payload)
    monkeypatch.setattr(APIClient, "from_environment", lambda: client)
    return client


def button(app, label):
    return next(b for b in app.button if b.label == label)


def test_chat_sources_history_and_reset(app_client, reply_payload):
    app = AppTest.from_file(APP).run()
    assert not app.exception
    assert app.title[0].value == "WebCognitive"
    assert app.slider[0].min == 1 and app.slider[0].max == 20
    app.chat_input[0].set_value(reply_payload["question"]).run()
    assert not app.exception
    assert len(app.chat_message) == 2
    assert any(t.value == reply_payload["answer"] for t in app.text)
    assert app.expander[0].label == "[S7] · PDF · Page 9"
    assert any(t.value == "guide.pdf" for t in app.text)
    assert any(t.value == reply_payload["sources"][0]["text"] for t in app.code)
    app.run()
    assert len(app.chat_message) == 2
    app_client.ask.assert_called_once_with(reply_payload["question"], 5)
    button(app, "Nouvelle conversation").click().run()
    assert not app.exception and len(app.chat_message) == 0


def test_offline_disables_sending_and_can_reconnect(app_client):
    app_client.check_health.side_effect = APIClientError("Le serveur est indisponible.", "connection")
    app = AppTest.from_file(APP).run()
    assert not app.exception
    assert app.chat_input[0].disabled
    assert any("indisponible" in c.value for c in app.caption)
    app_client.ask.assert_not_called()
    app_client.check_health.side_effect = None
    button(app, "Vérifier la connexion").click().run()
    assert not app.exception and not app.chat_input[0].disabled


@pytest.mark.parametrize("status", ["insufficient_evidence", "generation_rejected"])
def test_abstention_is_visible_without_fake_sources(app_client, reply_payload, status):
    payload = deepcopy(reply_payload)
    payload.update(status=status, answer="Informations insuffisantes.", sources=[])
    app_client.ask.return_value = RAGReply.model_validate(payload)
    app = AppTest.from_file(APP).run()
    app.chat_input[0].set_value(reply_payload["question"]).run()
    assert not app.exception
    assert len(app.expander) == 0
    assert any(t.value == "Informations insuffisantes." for t in app.text)
    assert len(app.info if status == "insufficient_evidence" else app.warning) > 0


def test_document_html_and_markdown_are_only_text(app_client, reply_payload):
    payload = deepcopy(reply_payload)
    hostile = '<img src="https://example.org/track" onerror="alert(1)"> [lien](file:///C:/private)'
    payload["answer"] = hostile + " [S7]"
    payload["sources"][0].update(document="<script>alert(1)</script>.txt", text=hostile)
    app_client.ask.return_value = RAGReply.model_validate(payload)
    app = AppTest.from_file(APP).run()
    app.chat_input[0].set_value(reply_payload["question"]).run()
    assert not app.exception
    assert any(t.value == hostile for t in app.code)
    assert all(hostile not in m.value for m in app.markdown)
    assert all("<script>" not in e.label for e in app.expander)


def test_frontend_never_reads_or_displays_admin_token(app_client, monkeypatch, reply_payload):
    monkeypatch.setenv("WEBCOGNITIVE_ADMIN_TOKEN", "never-display-test-sentinel")
    app = AppTest.from_file(APP).run()
    app_client.ask.side_effect = APIClientError("Le modèle local met trop de temps à répondre.", "timeout")
    app.chat_input[0].set_value(reply_payload["question"]).run()
    assert not app.exception and app.error
    visible = [element.value for kind in (app.text, app.markdown, app.caption, app.error) for element in kind]
    assert all("never-display-test-sentinel" not in value for value in visible)


def test_inflight_disables_all_send_controls(app_client):
    app = AppTest.from_file(APP).run()
    app.session_state["wce_pending"] = {"id": "test", "question": "Question ?", "top_k": 5, "stage": "inflight"}
    app.run()
    assert not app.exception
    assert app.chat_input[0].disabled and app.slider[0].disabled
    assert all(b.disabled for b in app.button)
    app_client.ask.assert_not_called()


def test_excerpt_preserves_leading_spaces_and_newlines(app_client, reply_payload):
    payload = deepcopy(reply_payload)
    text = "\n  Un passage avec des blancs conservés. \n\n"
    payload["sources"][0]["text"] = text
    app_client.ask.return_value = RAGReply.model_validate(payload)
    app = AppTest.from_file(APP).run()
    app.chat_input[0].set_value(payload["question"]).run()
    assert not app.exception
    assert app.code[0].value == text


def test_api_change_refreshes_connection_without_losing_history(app_client):
    app_client.base_url = "http://127.0.0.1:8000"
    app = AppTest.from_file(APP).run()
    app.session_state["wce_messages"] = [{"role": "user", "content": "Question conservée"}]
    app_client.base_url = "http://127.0.0.1:8771"
    app.run()
    assert not app.exception and app_client.check_health.call_count == 2
    assert app.session_state["wce_connection_api"] == "http://127.0.0.1:8771"
    assert app.session_state["wce_messages"][0]["content"] == "Question conservée"


@pytest.mark.parametrize("index", range(4))
def test_each_suggestion_sends_its_real_question_once(app_client, reply_payload, index):
    from frontend.ui_components import EXAMPLES
    app = AppTest.from_file(APP).run()
    label, question = EXAMPLES[index]
    button(app, label).click().run()
    assert not app.exception
    app_client.ask.assert_called_once_with(question, 5)
    assert app.session_state["wce_messages"][0]["content"] == question
    app.run()
    assert app_client.ask.call_count == 1
