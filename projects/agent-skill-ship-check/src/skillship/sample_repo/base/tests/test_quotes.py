"""The habit every quote follows: a negative input raises ValueError."""

import pytest


def refuses_negative(function, *args):
    with pytest.raises(ValueError):
        function(*args)
