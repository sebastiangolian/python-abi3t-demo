import pytest

from abi3t_demo import add


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        (0, 0, 0),
        (1, 2, 3),
        (-4, 9, 5),
        (-7, -8, -15),
        (2**63 - 1, 0, 2**63 - 1),
        (-(2**63), 0, -(2**63)),
    ],
)
def test_add_valid_integers(left, right, expected):
    assert add(left, right) == expected


@pytest.mark.parametrize(
    ("left", "right"),
    [
        (2**63 - 1, 1),
        (-(2**63), -1),
    ],
)
def test_add_overflow_raises(left, right):
    with pytest.raises(OverflowError, match="does not fit"):
        add(left, right)


@pytest.mark.parametrize("args", [(1,), (1, 2, 3), (), ("1", 2), (1.5, 2)])
def test_add_rejects_invalid_arguments(args):
    with pytest.raises(TypeError):
        add(*args)


def test_add_rejects_integer_outside_long_long_range():
    with pytest.raises(OverflowError):
        add(2**63, 0)
