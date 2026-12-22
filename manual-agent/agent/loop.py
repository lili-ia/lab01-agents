"""Оркестрація: цикл Observe -> Reason -> Validate -> Act -> Update -> Evaluate."""

import time
from collections.abc import Callable
from typing import Any

from .environment import assign_windows, lookup_window_type
from .errors import DecisionError, TransientLLMError
from .reasoning import LLMReply, get_decision, parse_decision
from .state import AgentState
from .validator import validate_decision

# Найдовший змістовний сценарій: 6 типів вікон + 1 розрахунок + finish = 8 кроків.
MAX_STEPS = 8
MAX_ACTIONS = 7
# Запас над MAX_STEPS витрачають лише повтори після тимчасових збоїв API.
MAX_LLM_CALLS = 12
RETRY_DELAY_S = 15

# Функцію рішень передають параметром: у тестах її замінює сценарій без LLM.
DecideFn = Callable[[str, list[str], int, int], LLMReply]


def execute_action(decision: dict[str, Any], state: AgentState) -> str | None:
    """Диспетчер: перетворює перевірене рішення на виклик Python-функції."""
    action, args = decision["action"], decision["arguments"]
    if action == "finish":
        state.final_answer = args["answer"]
        state.stop_reason = "finish"
        return None
    if state.actions >= MAX_ACTIONS:
        raise DecisionError("action limit reached; only finish is allowed")
    state.actions += 1
    if action == "lookup_window_type":
        return lookup_window_type(args["window_type"])
    if action == "assign_windows":
        return assign_windows(args["event_time"], args["size"], args["slide"])
    raise DecisionError(f"no handler for action {action!r}")


def ask_model(state: AgentState, decide: DecideFn, max_steps: int) -> LLMReply | None:
    """OBSERVE + REASON з повторами після збоїв; None, якщо бюджет викликів вичерпано."""
    while state.llm_calls < MAX_LLM_CALLS:
        state.llm_calls += 1
        started = time.perf_counter()
        try:
            reply = decide(state.goal, state.observations, state.step, max_steps)
        except TransientLLMError as exc:
            print(f"  API: {str(exc)[:200]}")
            if state.llm_calls < MAX_LLM_CALLS:
                time.sleep(RETRY_DELAY_S)
            state.lost_seconds += time.perf_counter() - started
            continue
        state.tokens += reply.tokens
        return reply
    return None


def print_step(record: dict[str, Any]) -> None:
    print(f"\nSTEP {record['step']}")
    print(f"  ACTION:      {record['action']} {record['arguments'] or ''}")
    if record["decision_summary"]:
        print(f"  DECISION:    {record['decision_summary']}")
    if record["observation"] is not None:
        print(f"  OBSERVATION: {record['observation']}")


def stop(state: AgentState, reason: str, limit: int) -> None:
    state.stop_reason = reason
    state.final_answer = f"Агент зупинився без відповіді: {reason} = {limit}."


def run_agent(
    goal: str, decide: DecideFn = get_decision, max_steps: int = MAX_STEPS
) -> AgentState:
    state = AgentState(goal=goal)
    while state.stop_reason is None:
        # EVALUATE: ліміт перевіряють до нового виклику LLM.
        if state.step >= max_steps:
            stop(state, "max_steps", max_steps)
            break
        state.step += 1
        started = time.perf_counter()
        reply = ask_model(state, decide, max_steps)
        if reply is None:
            stop(state, "max_llm_calls", MAX_LLM_CALLS)
            break

        record: dict[str, Any] = {"step": state.step}
        try:
            decision = parse_decision(reply.text)
            validate_decision(decision)
            observation = execute_action(decision, state)
            record.update(decision)
        except DecisionError as exc:
            # Помилка стає спостереженням, і модель отримує шанс виправитися.
            observation = f"ERROR: {exc}"
            record.update(
                action="rejected",
                arguments=None,
                decision_summary="",
                rejected=reply.text,
            )
        record["observation"] = observation
        record["seconds"] = round(time.perf_counter() - started, 2)
        state.trace.append(record)
        if observation is not None:
            state.observations.append(observation)
        print_step(record)
    return state
