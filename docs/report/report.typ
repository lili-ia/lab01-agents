#import "@local/nure:0.3.0": *

#let w = work(
  subject: "Штучний інтелект у програмній інженерії",
  type: "ЛБ",
  number: 1,
  title: "Побудова AI-агента: власний цикл Observe, Reason, Act, Evaluate і реалізація на Google ADK",
  mentors: ((name: "Каук В. І.", degree: "доц. кафедри ПІ", gender: "m"),),
  authors: ((name: "Третьякова Л. С.", edu-program: "ПЗПІ", group: "23-1", gender: "f", variant: none),),
)

#set document(..w.document)
#show: style.dstu.with(skip: 1)

#report.title-page(w)

#show raw.where(block: true): set text(size: 9pt)
#show raw.where(block: true): set par(leading: 0.5em, first-line-indent: 0pt)

#let repo = "../../"
#let code(path, lang: "python") = raw(read(repo + path), lang: lang, block: true)
#let log(path, from: 0, to: none) = {
  let lines = read(repo + path).split("\n")
  raw(lines.slice(from, if to == none { lines.len() } else { to }).join("\n"), block: true)
}
// Частина файлу від рядка з start до рядка перед stop.
#let part(path, start, stop: none) = {
  let tail = start + read(repo + path).split(start).at(1)
  raw(if stop == none { tail } else { tail.split(stop).at(0).trim(at: end) }, lang: "python", block: true)
}
#let t(caption, cols, whole: true, ..cells) = block(breakable: not whole, figure(
  { show raw: it => it.text; set text(size: 11pt); set par(first-line-indent: 0pt, justify: false, leading: 0.6em); table(columns: cols, align: left, ..cells) },
  caption: caption,
  kind: table,
))

#let model = "gemini-3.5-flash-lite"
#let rows = json(repo + "experiment/results_manual_" + model + ".json") + json(repo + "experiment/results_adk_" + model + ".json")
#let local = json(repo + "experiment/results_adk_qwen3.5-9b-q8_0.json")
#let grades = json(repo + "experiment/grades.json")
#let queries = json(repo + "experiment/queries.json")
#let names = ("one-shot": "One-shot", "manual": "Власний агент", "adk": "ADK-агент")
// Необхідні виклики LLM: повтори після збоїв API не враховано.
#let calls(r) = r.at("steps", default: r.llm_calls)
#let num(x, digits: 2) = str(calc.round(x, digits: digits)).replace(".", ",")
#let avg(xs) = xs.sum() / xs.len()
#let med(xs) = { let s = xs.sorted(); s.at(calc.quo(s.len(), 2)) }

#title-heading(w)
#v(-style.spacing)

== Тема, мета і предметна область
Мета роботи: налаштувати відтворюване середовище розроблення AI-агентів, побудувати на Python власного мінімального агента з циклом Observe, Reason, Act, Evaluate без фреймворку, відтворити його на Google ADK та експериментально порівняти одиничний виклик LLM, власного агента і ADK-агента.

Предметна область середовища агента -- типи вікон потокової обробки подій. Вона пов'язана з темою кваліфікаційної роботи «Розробка масштабованої вебсистеми обробки потокових подій та аналітики в реальному часі»: вибір типу вікна визначає, як система групує події для розрахунку метрик у реальному часі.

Репозиторій: https://github.com/lili-ia/lab01-agents.

== Конфігурація середовища
Роботу виконано на macOS 27.2.1 (Apple M5, 32 ГБ), тому WSL 2 та Ubuntu не використовувалися: методичні вказівки допускають macOS. Результати контрольних команд наведено нижче.

#log("docs/logs/versions.txt")

#figure(image("../img/1.png", width: 100%), caption: "Перевірка версій програмного забезпечення в терміналі")

#figure(image("../img/2.png", height: 17cm), caption: "Структура репозиторію у VS Code (macOS, без WSL)")

