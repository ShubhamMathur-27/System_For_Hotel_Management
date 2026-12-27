"""Menus for feedback and the AI suggestion."""
import builtins

import pytest

from app.menus import ai_menu, feedback_menu
from app.session import Session
from app.services import feedback_service
from tests.services.helpers import make_booking


def run_menu_function(function, answers, db, user, monkeypatch, capsys, *args):
    answers = iter(answers)
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))
    session = Session()
    session.user = user
    function(db, session, *args)
    return capsys.readouterr().out


@pytest.fixture
def finished(booking_db, receptionist_user, guest_user):
    booking = make_booking(booking_db, receptionist_user, guest_user.guest_id)
    booking_db.execute("UPDATE bookings SET status = 'CHECKED_OUT' WHERE id = ?", (booking.id,))
    return booking


def test_form_asks_again_for_a_bad_rating_at_once(booking_db, guest_user, finished,
                                                  monkeypatch, capsys):
    out = run_menu_function(feedback_menu.fill_feedback_form, ["7", "5", "4", "Nice"],
                            booking_db, guest_user, monkeypatch, capsys, finished.id)
    assert "Rating must be a whole number from 1 to 5." in out
    assert "Thank you for your feedback." in out
    assert feedback_service.has_feedback(booking_db, finished.id)


def test_offer_can_be_declined(booking_db, guest_user, finished, monkeypatch, capsys):
    run_menu_function(feedback_menu.offer_feedback, ["n"], booking_db, guest_user,
                      monkeypatch, capsys, finished.id)
    assert not feedback_service.has_feedback(booking_db, finished.id)


def test_guest_menu_lists_only_stays_waiting_for_feedback(booking_db, guest_user, finished,
                                                          monkeypatch, capsys):
    out = run_menu_function(feedback_menu.give_feedback_action, ["1", "5", "5", ""],
                            booking_db, guest_user, monkeypatch, capsys)
    assert "BK000001" in out and "Thank you for your feedback." in out
    again = run_menu_function(feedback_menu.give_feedback_action, [], booking_db, guest_user,
                              monkeypatch, capsys)
    assert "no stay waiting" in again


def test_ai_menu_without_reviews_shows_the_message(booking_db, guest_user, monkeypatch, capsys):
    monkeypatch.setenv("AI_API_KEY", "")
    out = run_menu_function(ai_menu.ask_ai_action, ["1"], booking_db, guest_user,
                            monkeypatch, capsys, 1)
    assert "No hotels with reviews in this city yet." in out


def test_ai_menu_rejects_a_bad_question_with_a_message(booking_db, guest_user, monkeypatch, capsys):
    monkeypatch.setenv("AI_API_KEY", "")
    out = run_menu_function(ai_menu.ask_ai_action, ["4", "tell me a joke"], booking_db,
                            guest_user, monkeypatch, capsys, 1)
    assert "short question about hotels" in out


def test_ai_menu_gives_rule_based_suggestion_without_a_key(booking_db, receptionist_user, guest_user,
                                                           finished, monkeypatch, capsys):
    monkeypatch.setenv("AI_API_KEY", "")
    feedback_service.leave_feedback(booking_db, guest_user, finished.id, 5, 5)
    city_id = booking_db.execute("SELECT city_id FROM hotels WHERE id = 1").fetchone()[0]
    out = run_menu_function(ai_menu.ask_ai_action, ["1"], booking_db, guest_user,
                            monkeypatch, capsys, city_id)
    assert "Suggestion (rule based)" in out and "Grand Delhi Palace" in out
