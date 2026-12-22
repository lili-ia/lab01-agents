from pathlib import Path

from app.agent import root_agent
from app.environment import assign_windows, lookup_window_type

ROOT = Path(__file__).parents[3]


def test_lookup() -> None:
    assert lookup_window_type(" Session Window ").startswith("session:")
    assert lookup_window_type("cumulate").startswith("NOT_FOUND")


def test_assign_windows() -> None:
    assert assign_windows(125, 60, 60) == "Кількість вікон: 1. [120, 180)"


def test_agent_exposes_only_our_tools() -> None:
    assert root_agent.tools == [lookup_window_type, assign_windows]


def test_environment_matches_manual_agent() -> None:
    """Обидва агенти мають працювати з тим самим середовищем."""
    copy = ROOT / "adk-agent/app/environment.py"
    original = ROOT / "manual-agent/agent/environment.py"
    assert copy.read_text("utf-8") == original.read_text("utf-8")