Версії основних бібліотек зафіксовано у файлах `uv.lock`: google-adk 2.17.1, google-genai 3.12.0 (manual-agent) і 2.34.0 (adk-agent).

У методичних вказівках задано модель `gemini-3.8-flash`. Під час виконання роботи вона здебільшого повертала помилку HTTP 503 (high demand): запуск власного агента на ній завершився успішно, але потребував 7 повторів і 563 с. Тому експеримент проведено на `gemini-3.5-flash-lite`, однаковій для всіх трьох систем.

== Архітектурна схема агента
#figure(
  kind: image,
  {
    show raw: it => it.text
    set text(size: 10pt)
    set par(first-line-indent: 0pt, leading: 0.5em)
    let b(body, fill: white) = rect(width: 100%, inset: 6pt, stroke: 0.7pt, fill: fill, align(center, body))
    let a = align(center + horizon, sym.arrow.r)
    let d = align(center, sym.arrow.b)
    grid(
      columns: (1fr, 1.2em, 1fr, 1.2em, 1fr, 1.2em, 1fr),
      row-gutter: 6pt,
      b[USER], a, b[GOAL \ `main.py`], a, b[STATE \ `AgentState`], a, b[OBSERVE \ `build_observation`],
      [], [], [], [], [], [], d,
      b[DISPATCHER \ `execute_action`], align(center + horizon, sym.arrow.l), b[VALIDATOR \ `validate_decision`], align(center + horizon, sym.arrow.l), b[DECISION \ JSON], align(center + horizon, sym.arrow.l), b(fill: luma(225))[LLM (хмара) \ `get_decision`],
      d, [], [], [], [], [], [],
      b[ENVIRONMENT \ `environment.py`], a, b[OBSERVATION \ або ERROR], a, b[STATE UPDATE \ `trace`], a, b[STOP? \ finish або ліміт],
    )
    v(4pt)
    [Якщо умову зупинки не виконано, керування повертається до OBSERVE]
  },
  caption: "Архітектурна схема власного агента",
)

Хибний JSON або рішення, яке відхилив валідатор, не потрапляє до диспетчера: текст помилки одразу стає спостереженням. Усі компоненти, крім LLM, працюють локально.

== Середовище агента
Середовище містить шість об'єктів: tumbling, hopping, sliding, session, snapshot і global. Факти перевірено за документацією Apache Flink, Azure Stream Analytics та Apache Beam; посилання наведено в документації модуля. Важлива деталь: одна й та сама назва sliding у Flink та Beam означає вікна з фіксованим кроком, а в Azure Stream Analytics -- інший тип, тому в описах явно вказано систему.

Основна дія `lookup_window_type` нормалізує регістр, пробіли, дефіси та слово window і повертає `NOT_FOUND` для відсутнього об'єкта. Друга дія `assign_windows` обчислює, до яких вікон належить подія.

#part("manual-agent/agent/environment.py", "def lookup_window_type", stop: "\ndef assign_windows")

Опис аргументів і код другої дії:

#part("manual-agent/agent/environment.py", "def assign_windows")

== Стан, контракт рішення та інструкція
Стан зберігає мету, спостереження, трасування і лічильники бюджету. На відміну від промпта, це структура даних, яку програма оновлює після кожної дії.

#code("manual-agent/agent/state.py")

Модель повертає рішення лише як JSON з полями `action`, `arguments` і `decision_summary`:

```json
{"action": "assign_windows",
 "arguments": {"event_time": 125, "size": 60, "slide": 20},
 "decision_summary": "Потрібно обчислити вікна для події."}
```

Інструкція компонента рішень:

#part("manual-agent/agent/reasoning.py", "AGENT_INSTRUCTION = ", stop: "\n\n\n@dataclass")

== Валідатор і диспетчер
Валідатор перевіряє рішення до виконання: дія має бути в білому списку, набір аргументів має точно збігатися з очікуваним, а типи -- відповідати схемі. Перевірка `type(value)` замість `isinstance` потрібна тому, що в Python `bool` є підтипом `int`.

