"""Who may do what (table in docs/01_BUSINESS_RULES.md section 16).
Services call these functions, so access is checked in the business code, not only in menus."""
from app import messages
from app.errors import PermissionDenied
from app.models.user import ALL_ROLES, ROLE_ADMIN, STAFF_ROLES, User

AREA_OWN_ACCOUNT = "OWN_ACCOUNT"       # own profile, bookings, invoices, points
AREA_SEARCH = "SEARCH"                 # search hotels and rooms, ask AI
AREA_BOOK_OWN = "BOOK_OWN"             # book, change, cancel own booking
AREA_BOOK_ANY = "BOOK_ANY"             # book, change, cancel for any guest
AREA_FRONT_DESK = "FRONT_DESK"         # guests, notes, check-in, services, check-out, housekeeping, billing
AREA_ADMIN_SETUP = "ADMIN_SETUP"       # hotels, rooms, prices, seasons, services, codes, users
AREA_REPORTS = "REPORTS"               # reports, audit log, backup, restore, export

AREA_ROLES = {
    AREA_OWN_ACCOUNT: ALL_ROLES,
    AREA_SEARCH: ALL_ROLES,
    AREA_BOOK_OWN: ALL_ROLES,
    AREA_BOOK_ANY: STAFF_ROLES,
    AREA_FRONT_DESK: STAFF_ROLES,
    AREA_ADMIN_SETUP: (ROLE_ADMIN,),
    AREA_REPORTS: (ROLE_ADMIN,),
}


def require_role(user: User | None, allowed_roles: tuple[str, ...]) -> User:
    """Return the user if logged in with an allowed role, else raise PermissionDenied."""
    if user is None or user.role not in allowed_roles:
        raise PermissionDenied(messages.NOT_ALLOWED)
    return user


def require_area(user: User | None, area: str) -> User:
    """Return the user if their role may use this area, else raise PermissionDenied."""
    return require_role(user, AREA_ROLES[area])


def require_own_or_staff(user: User | None, guest_id: int) -> User:
    """Staff may use any guest record. A guest only their own (BRL-17)."""
    require_role(user, ALL_ROLES)
    if user.role in STAFF_ROLES or user.guest_id == guest_id:
        return user
    raise PermissionDenied(messages.NOT_YOUR_RECORD)
