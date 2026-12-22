"""Експеримент: ADK-агент на запитах ../experiment/queries.json."""

import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from google.adk.agents.run_config import RunConfig  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

from app.agent import MODEL, app  # noqa: E402

ROOT = Path(__file__).parent.parent / "experiment"


def ask(goal: str) -> dict:
    runner = InMemoryRunner(app=app)
    session = runner.session_service.create_session_sync(app_name="app", user_id="exp")
    row: dict = {"answer": "", "llm_calls": 0, "tools": [], "results": [], "tokens": 0}
    started = time.perf_counter()
    for event in runner.run(
        user_id="exp",
        session_id=session.id,
        new_message=types.UserContent(goal),
        run_config=RunConfig(max_llm_calls=12),
    ):
        # Метадані використання має кожна подія-відповідь моделі.
        if event.usage_metadata:
            row["llm_calls"] += 1
            row["tokens"] += event.usage_metadata.total_token_count or 0
        if event.error_code:
            row["error"] = f"{event.error_code}: {event.error_message}"
        row["tools"] += [[c.name, c.args] for c in event.get_function_calls()]
        row["results"] += [r.response for r in event.get_function_responses()]
        if event.is_final_response() and event.content:
            row["answer"] += "".join(
                p.text or "" for p in event.content.parts or [] if not p.thought
            )
    row["seconds"] = round(time.perf_counter() - started, 2)
    return row


def main() -> None:
    """Дописує лише відсутні рядки, тож після збою запуск можна повторити."""
    repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    model = os.getenv("LOCAL_MODEL", MODEL)
    queries = json.loads((ROOT / "queries.json").read_text(encoding="utf-8"))
    output = ROOT / f"results_adk_{model.split('/')[-1].replace(':', '-')}.json"
    rows = json.loads(output.read_text(encoding="utf-8")) if output.exists() else []
    done = {(row["type"], row["run"]) for row in rows}
    for run in range(1, repeats + 1):
        for kind, goal in queries.items():
            if (kind, run) in done:
                continue
            meta = {"system": "adk", "model": model, "type": kind, "run": run}
            rows.append({**meta, **ask(goal)})
            output.write_text(
                json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(json.dumps(rows[-1], ensure_ascii=False))


if __name__ == "__main__":
    main()
