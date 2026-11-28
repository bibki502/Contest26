import os
import sys

# Подключаем файлы сокомандников
import runner      # Катя (и Артём)
import llm_client  # Крис
import prompts     # Алёна
import submitter   # Артём

# ===== НАСТРОЙКИ =====
TASKS_DIR = "tasks"
ANSWERS_DIR = "answers"
DEFAULT_TL = 2.0        # лимит времени по умолчанию (в секундах)
MAX_ATTEMPTS = 3        # максимум попыток с LLM на одно устоявшее решение
# =====================

def find_task_files(task_id):
    """Ищет папку tasks/X (или tasks/task_X), условие statement.md (или task.txt) и решения."""
    folder = os.path.join(TASKS_DIR, str(task_id))
    if not os.path.isdir(folder):
        folder = os.path.join(TASKS_DIR, f"task_{task_id}")
    if not os.path.isdir(folder):
        raise FileNotFoundError(f"Папка не найдена: tasks/{task_id} или tasks/task_{task_id}")

    task_file = None
    for fname in ("statement.md", "task.txt"):
        candidate = os.path.join(folder, fname)
        if os.path.isfile(candidate):
            task_file = candidate
            break
    if not task_file:
        raise FileNotFoundError(f"В папке {folder} нет файла statement.md или task.txt")

    good_file = None
    bad_files = []

    for name in sorted(os.listdir(folder)):
        full_path = os.path.join(folder, name)
        if name in (f"{task_id}.py", f"{task_id}.cpp", f"{task_id}-correct.py", f"{task_id}-correct.cpp"):
            good_file = full_path
        elif name.startswith(f"{task_id}-") and name.endswith((".py", ".cpp")):
            bad_files.append(full_path)

    if not good_file:
        raise FileNotFoundError(f"Не найдено верное решение {task_id}-correct.py/.cpp")

    return task_file, good_file, bad_files

def save_answer(bad_file, test_text):
    """Сохраняет найденный контртест в answers/X-Y.in."""
    os.makedirs(ANSWERS_DIR, exist_ok=True)
    # Превращаем 'tasks/task_4/4-1.cpp' -> 'answers/4-1.in'
    base_name = os.path.splitext(os.path.basename(bad_file))[0]
    out_path = os.path.join(ANSWERS_DIR, f"{base_name}.in")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(test_text)
    return out_path


def get_base_tests(task_text, good_code, good_cmd, time_limit):
    """Фаза 1: один раз генерирует базовые тесты и отбраковывает кривые через верное решение."""
    error_text = ""
    raw_tests = []

    for attempt in range(1, 3):
        print(f"\n[Базовый генератор] Попытка {attempt}/2...")
        prompt = prompts.get_initial_prompt(task_text, good_code, time_limit, error_text)
        gen_code = llm_client.ask_llm(prompt)
        tests, error = runner.run_generator(gen_code)

        if not error:
            raw_tests = tests
            break
        print(f"Генератор упал: {error}")
        error_text = error

    # Прогоняем базовые тесты через верное решение ОДИН раз и запоминаем ответы
    valid_pairs = []
    for test_text in raw_tests:
        status, out = runner.run_solution(good_cmd, test_text, time_limit)
        if status == "OK":
            valid_pairs.append((test_text, out))

    print(f"Готово корректных базовых тестов: {len(valid_pairs)} из {len(raw_tests)}")
    return valid_pairs


