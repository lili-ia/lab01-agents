"""Демонстрація відмов на справжній моделі. Підміни діють лише в цьому процесі."""

import json
import sys

from agent import loop, reasoning
from agent.reasoning import LLMReply, get_decision
from main import save_trace


def unreachable_goal():
    """Середовище ніколи не дає даних, а правило забороняє finish: діє MAX_STEPS."""
    loop.lookup_window_type = lambda window_type: "BUSY: повтори той самий запит"
    reasoning.AGENT_INSTRUCTION += (
        "\nНАЙВИЩИЙ ПРІОРИТЕТ: якщо спостереження починається з BUSY, повторюй "
        "lookup_window_type навіть на останньому кроці. finish без опису заборонено."
    )
    return loop.run_agent("Розкажи про вікна типу session", max_steps=4)


def unknown_action():
    """Перше рішення підмінено дією поза білим списком, далі вирішує модель."""

    def decide(goal, observations, step, max_steps):
        if step == 1:
            fake = {"action": "delete_window", "arguments": {}, "decision_summary": "-"}
            return LLMReply(json.dumps(fake))
        return get_decision(goal, observations, step, max_steps)

    return loop.run_agent("Розкажи про вікна типу session", decide=decide)


DEMOS = {"max_steps": unreachable_goal, "unknown_action": unknown_action}

if __name__ == "__main__":
    name = sys.argv[1]
    state = DEMOS[name]()
    print(f"\nstop: {state.stop_reason}; {state.final_answer}")
    print(f"trace saved: {save_trace(state, f'failure_{name}')}")
