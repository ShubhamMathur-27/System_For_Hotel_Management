"""Runs the search screen with typed answers and checks what is printed."""
import pytest

from app.database.seed import seed_hotels
from app.menus import hotel_search_menu
from app.session import Session
from app.utils import console


@pytest.fixture
def screen(db, guest_user, monkeypatch, capsys):
    """Call screen(['1', '2', ...]) to type answers; returns everything printed."""
    seed_hotels.seed(db)
    session = Session()
    session.log_in(guest_user)

    def run(answers):
        typed = iter(answers)
        monkeypatch.setattr("builtins.input", lambda prompt="": print(prompt) or next(typed))
        hotel_search_menu.search_action(db, session)
        return capsys.readouterr().out
    return run


# City list is alphabetical: 1 Ahmedabad, 2 Bangalore, 3 Chennai, 4 Delhi, 5 Jaipur, 6 Kolkata, 7 Mumbai, 8 Back.
# Hotel list: 4 hotels, 5 = Ask AI, 6 = Back to cities.  Room-type list: 1 Any, 2 Standard, 3 Deluxe, 4 Premium, 5 Suite.
def test_hotel_list_shows_no_reviews_and_prices(screen):
    out = screen(["7", "6", "8"])
    assert "Marine Drive Grand" in out
    assert "No reviews yet" in out
    assert "Rs. 3,000.00" in out


def test_rooms_of_hotel_all_eight_then_back(screen):
    out = screen(["7", "1", "1", "", "", "", "1", "2", "8"])
    assert out.count("Available") == 8


def test_filter_suites_only(screen):
    out = screen(["7", "1", "5", "", "", "", "1", "2", "8"])
    assert "Suite" in out
    assert "Standard" not in out.split("Room | Type")[1]


def test_min_bigger_than_max_error_comes_at_once(screen):
    # After the bad max (1000) the next question is the max again, not the floor.
    out = screen(["7", "1", "1", "4000", "1000", "7000", "", "1", "2", "8"])
    assert out.count("Minimum price cannot be bigger than maximum price.") == 1
    error_at = out.index("Minimum price cannot be bigger")
    assert out.count("Highest price you want") == 2          # asked again at once
    assert out.index("Floor 1-20") > out.rindex("Highest price you want") > error_at
    assert out.count("Available") == 4          # Deluxe + Premium


def test_bad_floor_text_asked_again(screen):
    out = screen(["7", "1", "1", "", "", "abc", "0", "9", "1", "2", "8"])
    assert out.count("Floor must be a whole number from 1 to 20.") == 2
    assert "Nothing found." in out


def test_sort_high_to_low(screen):
    out = screen(["7", "1", "1", "", "", "", "2", "2", "8"])
    table = out.split("Room | Type")[1]
    assert table.index("Suite") < table.index("Standard")


def test_back_from_city_list(screen):
    assert "Choose a city" in screen(["8"])
