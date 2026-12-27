"""Admin: the extra services (breakfast, spa ...) and their prices. Admin only."""
import sqlite3

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError, NotFoundError, ValidationError
from app.models.service_item import ServiceItem
from app.models.user import User
from app.repositories import service_repository
from app.rules import setting_rules
from app.rules.permission_rules import AREA_ADMIN_SETUP, require_area
from app.services import audit_service
from app.utils.money import format_rupees
from app.utils.validators import validate_title

NAME_MIN, NAME_MAX = 2, 30


def list_services(conn: sqlite3.Connection, user: User | None) -> list[ServiceItem]:
    """Every service, also the ones that are switched off."""
    require_area(user, AREA_ADMIN_SETUP)
    return [ServiceItem.from_row(row) for row in service_repository.list_services(conn)]


def check_name(conn: sqlite3.Connection, user: User | None, name) -> str:
    """A valid service name that no other service has."""
    require_area(user, AREA_ADMIN_SETUP)
    name = validate_title(name, NAME_MIN, NAME_MAX)
    if service_repository.service_name_taken(conn, name):
        raise BusinessRuleError(messages.SERVICE_NAME_USED)
    return name


def check_price(price_paise) -> None:
    """A service price: from 1 paise up to the maximum (a free service is not allowed)."""
    try:
        setting_rules.check_price_paise(price_paise)
    except ValidationError:
        raise ValidationError(messages.SERVICE_PRICE_OUT_OF_RANGE.format(
            max=format_rupees(setting_rules.MAX_PRICE_PAISE)))


def add_service(conn: sqlite3.Connection, user: User | None, name: str, price_paise: int) -> int:
    """Create a service. Returns its id."""
    require_area(user, AREA_ADMIN_SETUP)
    name = check_name(conn, user, name)
    check_price(price_paise)
    with transaction(conn):
        service_id = service_repository.add_service(conn, name, price_paise)
        audit_service.log_action(conn, user.id, user.username, "SERVICE_ADDED",
                                 f"{name} at {price_paise} paise")
    return service_id


def _get_service(conn: sqlite3.Connection, service_id: int) -> sqlite3.Row:
    """The service or NotFoundError."""
    row = service_repository.find_service(conn, service_id)
    if row is None:
        raise NotFoundError(messages.SERVICE_NOT_FOUND)
    return row


def change_service_price(conn: sqlite3.Connection, user: User | None, service_id: int,
                         price_paise: int) -> None:
    """Change a price. Stays that already have the service keep their saved price."""
    require_area(user, AREA_ADMIN_SETUP)
    service = _get_service(conn, service_id)
    check_price(price_paise)
    with transaction(conn):
        service_repository.update_service_price(conn, service_id, price_paise)
        audit_service.log_action(conn, user.id, user.username, "SERVICE_PRICE_CHANGED",
                                 f"service id {service_id}: {service['price_paise']} -> "
                                 f"{price_paise} paise")


def set_service_active(conn: sqlite3.Connection, user: User | None, service_id: int,
                       active: bool) -> None:
    """Switch a service on or off (off = it cannot be added to a stay any more)."""
    require_area(user, AREA_ADMIN_SETUP)
    _get_service(conn, service_id)
    with transaction(conn):
        service_repository.set_service_active(conn, service_id, active)
        action = "SERVICE_SWITCHED_ON" if active else "SERVICE_SWITCHED_OFF"
        audit_service.log_action(conn, user.id, user.username, action, f"service id {service_id}")
