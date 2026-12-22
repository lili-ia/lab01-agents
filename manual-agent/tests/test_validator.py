import pytest

from agent.errors import DecisionError
from agent.reasoning import parse_decision
from agent.validator import validate_decision


def decision(action, **arguments):
    return {"action": action, "arguments": arguments, "decision_summary": "тест"}


@pytest.mark.parametrize(
    "good",
    [
        decision("lookup_window_type", window_type="session"),
        decision("assign_windows", event_time=125, size=60, slide=20),
        decision("finish", answer="готово"),
    ],
)
def test_valid(good):
    validate_decision(good)


@pytest.mark.parametrize(
    "bad",
    [
        decision("delete_files"),
        decision("lookup_window_type"),
        decision("lookup_window_type", window_type=42),
        decision("lookup_window_type", window_type=" "),
        decision("lookup_window_type", window_type="session", extra=1),
        decision("assign_windows", event_time=True, size=60, slide=60),
        {"action": "finish", "decision_summary": ""},
        {"action": ["finish"], "arguments": {}, "decision_summary": ""},
    ],
)
def test_invalid(bad):
    with pytest.raises(DecisionError):
        validate_decision(bad)


@pytest.mark.parametrize("text", [None, "", "Мабуть, session", "[]"])
def test_unparsable(text):
    with pytest.raises(DecisionError):
        parse_decision(text)
