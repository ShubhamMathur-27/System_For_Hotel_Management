import builtins
from datetime import date

from app.utils import console
from app.utils.table_printer import format_table


def feed_inputs(monkeypatch, answers):
    """Make input() return the given answers one by one."""
    answers = iter(answers)
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))


def test_ask_int_repeats_until_valid(monkeypatch, capsys):
    feed_inputs(monkeypatch, ["abc", "0", "11", "5"])
    assert console.ask_int("n: ", 1, 10) == 5
    assert capsys.readouterr().out.count("Enter a whole number from 1 to 10.") == 3


def test_ask_date_repeats_until_valid(monkeypatch, capsys):
    feed_inputs(monkeypatch, ["2026-02-30", "2026-03-01"])
    assert console.ask_date("d: ") == date(2026, 3, 1)
    assert "real date" in capsys.readouterr().out


def test_ask_text_rejects_empty(monkeypatch):
    feed_inputs(monkeypatch, ["   ", "hello"])
    assert console.ask_text("t: ") == "hello"


def test_ask_choice_returns_index(monkeypatch, capsys):
    feed_inputs(monkeypatch, ["9", "2"])
    assert console.ask_choice("pick: ", ["Delhi", "Mumbai"]) == 1
    assert "choose a number from the menu (1-2)" in capsys.readouterr().out


def test_ask_yes_no(monkeypatch):
    feed_inputs(monkeypatch, ["maybe", "Y"])
    assert console.ask_yes_no("ok? ") is True


def test_table_is_aligned():
    text = format_table(["Name", "Price"], [["Suite", 7000], ["Std", 20]])
    lines = text.split("\n")
    assert lines[0] == "Name  | Price"
    assert lines[2] == "Suite | 7000 "
    assert len({len(line) for line in lines}) == 1


def test_table_with_no_rows_shows_headers_only():
    assert len(format_table(["A", "B"], []).split("\n")) == 2


def test_ask_optional_skips_on_empty_and_checks_otherwise(monkeypatch, capsys):
    from app.utils import console
    from app.utils.validators import validate_phone
    typed = iter(["   ", "123", "9876543210"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(typed))
    assert console.ask_optional("x: ", validate_phone) is None
    assert console.ask_optional("x: ", validate_phone) == "9876543210"
    assert "exactly 10 digits" in capsys.readouterr().out
