import json
import os
import re
import subprocess
import sys
import time
import zipfile

CLIENT_SCRIPT = "client.py"
ZIP_NAME = "tests.zip"
COOLDOWN_SEC = 31  # пауза 30 сек между посылками + 1 сек запаса

_last_submit_time = 0.0


def _get_env():
    """Берёт ключ команды из HACK_TOKEN (или автоматически подхватывает TEAM_API_KEY)."""
    env = os.environ.copy()
    if not env.get("HACK_TOKEN") and env.get("TEAM_API_KEY"):
        env["HACK_TOKEN"] = env["TEAM_API_KEY"]

    if not env.get("HACK_TOKEN"):
        print("ОШИБКА: не найден ключ команды HACK_TOKEN (или TEAM_API_KEY).")
        print('Задай в терминале: export HACK_TOKEN="твой_ключ" (Bash) или $env:HACK_TOKEN="твой_ключ" (PowerShell)')
        return None
    return env


def _run_client(args, env):
    """Запускает client.py с нужной командой и возвращает (код, вывод, ошибку)."""
    res = subprocess.run(
        [sys.executable, CLIENT_SCRIPT, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    return res.returncode, res.stdout.strip(), res.stderr.strip()


def _extract_sub_id(stdout):
    """Достаёт ID посылки из JSON-ответа client.py."""
    try:
        data = json.loads(stdout)
        if isinstance(data, dict):
            for key in ("submission_id", "sub_id", "id"):
                if data.get(key):
                    return str(data[key])
    except json.JSONDecodeError:
        pass

    match = re.search(r"sub_[A-Za-z0-9_-]+", stdout)
    return match.group(0) if match else None


def pack_zip(answers_dir, zip_path=ZIP_NAME):
    """Собирает все .in файлы из answers_dir в корень ZIP-архива (без папок)."""
    if not os.path.isdir(answers_dir):
        return []

    in_files = sorted(f for f in os.listdir(answers_dir) if f.endswith(".in"))
    if not in_files:
        return []

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in in_files:
            full_path = os.path.join(answers_dir, name)
            # arcname=name кладёт файл строго в корень архива, без папки answers/
            zf.write(full_path, arcname=name)

    return in_files


def submit_answers(answers_dir="answers"):
    """Пакует контртесты из answers_dir, отправляет через client.py и проверяет статус."""
    global _last_submit_time

    if not os.path.isfile(CLIENT_SCRIPT):
        print(f"ОШИБКА: не найден файл {CLIENT_SCRIPT} в корне репозитория.")
        return False

    env = _get_env()
    if env is None:
        return False

    packed = pack_zip(answers_dir, ZIP_NAME)
    if not packed:
        print(f"В папке '{answers_dir}' нет файлов .in для отправки.")
        return False

    print(f"Упаковано в {ZIP_NAME} ({len(packed)} шт.): {', '.join(packed)}")

    # Выдерживаем паузу 30 секунд, если недавно уже была отправка
    elapsed = time.time() - _last_submit_time
    if _last_submit_time > 0 and elapsed < COOLDOWN_SEC:
        wait = int(COOLDOWN_SEC - elapsed) + 1
        print(f"Жду {wait} сек (пауза между посылками на сервере)...")
        time.sleep(wait)

    print(f"Отправляю {ZIP_NAME} на сервер...")
    code, out, err = _run_client(["submit", ZIP_NAME], env)
    _last_submit_time = time.time()

    if code != 0:
        print(f"Ошибка отправки:\n{err or out}")
        return False

    print(f"Ответ сервера:\n{out}")

    # Проверяем статус посылки по полученному ID
    sub_id = _extract_sub_id(out)
    if sub_id:
        for _ in range(5):
            time.sleep(3)
            st_code, st_out, st_err = _run_client(["status", sub_id], env)
            if st_code != 0:
                print(f"Не удалось проверить статус {sub_id}:\n{st_err or st_out}")
                break
            print(f"\nСтатус посылки {sub_id}:\n{st_out}")
            lower = st_out.lower()
            if not any(w in lower for w in ("pending", "queued", "running", "processing")):
                break
    else:
        print("ID посылки не распознан автоматически — проверь статус вручную в кабинете.")

    # Выводим общий прогресс команды
    p_code, p_out, _ = _run_client(["progress"], env)
    if p_code == 0 and p_out:
        print(f"\nОбщий прогресс команды:\n{p_out}")

    return True


if __name__ == "__main__":
    try:
        folder = sys.argv[1] if len(sys.argv) > 1 else "answers"
        submit_answers(folder)
    except KeyboardInterrupt:
        print("\nОтправка остановлена пользователем.")