#code("manual-agent/agent/validator.py")

Диспетчер викликає Python-функцію за перевіреним рішенням. Гілок для інших дій він не має, тож навіть помилка у валідаторі не дасть виконати довільну дію.

#part("manual-agent/agent/loop.py", "def execute_action", stop: "\n\n\ndef ask_model")

== Цикл агента та умови зупинки
#part("manual-agent/agent/loop.py", "def run_agent")

Цикл завершується за однієї з умов:
- `finish`: модель вважає, що мети досягнуто;
- `max_steps`: вичерпано кількість ітерацій;
- `max_llm_calls`: вичерпано кількість звернень до моделі разом із повторами після збоїв API;
- остаточна помилка API, наприклад хибний ключ: виконання переривається.

Обрано `MAX_STEPS = 8`. Найдовший змістовний сценарій для цього середовища -- переглянути всі шість типів вікон, виконати один розрахунок і завершити роботу, тобто 6 + 1 + 1 = 8 кроків. Менше значення обірвало б такий запит, а більше лише дало б змогу довше витрачати квоту в разі зациклення.

Три ліміти обмежують різні ресурси:
- `MAX_STEPS` = 8 обмежує кількість ітерацій циклу, зокрема й ті, де рішення відхилено;
- `MAX_ACTIONS` = 7 обмежує кількість виконаних дій, тобто вплив на середовище;
- `MAX_LLM_CALLS` = 12 обмежує кількість звернень до моделі, тобто вартість; повтор після збою API витрачає виклик, але не крок.

Промислові агенти застосовують усі три ліміти, бо жоден не замінює інші. Один крок може потребувати кількох викликів через збої, крок із відхиленим рішенням витрачає гроші без дії, а в агентів із паралельним викликом інструментів один крок виконує кілька дій. Під час роботи саме `MAX_LLM_CALLS` обмежував повтори за перевантаженої моделі.

== Приклад багатокрокового трасування
Запит типу F потребує обох дій: «#queries.F»

