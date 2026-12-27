"""Gives a hotel suggestion: asks the AI (max 10 seconds), checks the answer, and uses the
rule-based answer whenever the AI is off, slow, failing or wrong. Every request is audited."""
import sqlite3
import threading

from app import messages
from app.ai import answer_checker, prompt_builder, question_checker, rule_based_suggester
from app.ai.ai_provider_base import TIMEOUT_SECONDS, AiProvider
from app.ai.gemini_provider import GeminiProvider
from app.ai.groq_provider import GroqProvider
from app.config import app_config
from app.errors import AiError, BusinessRuleError
from app.models.rating import HotelRatingStats, Suggestion
from app.models.user import User
from app.services import audit_service, rating_service

REASON_MAX = 300
# Fixed reason codes for the audit log (never text from the AI, never keys).
REASON_OK, REASON_NO_KEY, REASON_ERROR = "ok", "no_key", "error"
REASON_TIMEOUT, REASON_BAD_ANSWER = "timeout", "bad_answer"
_WHY_TEXT = {REASON_NO_KEY: messages.AI_WHY_NO_KEY, REASON_ERROR: messages.AI_WHY_ERROR,
             REASON_TIMEOUT: messages.AI_WHY_TIMEOUT, REASON_BAD_ANSWER: messages.AI_WHY_BAD_ANSWER}


def make_provider() -> AiProvider | None:
    """The provider chosen in .env, or None when no key is set (then only rules are used)."""
    key = app_config.get_ai_api_key()
    if not key:
        return None
    model = app_config.get_ai_model()
    if app_config.get_ai_provider() == "groq":
        return GroqProvider(key, model)
    return GeminiProvider(key, model)


def _ask_with_limit(provider: AiProvider, prompt: str, seconds: float) -> str:
    """Ask in a helper thread and stop waiting after `seconds`. Raises AiError on any problem."""
    result: dict = {}

    def work() -> None:
        try:
            result["answer"] = provider.ask(prompt)
        except Exception as error:      # nothing may escape the thread
            result["error"] = error

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(seconds)
    if thread.is_alive():
        raise AiError(messages.AI_RULE_LABEL) from TimeoutError()
    if "error" in result:
        raise AiError(messages.AI_RULE_LABEL) from result["error"]
    return result["answer"]


def _try_ai(provider: AiProvider | None, option: str, hotels: list[HotelRatingStats],
            seconds: float) -> tuple[Suggestion | None, str]:
    """The AI suggestion (or None) and the reason code for the audit log."""
    if provider is None:
        return None, REASON_NO_KEY
    try:
        answer = _ask_with_limit(provider, prompt_builder.build_prompt(option, hotels), seconds)
    except AiError as error:
        timed_out = isinstance(error.__cause__, TimeoutError)
        return None, REASON_TIMEOUT if timed_out else REASON_ERROR
    name = answer_checker.find_hotel(answer, [h.name for h in hotels])
    if name is None:
        return None, REASON_BAD_ANSWER
    return Suggestion(name, answer.strip()[:REASON_MAX], False, messages.AI_LABEL), REASON_OK


def suggest(conn: sqlite3.Connection, user: User | None, city_id: int, option: str,
            provider: AiProvider | None = None, seconds: float = TIMEOUT_SECONDS) -> Suggestion:
    """A hotel suggestion for the city and option. `provider` is given by tests only."""
    stats = rating_service.city_stats(conn, user, city_id)
    reviewed = [h for h in stats if h.review_count > 0]
    if not reviewed:
        raise BusinessRuleError(messages.AI_NO_HOTELS)
    provider = provider if provider is not None else make_provider()
    suggestion, reason = _try_ai(provider, option, reviewed, seconds)
    if suggestion is None:
        suggestion = rule_based_suggester.suggest(reviewed, option)
        suggestion.note = _WHY_TEXT.get(reason, "")
    fallback = "yes" if suggestion.used_fallback else "no"
    audit_service.log_action(conn, user.id, user.username, "AI_SUGGESTION",
                             f"option {option}; fallback {fallback}; reason {reason}")
    return suggestion


def suggest_for_question(conn: sqlite3.Connection, user: User | None, city_id: int, question,
                         provider: AiProvider | None = None,
                         seconds: float = TIMEOUT_SECONDS) -> Suggestion:
    """Check a typed question first (AC-13); a bad question never reaches the AI."""
    option = question_checker.option_from_question(question)
    return suggest(conn, user, city_id, option, provider, seconds)
