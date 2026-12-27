"""Admin screens for seasons (Peak, Off ...): list, add, change, switch on or off."""
from app import messages
from app.menus.admin_inputs import choose_one, status_text
from app.rules import setting_rules
from app.services import settings_admin_service as service
from app.utils import console
from app.utils.table_printer import print_table


def _season_label(season) -> str:
    """One season as a menu line."""
    return (f"{season.name} ({season.start_md} to {season.end_md}, {season.percent:+d}%, "
            f"{status_text(season.is_active)})")


def _warn(overlaps: list[str]) -> None:
    """Warn when the season shares days with other seasons."""
    if overlaps:
        console.print_message(messages.SEASON_OVERLAP_WARNING.format(names=", ".join(overlaps)))


def _ask_dates_and_percent() -> tuple[str, str, int]:
    """Ask the start day, end day and percent (each checked at once)."""
    console.print_message("Days are MM-DD. If the end day is before the start day, the season "
                          "crosses new year (example 12-15 to 01-15).")
    start = console.ask_valid("Start day (MM-DD): ", setting_rules.check_season_day)
    end = console.ask_valid("End day (MM-DD): ", setting_rules.check_season_day)
    percent = console.ask_int("Percent change (-90 to 100): ", setting_rules.SEASON_PERCENT_MIN,
                              setting_rules.SEASON_PERCENT_MAX)
    return start, end, percent


def list_action(conn, session) -> bool:
    """Show all seasons."""
    console.print_heading("Seasons")
    seasons = service.list_seasons(conn, session.user)
    print_table(["No.", "Season", "From", "To", "Percent", "Status"],
                [[n, s.name, s.start_md, s.end_md, s.percent, status_text(s.is_active)]
                 for n, s in enumerate(seasons, 1)])
    return False


def add_action(conn, session) -> bool:
    """Add a season."""
    console.print_heading("Add season")
    name = console.ask_valid("Season name: ", lambda t: (
        service.check_season_name(conn, session.user, t)))
    start, end, percent = _ask_dates_and_percent()
    _warn(service.add_season(conn, session.user, name, start, end, percent))
    console.print_message(messages.SEASON_ADDED)
    return False


def change_action(conn, session) -> bool:
    """Change the name, days and percent of a season."""
    console.print_heading("Change season")
    season = choose_one("Season: ", service.list_seasons(conn, session.user), _season_label)
    if season is None:
        return False
    name = console.ask_or_keep("Name", season.name, lambda t: service.check_season_name(
        conn, session.user, t, season.id))
    start, end, percent = _ask_dates_and_percent()
    _warn(service.update_season(conn, session.user, season.id, name, start, end, percent))
    console.print_message(messages.SEASON_UPDATED)
    return False


def switch_action(conn, session) -> bool:
    """Switch a season on or off."""
    console.print_heading("Switch a season on or off")
    season = choose_one("Season: ", service.list_seasons(conn, session.user), _season_label)
    if season is None:
        return False
    service.set_season_active(conn, session.user, season.id, not season.is_active)
    console.print_message(messages.SEASON_SWITCHED_OFF if season.is_active
                          else messages.SEASON_SWITCHED_ON)
    return False