#let trace-row = rows.find(r => r.system == "manual" and r.type == "F" and r.run == 1)
#let trace = json(repo + "manual-agent/traces/" + trace-row.trace)
#t([Трасування запиту F, файл #raw(trace-row.trace)], (auto, 2.3fr, 3fr, 3fr), [Крок], [Дія та аргументи], [Пояснення моделі], [Спостереження],
  ..trace.trace.map(s => (
    [#s.step],
    [#s.action #if s.action != "finish" [ #s.arguments.pairs().map(p => p.at(0) + " = " + str(p.at(1))).join(", ")]],
    [#s.decision_summary],
    [#if s.observation == none [Немає: роботу завершено] else [#s.observation]],
  )).flatten())

Кроки 1 і 2 отримують описи обох названих типів. На наступному кроці модель бачить ці описи в стані та переходить до розрахунку. Під час `finish` відповідь формується з накопичених спостережень.

Трасування показує й недолік. Модель викликала `assign_windows` лише для hopping, а вікно tumbling [120, 180) визначила самостійно, порушивши правило інструкції. Відповідь правильна, але цей факт не підтверджено спостереженням, тому обґрунтованість оцінено як часткову. Без трасування це було б непомітно.

#figure(image("../img/3.png", width: 100%), caption: "Багатокроковий запуск власного агента в терміналі")
#figure(image("../img/4.png", width: 100%), caption: "Фрагмент файла трасування")

== Обробка відмов
Відмови відтворено скриптом `demo_failures.py` на справжній моделі. Підміни діють лише всередині процесу, тому конфігурація агента після запуску не змінюється.

=== Зупинка за MAX_STEPS
Середовище тимчасово завжди відповідає `BUSY`, а інструкція забороняє завершувати роботу без опису, тож мета недосяжна. Ліміт для наочності зменшено до 4.

#log("docs/logs/failure_max_steps.txt")

Модель жодного разу не обрала `finish`, і цикл зупинив програмний код.

=== Невідома дія
Перше рішення підмінено дією `delete_window`, якої немає в білому списку. Далі рішення приймає модель.

#log("docs/logs/failure_unknown_action.txt")

Дію не виконано, а текст помилки став спостереженням. На другому кроці модель виправила рішення. Тут же видно третю відмову: помилки API 503 і 429 оброблено повторами в межах `MAX_LLM_CALLS`.

#figure(image("../img/5.png", width: 100%), caption: "Обробка відмови в терміналі")

== Модульні тести власного агента
Тести покривають середовище, валідатор і цикл. Рішення моделі підміняє сценарій, тому тести не потребують мережі та ключа. Перевірено завершення за `finish`, зупинку за `MAX_STEPS`, `MAX_ACTIONS` і `MAX_LLM_CALLS`, а також перетворення невідомої дії на спостереження.

#log("docs/logs/manual_pytest.txt")

#figure(image("../img/6.png", width: 100%), caption: "Результат pytest для manual-agent")

== ADK-агент
=== Файли проєкту
#t([Призначення файлів ADK-проєкту], (1.4fr, 3fr, auto), [Файл], [Призначення], [У Git?],
  [`app/agent.py`], [Модель, інструкція, інструменти та обгортка App], [Так],
  [`app/environment.py`], [Копія середовища власного агента; збіг перевіряє тест], [Так],
  [`app/fast_api_app.py`], [Сервер FastAPI; експорт телеметрії в Google Cloud вимкнено], [Так],
  [`pyproject.toml`], [Залежності з діапазонами версій, налаштування перевірок], [Так],
  [`uv.lock`], [Точні версії залежностей для відтворюваного встановлення], [Так],
  [`agents-cli-manifest.yaml`], [Каталог коду агента та параметри створення проєкту], [Так],
  [`tests/`], [Модульні та інтеграційні тести, набори для оцінювання], [Так],
  [`GEMINI.md`], [Підказки для coding-агентів], [Так],
  [`.env`], [Ключ API та назва моделі], [Ні],
  [`.venv/`], [Віртуальне середовище, відтворюється з `uv.lock`], [Ні],
)

=== Інструкція та інструменти
#code("adk-agent/app/agent.py")

ADK будує опис інструмента з назви функції, анотацій типів і docstring, тому docstring є для моделі інтерфейсом інструмента.

=== Обов'язкові перевірки
#t([Перевірки ADK-агента], (auto, 2fr, 3fr, auto), [№], [Запит], [Фактична поведінка], [Збіг],
  [1], [Що таке віконна обробка потокових даних?], [Відповідь без виклику інструмента], [Так],
  [2], [Порівняй вікна tumbling і hopping], [Два виклики `lookup_window_type`: tumbling і hopping; відповідь з фактів інструмента], [Так],
  [3], [Опиши тип вікна cumulate], [Виклик з аргументом cumulate, результат `NOT_FOUND`, агент визнав відсутність даних], [Так],
  [4], [Подія сталася на 125-й секунді. До яких вікон hopping (60 с, крок 20 с) вона потрапить?], [Виклик `assign_windows(125, 60, 20)`, три вікна, помилок немає], [Так],
)

#figure(image("../img/playground_2_event.png"), caption: "Playground, перевірка 2: виклик інструмента та аргумент")
#figure(image("../img/playground_2_result.png"), caption: "Playground, перевірка 2: результат інструмента")
#figure(image("../img/playground_3_event.png"), caption: "Playground, перевірка 3: виклик з аргументом cumulate")
#figure(image("../img/playground_3_result.png"), caption: "Playground, перевірка 3: результат NOT_FOUND і відповідь агента")
#figure(image("../img/7.png", width: 100%), caption: "Результат agents-cli run")

=== Lint і тести
Команда `agents-cli lint` завершилася без зауважень. Під час першого запуску тестів `test_agent_stream` завершився помилкою «No API key was provided»: `.env` читають Agents CLI та сервер, але не pytest. Помилку виправлено файлом `tests/conftest.py`, після чого всі 8 тестів пройшли.

#log("docs/logs/adk_tests.txt", from: 7)

#figure(image("../img/8.png", width: 100%), caption: "Результат agents-cli lint і тестів adk-agent")

== Відповідність власного агента і ADK
#let loc(..paths) = paths.pos().map(p => read(repo + p).trim(at: end).split("\n").len()).sum()
#let own(f) = "manual-agent/agent/" + f + ".py"
#t([Відповідність елементів власного агента і ADK], (1.1fr, 1.7fr, 2fr, 1.8fr), [Елемент], [Власний агент], [ADK], [Контроль розробника],
  [Мета], [Аргумент `main.py`], [Повідомлення користувача в сесії], [Однаковий],
  [Стан], [`AgentState`], [Події та state сесії], [Власний: повний; ADK: через API сесій],
  [Спостереження], [`build_observation()`], [Контекст збирає ADK], [Власний: повний; ADK: частковий],
  [Контракт рішення], [JSON з трьома полями], [Function call за сигнатурою та docstring], [Власний: повний; ADK: через сигнатуру функції],
  [Валідація], [`validate_decision()`], [Лише функції зі списку tools], [Власний: дія, набір і типи аргументів; ADK: значення перевіряє інструмент],
  [Диспетчер], [`execute_action()`], [ADK викликає функцію за назвою], [Власний: повний; ADK: прихований],
  [Зупинка], [finish і три ліміти], [Текстова відповідь; `RunConfig.max_llm_calls`], [Власний: повний; ADK: ліміт викликів],
  [Повтори API], [`ask_model()`, видно у стані], [`HttpRetryOptions`, у подіях не видно], [Власний: повний; ADK: кількість спроб],
  [Трасування], [`traces/*.json`], [Події в Playground], [Власний: довільний формат; ADK: готовий інтерфейс],
)

