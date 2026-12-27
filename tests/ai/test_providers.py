import json
from types import SimpleNamespace

import pytest

from app.ai.gemini_provider import GeminiProvider
from app.ai.groq_provider import GroqProvider
from app.errors import AiError


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_groq_returns_the_answer_text_and_sends_the_key_in_the_header():
    seen = {}

    def opener(request, timeout):
        seen["auth"] = request.get_header("Authorization")
        seen["timeout"] = timeout
        return FakeResponse({"choices": [{"message": {"content": "Sea View is best"}}]})

    assert GroqProvider("KEY123", opener=opener).ask("hi") == "Sea View is best"
    assert seen["auth"] == "Bearer KEY123" and seen["timeout"] == 10


@pytest.mark.parametrize("payload", [{}, {"choices": []}, {"choices": [{"message": {"content": ""}}]}])
def test_groq_bad_answers_raise_ai_error(payload):
    with pytest.raises(AiError):
        GroqProvider("k", opener=lambda request, timeout: FakeResponse(payload)).ask("hi")


def test_groq_network_failure_raises_ai_error_without_the_key():
    def opener(request, timeout):
        raise OSError("no internet KEY123")
    with pytest.raises(AiError) as caught:
        GroqProvider("KEY123", opener=opener).ask("hi")
    assert "KEY123" not in caught.value.message


def fake_gemini(text=None, error=None):
    def generate_content(model, contents):
        if error:
            raise error
        return SimpleNamespace(text=text)
    return SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))


def test_gemini_returns_text():
    assert GeminiProvider("k", client=fake_gemini("Hill Top")).ask("hi") == "Hill Top"


def test_gemini_errors_and_empty_answers_raise_ai_error():
    with pytest.raises(AiError):
        GeminiProvider("k", client=fake_gemini(error=RuntimeError("boom"))).ask("hi")
    with pytest.raises(AiError):
        GeminiProvider("k", client=fake_gemini(text=None)).ask("hi")
