"""Ollama client tests mock HTTP so they do not require a running model."""

import json
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError

import pytest

from src.ollama_client import OllamaClient, OllamaError


class FakeResponse:
    def __init__(self, body: dict):
        self.body = BytesIO(json.dumps(body).encode("utf-8"))

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body.read()


def test_local_model_translation_uses_local_chat_api_and_labels_output():
    rows = [{"galo": "ne", "english": "I"}]
    sentences = [
        {"galo_sentence": "ne an cho", "english_sentence": "I eat rice", "verified": "false"}
    ]
    response = FakeResponse({"message": {"content": "ne mi cho"}})
    with patch("src.ollama_client.urlopen", return_value=response) as mocked:
        result = OllamaClient().suggest_translation(
            "I see rice", "English", "Galo", "test-model", rows, sentences, ["rice"]
        )

    request = mocked.call_args.args[0]
    assert request.full_url == "http://127.0.0.1:11434/api/chat"
    assert result["translated_text"] == "ne mi cho"
    assert result["method"] == "Ollama local AI-generated suggestion (test-model)"
    assert result["unknown_words"] == ["rice"]
    sent_payload = json.loads(request.data.decode("utf-8"))
    assert sent_payload["model"] == "test-model"
    assert sent_payload["stream"] is False
    assert "machine-extracted candidates" in sent_payload["messages"][0]["content"]


def test_cloud_mode_needs_key_and_uses_authorized_https_endpoint():
    with pytest.raises(OllamaError, match="needs an API key"):
        OllamaClient("https://ollama.com")

    response = FakeResponse({"message": {"content": "ne an cho"}})
    with patch("src.ollama_client.urlopen", return_value=response) as mocked:
        result = OllamaClient("https://ollama.com", api_key="test-secret").suggest_translation(
            "I eat rice", "English", "Galo", "gemma4:31b", [], []
        )

    request = mocked.call_args.args[0]
    assert request.full_url == "https://ollama.com/api/chat"
    assert request.get_header("Authorization") == "Bearer test-secret"
    assert result["method"] == "Ollama Cloud AI-generated suggestion (gemma4:31b)"
    assert "Ollama Cloud" in result["message"]


def test_connection_error_is_actionable():
    with patch("src.ollama_client.urlopen", side_effect=URLError("refused")):
        with pytest.raises(OllamaError, match="Start the Ollama app/service"):
            OllamaClient().suggest_translation("hello", "English", "Galo", "test-model", [], [])


def test_client_rejects_remote_hosts():
    with pytest.raises(ValueError, match="local Ollama address or the official"):
        OllamaClient("https://example.com")