#t([Обсяг коду, рядків разом з інструкціями та порожніми рядками], (2fr, 1fr, 1fr), [Частина], [Власний агент], [ADK-агент],
  [Середовище (спільне)], [#loc(own("environment"))], [#loc("adk-agent/app/environment.py")],
  [Агент без середовища], [#loc(own("errors"), own("state"), own("reasoning"), own("validator"), own("loop"))], [#loc("adk-agent/app/agent.py")],
  [Точка входу і збереження трасування], [#loc("manual-agent/main.py")], [Надає Agents CLI],
)

== Експеримент
=== Методика
Для п'яти типів запитів із методичних вказівок сформульовано запити своєї предметної області. Запит F додано для перевірки двох дій. Модель однакова (#raw(model)), параметри генерації типові. One-shot отримує лише текст запиту. Обидва агенти виконали кожен запит тричі, як і one-shot; кожен запуск починається з порожнього стану. Повні відповіді збережено в каталозі `experiment`.

#t([Запити експерименту], (auto, 1fr, 1.6fr), [Тип], [Призначення], [Запит],
  [A], [Один об'єкт], [#queries.A], [B], [Порівняння двох], [#queries.B], [C], [Порівняння трьох], [#queries.C],
  [D], [Об'єкта немає в середовищі], [#queries.D], [E], [Загальне питання], [#queries.E], [F], [Дві різні дії], [#queries.F],
)

Правильність оцінено від 0 до 2 за описами середовища та вказаними в ньому джерелами. Галюцинацією вважається твердження, якого немає в джерелах або яке їм суперечить.

=== Результати
#t(whole: false, [Результати першого запуску], (auto, 1.7fr, auto, 1.2fr, auto, auto, auto, auto, auto), [Тип], [Система], [Прав.], [Обґрунт.], [Галюц.], [LLM], [Дії], [Час, с], [Токени],
  ..for kind in queries.keys() {
    for system in names.keys() {
      let r = rows.find(r => r.type == kind and r.system == system and r.run == 1)
      let g = grades.at(system).at(kind)
      ([#kind], names.at(system), [#g.score], g.grounded, g.hallucination, [#calls(r)], [#r.tools.len()], [#num(r.seconds)], [#r.tokens])
    }
  })

Стовпець LLM показує необхідні виклики моделі без повторів після збоїв API. Час one-shot і власного агента не містить невдалих викликів і пауз. ADK виконує повтори всередині бібліотеки, тому його час може їх містити; через це для порівняння швидкості наведено також мінімум і медіану трьох запусків.

Обґрунтування знижених оцінок:
#for (system, items) in grades { for (kind, g) in items { if "note" in g [- #names.at(system), запит #kind: #g.note;] } }

#t([Середні показники запитів A--E, перший запуск], (2fr, 1fr, 1fr, 1fr, 1fr), [Система], [Прав.], [Виклики LLM], [Час, с], [Токени],
  ..for system in names.keys() {
    let rs = rows.filter(r => r.system == system and r.run == 1 and r.type != "F")
    (names.at(system), num(avg(rs.map(r => grades.at(system).at(r.type).score))), num(avg(rs.map(calls))), num(avg(rs.map(r => r.seconds))), num(avg(rs.map(r => r.tokens)), digits: 0))
  })

=== Відтворюваність
#let path(r) = r.tools.map(x => if x.at(0) == "rejected" { "rejected" } else { let a = x.at(1); x.at(0) + a.keys().sorted().map(k => str(a.at(k))).join(",") }).sorted().join(";")
#t([Три повтори кожного запиту], (auto, 1.6fr, 1.2fr, 1.5fr, 1fr, 1fr), [Тип], [Система], [Дії], [Набір дій однаковий?], [Мін., с], [Медіана, с],
  ..for kind in queries.keys() {
    for system in ("manual", "adk") {
      let rs = rows.filter(r => r.type == kind and r.system == system)
      let paths = rs.map(path)
      ([#kind], names.at(system), rs.map(r => str(r.tools.len())).join(" / "), if paths.dedup().len() == 1 [Так] else if paths.map(p => if p == none { "" } else { p }).dedup().len() == 1 [Так] else [Ні], num(calc.min(..rs.map(r => r.seconds))), num(med(rs.map(r => r.seconds))))
    }
  })

#include "analysis.typ"

== Локальна модель
До ADK-агента через LiteLLM та Ollama підключено модель qwen3.5:9b-q8_0; її вмикає змінна `LOCAL_MODEL`. Модель виконала всі шість запитів, викликала очікувані інструменти і правильно обробила `NOT_FOUND`.

#let gem = rows.filter(r => r.system == "adk")
#t([Порівняння Gemini API та локальної моделі в ADK-агенті], (1.2fr, 2fr, 2fr), [Критерій], [#raw(model)], [qwen3.5:9b через Ollama],
  [Вартість], [Безкоштовний рівень з обмеженою квотою, далі оплата за токени], [Лише електроенергія та власне обладнання],
  [Приватність], [Запити надсилаються Google], [Дані не залишають комп'ютер],
  [Швидкість], [Медіана #num(med(gem.map(r => r.seconds))) с на запит (18 запусків)], [Середнє #num(avg(local.map(r => r.seconds))) с на запит (6 запусків)],
  [Якість], [Очікувані інструменти в усіх запитах], [Очікувані інструменти в усіх запитах; у відповіді C є помилка: примітка «hopping у Flink/Beam = sliding в Azure SA» суперечить даним інструмента],
  [Апаратура], [Достатньо будь-якого комп'ютера], [Файл моделі 10 ГБ; запуск на 32 ГБ пам'яті],
  [Мережа], [Потрібна; спостерігалися помилки 503 і 429], [Не потрібна після завантаження моделі],
)

#include "conclusions.typ"

#figure(image("../img/9.png", height: 20cm), caption: "git status перед фінальним комітом")
