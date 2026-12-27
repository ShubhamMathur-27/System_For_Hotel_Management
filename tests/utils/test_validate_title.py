import pytest

from app.errors import ValidationError
from app.utils.validators import validate_title


@pytest.mark.parametrize("text, expected", [
    ("Grand Palace", "Grand Palace"), ("  T  Nagar   Inn ", "T Nagar Inn"),
    ("Hotel 51", "Hotel 51"), ("Bob's & Co.", "Bob's & Co."), ("Suite-2", "Suite-2")])
def test_good_titles(text, expected):
    assert validate_title(text, 2, 60) == expected


@pytest.mark.parametrize("text", ["", "   ", None, "A", "x" * 61, "-Palace", "Palace; DROP TABLE",
                                  "Hotel <b>", "Hotel\x00"])
def test_bad_titles(text):
    with pytest.raises(ValidationError, match="Name must be 2-60"):
        validate_title(text, 2, 60)