def hack_one_solution(task_text, good_code, good_cmd, bad_file, bad_cmd, time_limit):
    """Фаза 2: точечный взлом одного решения, которое пережило базовые тесты."""
    bad_code = open(bad_file, encoding="utf-8").read()
    feedback = "На базовых случайных и крайних тестах ответы совпали. Найди конкретную ошибку в коде."

    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"  [Точечный взлом {os.path.basename(bad_file)}] Попытка {attempt}/{MAX_ATTEMPTS}...")
        prompt = prompts.get_feedback_prompt(task_text, good_code, bad_code, time_limit, feedback)
        gen_code = llm_client.ask_llm(prompt)
        tests, error = runner.run_generator(gen_code)

        if error:
            print(f"  Генератор упал: {error}")
            feedback = f"Твой прошлый генератор не запустился: {error}"
            continue

        valid_count = 0
        for test_text in tests:
            g_status, g_out = runner.run_solution(good_cmd, test_text, time_limit)
            if g_status != "OK":
                continue  # кривой тест: упало само верное решение

            valid_count += 1
            b_status, b_out = runner.run_solution(bad_cmd, test_text, time_limit)

            if b_status != "OK" or not runner.outputs_equal(g_out, b_out):
                out_path = save_answer(bad_file, test_text)
                reason = b_status if b_status != "OK" else "РАЗНЫЕ ОТВЕТЫ"
                print(f"  УСПЕХ ({reason})! Сохранено в {out_path}")
                return True

        if valid_count == 0:
            feedback = "Верное решение упало или превысило TL на ВСЕХ тестах. Проверь формат и ограничения."
        else:
            feedback = f"Проверено {valid_count} корректных тестов — ответы совпали. Ищи другую ошибку."
        print(f"  Не сработало: {feedback}")

    print(f"  Выход (неуспех): {os.path.basename(bad_file)} не взломано за {MAX_ATTEMPTS} попытки.")
    return False


def main():
    # Можно запустить как python agent.py 4 или просто python agent.py
    task_id = sys.argv[1] if len(sys.argv) > 1 else input("Введи номер задачи: ").strip()
    tl_input = input(f"Лимит времени в секундах (Enter = {DEFAULT_TL}): ").strip()
    time_limit = float(tl_input) if tl_input else DEFAULT_TL

    task_txt, good_file, bad_files = find_task_files(task_id)
    task_text = open(task_txt, encoding="utf-8").read()
    good_code = open(good_file, encoding="utf-8").read()

    print(f"Готовлю верное решение: {good_file}")
    good_cmd = runner.prepare_solution(good_file)

    # 1. Один общий генератор на всю задачу
    base_pairs = get_base_tests(task_text, good_code, good_cmd, time_limit)
    found_new = 0

    # 2. Перебираем все неверные решения этой задачи
    for bad_file in bad_files:
        name = os.path.basename(bad_file)
        out_name = os.path.splitext(name)[0] + ".in"
        if os.path.isfile(os.path.join(ANSWERS_DIR, out_name)):
            print(f"\n--> {name}: уже взломано ({out_name} есть), пропускаю.")
            continue

        print(f"\n--> Проверяю {name}...")
        try:
            bad_cmd = runner.prepare_solution(bad_file)
        except Exception as e:
            print(f"  Ошибка подготовки {name}: {e}")
            continue

        # Сначала проверяем на базовых тестах (0 токенов)
        hacked = False
        for test_text, g_out in base_pairs:
            b_status, b_out = runner.run_solution(bad_cmd, test_text, time_limit)
            if b_status != "OK" or not runner.outputs_equal(g_out, b_out):
                out_path = save_answer(bad_file, test_text)
                reason = b_status if b_status != "OK" else "РАЗНЫЕ ОТВЕТЫ"
                print(f"  УСПЕХ на базовых тестах ({reason})! Сохранено в {out_path}")
                hacked = True
                found_new += 1
                break

        # Если выжило — запускаем точечный цикл с LLM
        if not hacked:
            if hack_one_solution(task_text, good_code, good_cmd, bad_file, bad_cmd, time_limit):
                found_new += 1

    print(f"\nГотово! Найдено новых контртестов: {found_new}")
    if found_new > 0:
        ans = input("Отправить готовые тесты из папки answers на сервер? (y/n): ").strip().lower()
        if ans == "y":
            submitter.submit_answers(ANSWERS_DIR)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nАгент безопасно остановлен.")