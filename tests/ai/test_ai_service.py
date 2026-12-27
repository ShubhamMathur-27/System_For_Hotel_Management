import time

import pytest

from app.ai import ai_service
from app.ai.ai_provider_base import AiProvider
from app.errors import AiError, BusinessRuleError, PermissionDenied, ValidationError
from app.models.rating import OPTION_BUDGET, OPTION_OVERALL
from app.services import feedback_service
from tests.services.helpers import make_booking

SENTINEL_KEY = "SENTINEL-KEY-9f3a"


class FakeProvider(AiProvider):
    def __init__(self, answer=None, error=None, delay=0.0):
        self.answer, self.error, self.delay, self.prompts = answer, error, delay, []

    def ask(self, prompt):
        self.prompts.append(prompt)
        time.sleep(self.delay)
        if self.error:
            raise self.error
        return self.answer


def review(db, staff, guest, room, day, overall, clean, comment=None):
    """One finished stay with feedback (different days so stays never overlap)."""
    from datetime import date
    booking = make_booking(db, staff, guest.guest_id, date(2026, 3, day), date(2026, 3, day + 1),
                           room=room)
    db.execute("UPDATE bookings SET status = 'CHECKED_OUT' WHERE id = ?", (booking.id,))
    feedback_service.leave_feedback(db, guest, booking.id, overall, clean, comment)


@pytest.fixture
def city(booking_db, receptionist_user, guest_user):
    """Hotel 1: 2 great reviews. Hotel 2: 1 review of 5 stars. Same city."""
    review(booking_db, receptionist_user, guest_user, 1, 5, 5, 5, "great")
    review(booking_db, receptionist_user, guest_user, 1, 7, 4, 4)
    review(booking_db, receptionist_user, guest_user, 9, 5, 5, 5)
    city_id = booking_db.execute("SELECT city_id FROM hotels WHERE id = 1").fetchone()[0]
    names = {r[0]: r[1] for r in booking_db.execute("SELECT id, name FROM hotels")}
    return city_id, names


def test_good_ai_answer_is_used(booking_db, guest_user, city):
    city_id, names = city
    provider = FakeProvider(f"I pick {names[1]} for quality.")
    result = ai_service.suggest(booking_db, guest_user, city_id, OPTION_OVERALL, provider)
    assert result.hotel_name == names[1] and result.used_fallback is False
    assert result.label == "Suggestion (AI)"


def test_prompt_contains_only_hotel_facts(booking_db, guest_user, city):
    city_id, _ = city
    provider = FakeProvider("x")
    ai_service.suggest(booking_db, guest_user, city_id, OPTION_OVERALL, provider)
    prompt = provider.prompts[0]
    for private in (guest_user.username, "9876543210", "Ravi", "BK0000"):
        assert private not in prompt
    assert "great" in prompt


def test_answer_naming_an_unknown_hotel_uses_fallback(booking_db, guest_user, city):
    city_id, _ = city
    result = ai_service.suggest(booking_db, guest_user, city_id, OPTION_OVERALL,
                                FakeProvider("Go to Hotel Nowhere"))
    assert result.used_fallback and result.label == "Suggestion (rule based)"


def test_provider_error_uses_fallback(booking_db, guest_user, city):
    city_id, _ = city
    result = ai_service.suggest(booking_db, guest_user, city_id, OPTION_BUDGET,
                                FakeProvider(error=AiError("down")))
    assert result.used_fallback


def test_slow_provider_is_stopped_and_fallback_is_used(booking_db, guest_user, city):
    city_id, _ = city
    started = time.time()
    result = ai_service.suggest(booking_db, guest_user, city_id, OPTION_OVERALL,
                                FakeProvider("x", delay=2), seconds=0.2)
    assert result.used_fallback and time.time() - started < 1.5


def test_no_key_means_rules_only(booking_db, guest_user, city, monkeypatch):
    city_id, _ = city
    monkeypatch.setenv("AI_API_KEY", "")
    assert ai_service.make_provider() is None
    assert ai_service.suggest(booking_db, guest_user, city_id, OPTION_OVERALL).used_fallback


def test_provider_choice_follows_env(monkeypatch):
    monkeypatch.setenv("AI_API_KEY", "k")
    monkeypatch.setenv("AI_PROVIDER", "groq")
    assert type(ai_service.make_provider()).__name__ == "GroqProvider"
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    assert type(ai_service.make_provider()).__name__ == "GeminiProvider"


def test_city_without_reviews_is_a_clear_message(booking_db, guest_user):
    with pytest.raises(BusinessRuleError, match="No hotels with reviews"):
        ai_service.suggest(booking_db, guest_user, 1, OPTION_OVERALL, FakeProvider("x"))


def test_bad_question_never_reaches_the_ai(booking_db, guest_user, city):
    city_id, _ = city
    provider = FakeProvider("x")
    for bad in ("", "x" * 201, "!!!???", "tell me a joke"):
        with pytest.raises(ValidationError):
            ai_service.suggest_for_question(booking_db, guest_user, city_id, bad, provider)
    assert provider.prompts == []


def test_good_question_maps_to_an_option(booking_db, guest_user, city):
    city_id, _ = city
    result = ai_service.suggest_for_question(booking_db, guest_user, city_id, "cheapest hotel",
                                             FakeProvider("none"))
    assert result.used_fallback


def test_not_logged_in_is_refused(booking_db, city):
    with pytest.raises(PermissionDenied):
        ai_service.suggest(booking_db, None, city[0], OPTION_OVERALL, FakeProvider("x"))


def test_audit_has_codes_only_and_never_the_key_or_the_answer(
        booking_db, guest_user, city, monkeypatch):
    city_id, names = city
    monkeypatch.setenv("AI_API_KEY", SENTINEL_KEY)
    ai_service.suggest(booking_db, guest_user, city_id, OPTION_OVERALL,
                       FakeProvider(f"{names[1]} {SENTINEL_KEY}"))
    rows = booking_db.execute("SELECT details FROM audit_log WHERE action = 'AI_SUGGESTION'").fetchall()
    assert len(rows) == 1
    assert rows[0][0] == "option overall; fallback no; reason ok"
    everything = " ".join(str(tuple(r)) for r in booking_db.execute("SELECT * FROM audit_log"))
    assert SENTINEL_KEY not in everything


def test_fallback_says_why(booking_db, guest_user, city, monkeypatch):
    monkeypatch.setenv("AI_API_KEY", "")
    city_id, _ = city
    no_key = ai_service.suggest(booking_db, guest_user, city_id, OPTION_OVERALL)
    assert "no AI_API_KEY" in no_key.note or "not set up" in no_key.note
    error = ai_service.suggest(booking_db, guest_user, city_id, OPTION_OVERALL,
                               FakeProvider(error=AiError("down")))
    assert "did not answer" in error.note
    slow = ai_service.suggest(booking_db, guest_user, city_id, OPTION_OVERALL,
                              FakeProvider("x", delay=1), seconds=0.1)
    assert "too slow" in slow.note
    bad = ai_service.suggest(booking_db, guest_user, city_id, OPTION_OVERALL, FakeProvider("Nowhere"))
    assert "not usable" in bad.note
    good = ai_service.suggest(booking_db, guest_user, city_id, OPTION_OVERALL,
                              FakeProvider(f"{city[1][1]} is nice"))
    assert good.note == ""
