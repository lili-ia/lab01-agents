"""Середовище агента: типи вікон потокової обробки подій.

Джерела фактів (перевірено 21.12.2026):
- [F] Apache Flink, Windows:
  https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/operators/windows/
- [A] Azure Stream Analytics, Windowing functions:
  https://learn.microsoft.com/en-us/azure/stream-analytics/stream-analytics-window-functions
- [B] Apache Beam Programming Guide, розділ 8 Windowing:
  https://beam.apache.org/documentation/programming-guide/

tumbling [F, A, B]; hopping [A, F, B]; sliding [A, F]; session [F, B];
snapshot [A]; global [F, B]; розрахунок вікон події [F].
"""

NOT_FOUND = "NOT_FOUND"
INVALID_ARGUMENT = "INVALID_ARGUMENT"
MAX_WINDOWS = 50

WINDOWS: dict[str, str] = {
    "tumbling": (
        "Вікна фіксованого розміру, що не перекриваються; кожна подія належить "
        "рівно одному вікну. Параметр: розмір (size). У Beam називаються fixed."
    ),
    "hopping": (
        "Вікна фіксованого розміру, що починаються з фіксованим кроком (hop). "
        "Якщо крок менший за розмір, вікна перекриваються і подія може належати "
        "кільком вікнам; якщо крок дорівнює розміру, це tumbling. "
        "У Flink і Beam такі вікна називаються sliding."
    ),
    "sliding": (
        "В Azure Stream Analytics вікно фіксованої тривалості, що видає результат "
        "лише в моменти, коли вміст вікна змінюється; подія може належати кільком "
        "вікнам. У Flink і Beam назва sliding означає вікна з фіксованим кроком, "
        "тобто hopping."
    ),
    "session": (
        "Групує події за періодами активності; вікна не перекриваються і не мають "
        "фіксованих початку й кінця. Вікно закривається, коли протягом проміжку "
        "неактивності (gap) немає нових подій."
    ),
    "snapshot": (
        "Групує події з однаковою часовою міткою. В Azure Stream Analytics "
        "задається групуванням за System.Timestamp() без окремої віконної функції."
    ),
    "global": (
        "Одне спільне вікно для всіх подій з однаковим ключем, без природного "
        "кінця. У Flink типовий тригер ніколи не спрацьовує, тому для обчислення "
        "потрібен власний тригер."
    ),
}

ALIASES = {"fixed": "tumbling"}


def lookup_window_type(window_type: str) -> str:
    """Повертає перевірений опис одного типу вікна потокової обробки.

    Args:
        window_type: Назва типу вікна англійською, наприклад "tumbling".
            Доступні: tumbling, hopping, sliding, session, snapshot, global.

    Returns:
        Опис типу вікна або рядок, що починається з NOT_FOUND, якщо такого
        типу в середовищі немає.
    """
    key = "_".join(window_type.lower().replace("-", " ").replace("_", " ").split())
    key = key.removesuffix("_windows").removesuffix("_window")
    key = ALIASES.get(key, key)
    if key not in WINDOWS:
        return f"{NOT_FOUND}: '{window_type}'. Доступні: {', '.join(WINDOWS)}"
    return f"{key}: {WINDOWS[key]}"


def assign_windows(event_time: int, size: int, slide: int) -> str:
    """Обчислює, до яких вікон фіксованого розміру належить подія.

    Вікна вирівняні за нулем часу, початок входить у вікно, кінець не входить.
    Для tumbling передай slide, що дорівнює size.

    Args:
        event_time: Час події в секундах, ціле число від 0.
        size: Розмір вікна в секундах, більше 0.
        slide: Крок вікна в секундах, більше 0.

    Returns:
        Перелік вікон [початок, кінець) або рядок, що починається з
        INVALID_ARGUMENT, якщо значення недопустимі.
    """
    if event_time < 0 or size <= 0 or slide <= 0:
        return f"{INVALID_ARGUMENT}: потрібно event_time >= 0, size > 0, slide > 0"
    if size > slide * MAX_WINDOWS:
        return f"{INVALID_ARGUMENT}: подія належала б понад {MAX_WINDOWS} вікнам"
    last_start = event_time - event_time % slide
    starts = range(last_start, event_time - size, -slide)
    windows = [f"[{start}, {start + size})" for start in reversed(starts)]
    return f"Кількість вікон: {len(windows)}. {', '.join(windows)}".strip()
