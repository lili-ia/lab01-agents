"""Експеримент: one-shot і власний агент на запитах ../experiment/queries.json."""

import json
import sys
import time
from pathlib import Path

from agent.errors import TransientLLMError
from agent.loop import RETRY_DELAY_S, run_agent
from agent.reasoning import MODEL
from baseline import one_shot_answer
from main import save_trace

ROOT = Path(__file__).parent.parent / "experiment"


def one_shot(goal: str) -> dict:
    for _ in range(5):
        started = time.perf_counter()
        try:
            reply = one_shot_answer(goal)
        except TransientLLMError as exc:
            print(f"API: {str(exc)[:200]}")
            time.sleep(RETRY_DELAY_S)
            continue
        return {
            "answer": reply.text,
            "llm_calls": 1,
            "tools": [],
            "tokens": reply.tokens,
            "seconds": round(time.perf_counter() - started, 2),
        }
    raise SystemExit("API недоступний")


def manual(goal: str) -> dict:
    started = time.perf_counter()
    state = run_agent(goal)
    seconds = round(time.perf_counter() - started, 2)
    return {
        "answer": state.final_answer,
        "llm_calls": state.llm_calls,
        "steps": state.step,
        "tools": [
            [r["action"], r["arguments"]]
            for r in state.trace
            if r["action"] != "finish"
        ],
        "tokens": state.tokens,
        "seconds": round(seconds - state.lost_seconds, 2),
        "failed_calls": state.llm_calls - state.step,
        "stop_reason": state.stop_reason,
        "trace": save_trace(state, "exp").name,
    }


def main() -> None:
    """Дописує лише відсутні рядки, тож після збою запуск можна повторити."""
    repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    queries = json.loads((ROOT / "queries.json").read_text(encoding="utf-8"))
    output = ROOT / f"results_manual_{MODEL}.json"
    rows = json.loads(output.read_text(encoding="utf-8")) if output.exists() else []
    done = {(row["system"], row["type"], row["run"]) for row in rows}
    systems = {"one-shot": one_shot, "manual": manual}
    for run in range(1, repeats + 1):
        for kind, goal in queries.items():
            for system, ask in systems.items():
                if (system, kind, run) in done:
                    continue
                result = ask(goal)
                if result.get("stop_reason") == "max_llm_calls":
                    raise SystemExit("API недоступний, запустіть повторно пізніше")
                meta = {"system": system, "model": MODEL, "type": kind, "run": run}
                rows.append({**meta, **result})
                output.write_text(
                    json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
                )


if __name__ == "__main__":
    main()
