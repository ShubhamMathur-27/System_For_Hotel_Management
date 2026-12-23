from app.models.user import User
from app.session import Session


def test_session_login_and_logout():
    session = Session()
    assert session.is_logged_in is False
    session.log_in(User(1, "ravi_k", "GUEST", True, 1))
    assert session.is_logged_in is True
    assert session.user.username == "ravi_k"
    session.log_out()
    assert session.user is None
    assert session.is_logged_in is False
