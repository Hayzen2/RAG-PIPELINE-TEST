"""Check the Gemini request and response handling without using API quota."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src import assistant

STORE = "fileSearchStores/test-store"
QUESTION = "How do I add a YouTube video?"
EXPECTED_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


@pytest.fixture
def create(monkeypatch):
    monkeypatch.setattr(assistant, "load_dotenv", Mock())
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "test-model")
    monkeypatch.setenv("GEMINI_FILE_SEARCH_ID", STORE)
    client = Mock()
    monkeypatch.setattr(assistant.genai, "Client", Mock(return_value=client))
    return client.interactions.create


def test_request_uses_exact_prompt_question_and_store(create):
    create.return_value = SimpleNamespace(output_text="Test answer")
    assistant.ask_question(QUESTION)

    create.assert_called_once()
    request = create.call_args.kwargs
    assert request["model"] == "test-model"
    assert request["system_instruction"] == EXPECTED_PROMPT
    assert request["input"] == QUESTION
    assert request.get("stream", False) is False
    assert request["tools"] == [
        {"type": "file_search", "file_search_store_names": [STORE]}
    ]


def test_answer_preserves_article_url(create):
    answer = (
        "- Open the YouTube app and paste the video URL.\n"
        "Article URL: https://support.optisigns.com/hc/en-us/articles/360051014713"
    )
    create.return_value = SimpleNamespace(output_text=answer)
    assert assistant.ask_question(QUESTION) == answer


@pytest.mark.parametrize(
    "response", [SimpleNamespace(output_text=None), SimpleNamespace()]
)
def test_missing_text_is_reported(create, response):
    create.return_value = response
    with pytest.raises(RuntimeError, match="no text response"):
        assistant.ask_question(QUESTION)


def test_api_error_reaches_caller(create):
    create.side_effect = TimeoutError("Gemini request timed out")
    with pytest.raises(TimeoutError, match="timed out"):
        assistant.ask_question(QUESTION)
