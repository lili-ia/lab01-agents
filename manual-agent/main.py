import argparse
import json
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from agent.loop import MAX_STEPS, run_agent
from agent.state import AgentState
from baseline import one_shot_answer

TRACES = Path(__file__).parent / "traces"


def save_trace(state: AgentState, name: str = "trace") -> Path:
    TRACES.mkdir(exist_ok=True)
    path = TRACES / f"{name}_{datetime.now():%Y%m%d_%H%M%S_%f}.json"
    path.write_text(
        json.dumps(asdict(state), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Агент-довідник з типів вікон (ЛР 1)")
    parser.add_argument("goal", help="мета агента в лапках")
    parser.add_argument("--mode", choices=["agent", "oneshot"], default="agent")
    parser.add_argument("--max-steps", type=int, default=MAX_STEPS)
    args = parser.parse_args()

    started = time.perf_counter()
    if args.mode == "oneshot":
        reply = one_shot_answer(args.goal)
        print(reply.text)
        print(
            f"\n[one-shot] LLM calls: 1, tokens: {reply.tokens}, "
            f"time: {time.perf_counter() - started:.2f} s"
        )
        return

    state = run_agent(args.goal, max_steps=args.max_steps)
    print(f"\nFINAL ANSWER:\n{state.final_answer}")
    print(
        f"\n[agent] steps: {state.step}, LLM calls: {state.llm_calls}, "
        f"actions: {state.actions}, tokens: {state.tokens}, "
        f"stop: {state.stop_reason}, time: {time.perf_counter() - started:.2f} s"
    )
    print(f"trace saved: {save_trace(state)}")


if __name__ == "__main__":
    main()
