"""Тести циклу без звернень до API: рішення моделі підміняє сценарій."""

import json

from agent import loop
from agent.errors import TransientLLMError
from agent.loop import run_agent
from agent.reasoning import LLMReply


def reply(action, **arguments):
    return LLMReply(
        json.dumps(
            {"action": action, "arguments": arguments, "decision_summary": "тест"}
        ),
        tokens=10,
    )


LOOKUP = reply("lookup_window_type", window_type="session")
FINISH = reply("finish", answer="готово")


def scripted(*replies):
    queue = iter(replies)
    return lambda goal, observations, step, max_steps: next(queue)


def test_lookup_then_finish():
    state = run_agent("мета", decide=scripted(LOOKUP, FINISH))
    assert (state.stop_reason, state.final_answer) == ("finish", "готово")
    assert (state.llm_calls, state.actions, state.tokens) == (2, 1, 20)
    assert state.observations[0].startswith("session:")


def test_stops_at_max_steps():
    state = run_agent("мета", decide=lambda *_: LOOKUP, max_steps=4)
    assert (state.stop_reason, state.step, state.llm_calls) == ("max_steps", 4, 4)


def test_unknown_action_becomes_observation():
    state = run_agent("мета", decide=scripted(reply("rm_rf"), FINISH))
    assert state.observations[0].startswith("ERROR: unknown action")
    assert (state.stop_reason, state.actions) == ("finish", 0)


def test_max_actions_blocks_execution(monkeypatch):
    monkeypatch.setattr(loop, "MAX_ACTIONS", 1)
    state = run_agent("мета", decide=scripted(LOOKUP, LOOKUP, FINISH))
    assert (state.stop_reason, state.actions) == ("finish", 1)
    assert state.observations[1].startswith("ERROR: action limit")


def test_api_failures_stop_at_max_llm_calls(monkeypatch):
    monkeypatch.setattr(loop, "RETRY_DELAY_S", 0)

    def broken(*_):
        raise TransientLLMError("HTTP 503")

    state = run_agent("мета", decide=broken)
    assert (state.stop_reason, state.step) == ("max_llm_calls", 1)
    assert state.llm_calls == loop.MAX_LLM_CALLS
