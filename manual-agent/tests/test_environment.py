import pytest

from agent.environment import WINDOWS, assign_windows, lookup_window_type


@pytest.mark.parametrize("name", ["tumbling", "  Tumbling Window ", "TUMBLING-windows"])
def test_lookup_normalizes_existing(name):
    assert lookup_window_type(name) == f"tumbling: {WINDOWS['tumbling']}"


@pytest.mark.parametrize("name", ["quantum", ""])
def test_lookup_missing(name):
    assert lookup_window_type(name).startswith("NOT_FOUND")


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ((125, 60, 60), "Кількість вікон: 1. [120, 180)"),
        ((125, 60, 20), "Кількість вікон: 3. [80, 140), [100, 160), [120, 180)"),
        ((120, 60, 60), "Кількість вікон: 1. [120, 180)"),
        ((15, 5, 10), "Кількість вікон: 0."),
    ],
)
def test_assign_windows(args, expected):
    assert assign_windows(*args) == expected


@pytest.mark.parametrize("args", [(-1, 60, 60), (1, 0, 1), (1, 1, 0), (1, 10**9, 1)])
def test_assign_windows_rejects_bad_values(args):
    assert assign_windows(*args).startswith("INVALID_ARGUMENT")
