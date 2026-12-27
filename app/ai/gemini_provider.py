"""Google Gemini. The only file that uses the google-genai library (Boundaries rule)."""
from app import messages
from app.ai.ai_provider_base import TIMEOUT_SECONDS, AiProvider
from app.errors import AiError

DEFAULT_MODEL = "gemini-3.5-flash-lite"


class GeminiProvider(AiProvider):
    """Asks Gemini. `client` is only given by tests."""

    def __init__(self, api_key: str, model: str = "", client=None):
        self._api_key = api_key
        self._model = model or DEFAULT_MODEL
        self._client = client

    def _get_client(self):
        """Create the real client the first time it is needed."""
        if self._client is None:
            from google import genai
            from google.genai import types
            options = types.HttpOptions(timeout=TIMEOUT_SECONDS * 1000)
            self._client = genai.Client(api_key=self._api_key, http_options=options)
        return self._client

    def ask(self, prompt: str) -> str:
        """Send the prompt to Gemini."""
        try:
            response = self._get_client().models.generate_content(
                model=self._model, contents=prompt)
            text = response.text
        except Exception as error:          # any library or network problem -> fallback
            raise AiError(messages.AI_RULE_LABEL) from error
        if not text:
            raise AiError(messages.AI_RULE_LABEL)
        return text
