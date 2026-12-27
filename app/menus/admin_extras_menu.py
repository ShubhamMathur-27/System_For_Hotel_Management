"""Admin screens for the extra services (breakfast, spa ...)."""
from app import messages
from app.menus.admin_inputs import choose_one, status_text
from app.services import extras_admin_service as service
from app.utils import console
from app.utils.money import format_rupees, parse_rupees
from app.utils.table_printer import print_table


def _price_checker(text: str) -> int:
    """Typed rupees -> paise, checked against the service price range."""
    paise = parse_rupees(text)
    service.check_price(paise)
    return paise


def list_action(conn, session) -> bool:
    """Show all services."""
    console.print_heading("Services")
    items = service.list_services(conn, session.user)
    print_table(["No.", "Service", "Price", "Status"],
                [[n, s.name, format_rupees(s.price_paise), status_text(s.is_active)]
                 for n, s in enumerate(items, 1)])
    return False


def add_action(conn, session) -> bool:
    """Create a service."""
    console.print_heading("Add service")
    name = console.ask_valid("Service name: ", lambda t: service.check_name(conn, session.user, t))
    price = console.ask_valid("Price in rupees: ", _price_checker)
    service.add_service(conn, session.user, name, price)
    console.print_message(messages.SERVICE_CREATED)
    return False


def change_price_action(conn, session) -> bool:
    """Change a service price."""
    console.print_heading("Change a service price")
    item = choose_one("Service: ", service.list_services(conn, session.user),
                      lambda s: f"{s.name} ({format_rupees(s.price_paise)})")
    if item is None:
        return False
    price = console.ask_valid(f"New price in rupees (now {format_rupees(item.price_paise)}): ",
                              _price_checker)
    service.change_service_price(conn, session.user, item.id, price)
    console.print_message(messages.SERVICE_PRICE_CHANGED)
    return False


def switch_action(conn, session) -> bool:
    """Switch a service on or off."""
    console.print_heading("Switch a service on or off")
    item = choose_one("Service: ", service.list_services(conn, session.user),
                      lambda s: f"{s.name} ({status_text(s.is_active)})")
    if item is None:
        return False
    service.set_service_active(conn, session.user, item.id, not item.is_active)
    console.print_message(messages.SERVICE_SWITCHED_OFF if item.is_active
                          else messages.SERVICE_SWITCHED_ON)
    return False
