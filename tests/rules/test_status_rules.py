import pytest

from app.errors import BusinessRuleError
from app.models.booking import STATUS_BOOKED, STATUS_CANCELLED, STATUS_CHECKED_IN, STATUS_CHECKED_OUT
from app.rules import status_rules

ALL = [STATUS_BOOKED, STATUS_CHECKED_IN, STATUS_CHECKED_OUT, STATUS_CANCELLED]
ALLOWED = {(STATUS_BOOKED, STATUS_CHECKED_IN), (STATUS_BOOKED, STATUS_CANCELLED),
           (STATUS_CHECKED_IN, STATUS_CHECKED_OUT)}


@pytest.mark.parametrize("old,new", sorted(ALLOWED))
def test_allowed_moves(old, new):
    assert status_rules.can_change(old, new) is True
    status_rules.check_status_change(old, new)


@pytest.mark.parametrize("old", ALL)
@pytest.mark.parametrize("new", ALL)
def test_every_other_move_is_refused(old, new):
    if (old, new) in ALLOWED:
        return
    assert status_rules.can_change(old, new) is False
    with pytest.raises(BusinessRuleError):
        status_rules.check_status_change(old, new)
