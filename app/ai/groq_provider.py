"""Groq (OpenAI-compatible web address). Uses only the standard library."""
import json
import urllib.request

from app import messages
from app.ai.ai_provider_base import TIMEOUT_SECONDS, AiProvider
from app.errors import AiError

URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "llama-3.1-8b-instant"


class GroqProvider(AiProvider):
    """Asks Groq. `opener` is only given by tests (a fake urlopen)."""

    def __init__(self, api_key: str, model: str = "", opener=None):
        self._api_key = api_key
        self._model = model or DEFAULT_MODEL
        self._opener = opener or urllib.request.urlopen

    def _make_request(self, prompt: str) -> urllib.request.Request:
        """The web request with the prompt and the key in the header."""
        body = json.dumps({"model": self._model,
                           "messages": [{"role": "user", "content": prompt}]}).encode("utf-8")
        headers = {"Content-Type": "application/json",
                   "Authorization": "Bearer " + self._api_key}
        return urllib.request.Request(URL, data=body, headers=headers, method="POST")

    def ask(self, prompt: str) -> str:
        """Send the prompt to Groq."""
        try:
            with self._opener(self._make_request(prompt), timeout=TIMEOUT_SECONDS) as response:
                data = json.loads(response.read().decode("utf-8"))
            text = data["choices"][0]["message"]["content"]
        except Exception as error:          # network, JSON or shape problems -> fallback
            raise AiError(messages.AI_RULE_LABEL) from error
        if not text:
            raise AiError(messages.AI_RULE_LABEL)
        return text
