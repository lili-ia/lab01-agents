# lab01-agents

Лабораторна робота № 1: агент-довідник з типів вікон потокової обробки подій у двох реалізаціях.

- `manual-agent/` - власний цикл Observe, Reason, Act, Evaluate без фреймворку;
- `adk-agent/` - той самий агент на Google ADK;
- `experiment/` - запити, повні відповіді трьох систем і оцінки;
- `docs/` - звіт, знімки екрана та журнали перевірок;
- `AGENT-CARD.md` - паспорт агента.

## Запуск

Потрібні [uv](https://docs.astral.sh/uv/) та Agents CLI (`uv tool install google-agents-cli`).
У кожному проєкті скопіюйте `.env.example` у `.env` і впишіть `GEMINI_API_KEY`.

```bash
cd manual-agent
uv run python main.py "Порівняй вікна tumbling і hopping"
uv run python main.py "Порівняй вікна tumbling і hopping" --mode oneshot
uv run python main.py "Чим відрізняються вікна hopping, sliding і session?" --max-steps 2
uv run python demo_failures.py max_steps
uv run pytest

cd ../adk-agent
agents-cli install
agents-cli playground
agents-cli run "Опиши тип вікна cumulate"
agents-cli lint
uv run pytest tests/unit tests/integration
LOCAL_MODEL=ollama_chat/qwen3.5:9b-q8_0 agents-cli run "Опиши тип вікна cumulate"
```

Експеримент: `uv run python experiment.py 3` у кожному з проєктів. Готові рядки повторно не виконуються.
