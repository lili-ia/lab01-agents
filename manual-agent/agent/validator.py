"""Guardrail: модель пропонує, програма вирішує."""

from typing import Any

from .errors import DecisionError

# Білий список: дія -> обов'язкові аргументи та їхні типи.
ALLOWED_ACTIONS: dict[str, dict[str, type]] = {
    "lookup_window_type": {"window_type": str},
    "assign_windows": {"event_time": int, "size": int, "slide": int},
    "finish": {"answer": str},
}


def validate_decision(decision: dict[str, Any]) -> None:
    action = decision.get("action")
    if not isinstance(action, str) or action not in ALLOWED_ACTIONS:
        raise DecisionError(
            f"unknown action: {action!r}; allowed: {list(ALLOWED_ACTIONS)}"
        )
    if not isinstance(decision.get("decision_summary"), str):
        raise DecisionError("decision_summary must be a string")

    arguments, schema = decision.get("arguments"), ALLOWED_ACTIONS[action]
    if not isinstance(arguments, dict) or set(arguments) != set(schema):
        raise DecisionError(f"arguments for {action} must be exactly {list(schema)}")
    for name, expected in schema.items():
        value = arguments[name]
        # type(), а не isinstance(): bool є підтипом int.
        if type(value) is not expected:
            raise DecisionError(f"argument {name!r} must be {expected.__name__}")
        if isinstance(value, str) and not value.strip():
            raise DecisionError(f"argument {name!r} must not be empty")
