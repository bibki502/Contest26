import os
import re
import time
from datetime import datetime

from openai import OpenAI

MODEL = "Qwen/Qwen3-Coder-Next"
TOKEN_LOG = "token_log.txt"
CONFIRM = os.environ.get("LLM_CONFIRM") == "1"

API_KEY = os.environ.get("TEAM_API_KEY")
if not API_KEY:
    raise SystemExit("Задайте переменную окружения TEAM_API_KEY (ключ команды)")

client = OpenAI(
    base_url="https://hack-contest.hse-hack-club.ru/v1",
    api_key=API_KEY,
)

def extract_code(text):
    blocks = re.findall(r"```[^\n]*\n(.*?)```", text, re.S)
    if blocks:
        return max(blocks, key=len).strip() + "\n"
    m=re.search(r"```[^\n]*\n(.*)", text, re.S)
    if m:
        return m.group(1).strip() + "\n"
    return text.strip() + "\n"

def ask_llm(prompt, max_tokens=4096):
    if CONFIRM:
        input("Сейчас уйдёт запрос к модели. Нажми Enter...")

    last_err = None
    for attempt in range(1, 4):
        try:
            r = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens,
            )
            break
        except Exception as e:
            last_err = e
            print(f"[llm] ошибка (попытка {attempt}/3): {e}")
            time.sleep(2 * attempt)
    else:
        raise RuntimeError(f"LLM недоступна: {last_err}")

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    u = r.usage
    with open(TOKEN_LOG, "a", encoding="utf-8") as f:
        if u:
            f.write(f"{now} prompt={u.prompt_tokens} "
                    f"completion={u.completion_tokens} total={u.total_tokens}\n")
        if r.choices[0].finish_reason == "length":
            f.write(f"{now} ВНИМАНИЕ: ответ обрезан (max_tokens={max_tokens})\n")

    return extract_code(r.choices[0].message.content or "")