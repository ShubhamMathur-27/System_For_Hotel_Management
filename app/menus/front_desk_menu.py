"""Staff menu: everything at the front desk (check-in, services, check-out, cleaning)."""
from app.menus import checkout_menu, stay_menu
from app.menus.menu_runner import run_menu


def run(conn, session) -> bool:
    """Front desk menu (an action of the receptionist and admin menus)."""
    options = [
        ("Check-in", stay_menu.check_in_action),
        ("Add service to a stay", stay_menu.add_service_action),
        ("Extend stay", stay_menu.extend_stay_action),
        ("Check-out and invoice", checkout_menu.checkout_action),
        ("Due today (arrivals and departures)", stay_menu.due_today_action),
        ("Housekeeping (clean rooms)", stay_menu.housekeeping_action),
        ("Back", lambda conn, session: True),
    ]
    run_menu("Front desk", options, conn, session)
    return False
