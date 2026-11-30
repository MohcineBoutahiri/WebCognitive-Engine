from unittest.mock import Mock
from frontend.api_client import APIClientError, RAGReply
from frontend.chat_controller import ChatController


def test_session_history_and_separate_questions(reply_payload):
    state = {}
    controller = ChatController(state)
    client = Mock()
    client.ask.return_value = RAGReply.model_validate(reply_payload)
    assert controller.enqueue(reply_payload["question"], 5)
    assert controller.busy
    assert not controller.enqueue("Autre demande", 5)
    assert not controller.reset()
    assert controller.send_pending(client)
    assert not controller.send_pending(client)
    client.ask.assert_called_once_with(reply_payload["question"], 5)
    assert [m["role"] for m in controller.messages] == ["user", "assistant"]
    assert controller.messages[1]["sources"][0]["citation_id"] == "S7"
    assert not controller.busy
    restored = ChatController(state)
    assert len(restored.messages) == 2
    assert restored.reset() and restored.messages == []
    assert ChatController({}).messages == []


def test_error_is_kept_and_busy_state_cleared():
    controller = ChatController({})
    client = Mock()
    client.ask.side_effect = APIClientError("Le serveur est indisponible.", "connection")
    assert controller.enqueue("Question française ?")
    controller.send_pending(client)
    assert not controller.busy
    assert controller.messages[-1]["status"] == "error"
    assert controller.messages[-1]["sources"] == []
    assert controller.reset()


def test_inflight_is_not_sent_again():
    controller = ChatController({})
    controller.enqueue("Question ?")
    controller.state["wce_pending"]["stage"] = "inflight"
    client = Mock()
    assert not controller.send_pending(client)
    client.ask.assert_not_called()


def test_empty_question_or_invalid_k_does_not_add_history():
    controller = ChatController({})
    assert not controller.enqueue(" ")
    assert not controller.enqueue("question", 21)
    assert not controller.messages
    assert controller.state["wce_notice"]
