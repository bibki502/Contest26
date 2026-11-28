##   Катя (и Артём) -> файл **runner.py**

○   prepare_solution(file_path) — если .py, возвращает [sys.executable, file_path]; если .cpp, компилирует через g++ -O2 -std=c++17 и возвращает [путь_к_exe].

○   run_solution(cmd, test_text, time_limit) — запускает команду cmd с вводомtest_text и таймером time_limit. Возвращает кортеж (status, stdout), где status — одна из строк "OK", "CRASH" или "TL".

○   run_generator(gen_code) — сохраняет код в gen.py, запускает с таймером (например, 10 сек), парсит JSON-список строк из вывода. Возвращает (tests_list, None) при успехе или (None, "текст ошибки") при падении/таймауте.

○   outputs_equal(out1, out2) — сравнивает два ответа, игнорируя лишние пробелы и пустые строки (например, return out1.split() == out2.split()), возвращает True или False.

##   Крис -> файл llm_client.py
○   ask_llm(prompt) — отправляет prompt в API (Qwen/Qwen3-Coder-Next, ключ из os.environ["TEAM_API_KEY"], max_tokens=2048), записывает расход токенов из r.usage в файл (например, token_log.txt), вырезает чистый код из python ... и возвращает его одной строкой. (Можно добавить защиту с input("Нажми Enter...") на время первых тестов.)

##  Алёна -> файл prompts.py
○   get_initial_prompt(task_text, good_code, time_limit, error="") — возвращает строку-промпт для первого генератора (требование писать без комментариев, с функцией validate(t) внутри, вывести print(json.dumps(tests)); если передан непустой error, дописать в конец, что прошлый генератор упал с этой
ошибкой).
○   get_feedback_prompt(task_text, good_code, bad_code, time_limit, feedback) — возвращает строку-промпт для точечного взлома (передаёт условие, верное и неверное решения + текст feedback, просит найти конкретный баг и написать прицельный генератор в том же JSON-формате).

##   Артём -> файл submitter.py
○   submit_answers(answers_dir) — собирает все .in файлы из answers_dir в корень одного tests.zip (без вложенных папок), вызывает client.py submit tests.zip (с учётом паузы 30 секунд между отправками) и печатает статус посылки.