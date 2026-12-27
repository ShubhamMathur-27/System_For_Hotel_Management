"""The one base class for AI providers: give a prompt, get text back."""
from abc import ABC, abstractmethod

TIMEOUT_SECONDS = 10


class AiProvider(ABC):
    """A provider has one job: ask(prompt) -> answer text. It raises AiError on any failure."""

    @abstractmethod
    def ask(self, prompt: str) -> str:
        """Send the prompt and return the answer text."""
