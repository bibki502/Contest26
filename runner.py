import json
import os
import re
import subprocess
import sys


def compile_cpp(source: str, binary: str, flags: str = "-O2 -std=c++17 -include cstdint") -> tuple[bool, str]:
    """Компилирует .cpp файл один раз."""
    cmd = ["g++", *flags.split(), "-o", binary, source]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        if proc.returncode != 0:
            return False, proc.stderr
        return True, ""
    except subprocess.TimeoutExpired:
        return False, "Compilation timeout"
    except FileNotFoundError:
        return False, "g++ not found"


def prepare_solution(file_path: str) -> list[str]:
    """Готовит команду запуска: для .py сразу, для .cpp сначала компилирует."""
    if file_path.endswith(".py"):
        return [sys.executable, file_path]

    if file_path.endswith(".cpp"):
        exe_path = os.path.abspath(file_path + ".exe")
        ok, err = compile_cpp(file_path, exe_path)
        if not ok:
            raise RuntimeError(f"Ошибка компиляции {file_path}:\n{err}")
        return [exe_path]

    raise RuntimeError(f"Неподдерживаемый формат файла: {file_path}")


def run_solution(cmd: list[str], test_text: str, time_limit: float = 2.0) -> tuple[str, str]:
    """Запускает решение (.py или .exe) на одном тесте с таймером."""
    try:
        proc = subprocess.run(
            cmd,
            input=test_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=time_limit,
        )
        if proc.returncode != 0:
            return "CRASH", ""
        return "OK", proc.stdout
    except subprocess.TimeoutExpired:
        return "TL", ""


def run_generator(gen_code: str, timeout: float = 15.0) -> tuple[list[str] | None, str | None]:
    """Сохраняет и запускает gen.py, возвращает (список_тестов, None) или (None, ошибка)."""
    with open("gen.py", "w", encoding="utf-8", newline="\n") as f:
        f.write(gen_code)

    try:
        proc = subprocess.run(
            [sys.executable, "gen.py"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None, f"Генератор работал дольше {timeout} секунд (таймаут)."

    if proc.returncode != 0:
        return None, f"Генератор упал с ошибкой:\n{proc.stderr[-500:]}"

    try:
        tests = json.loads(proc.stdout)
        if not isinstance(tests, list) or len(tests) == 0:
            return None, "Генератор вернул пустой список тестов."
        return [str(t) for t in tests], None
    except json.JSONDecodeError:
        return None, "Генератор не вывел корректный JSON-список через print(json.dumps(tests))."


def normalize(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip())


def check_output(output: str, correct_output: str) -> bool:
    return normalize(output) == normalize(correct_output)


def outputs_equal(out1: str, out2: str) -> bool:
    return check_output(out1, out2)