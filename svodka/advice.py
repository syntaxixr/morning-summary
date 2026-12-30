"""Советы: просим модель, проверяем ответ, при ошибке берём готовый текст."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

PROMPT = Path(__file__).parent.parent / "prompts" / "advice.txt"
MAX_LEN = 200

FALLBACK = {
    "out": "Поставь рекламу на паузу и узнай, когда приедет поставка.",
    "stock": "Закажи поставку сегодня и не разгоняй рекламу, пока товар не приедет.",
    "ads": "Снизь ставки или отключи слабые кампании, потом сравни заказы.",
    "drop": "Проверь цену, свежие отзывы и позицию в поиске.",
}
MORE_ADS = re.compile(
    r"\b(увелич\w*|повыс\w*|подним\w*|усил\w*|добав\w*|разгон\w*)\s+(\w+\s+){0,2}(реклам|ставк|бюджет)", re.I)


def fallback(item):
    types = [s["type"] for s in item["signals"]]
    if "stock" in types and "ads" in types:
        return "Закажи поставку и сразу урежь рекламу: она дорогая, а товар заканчивается."
    return FALLBACK[types[0]]


def numbers(text):
    return {float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", text)}


def problem(text, item):
    """Почему совет нельзя показывать. None, если всё нормально."""
    if not isinstance(text, str) or not text.strip():
        return "нет совета"
    if len(text) > MAX_LEN:
        return "слишком длинно"
    known = numbers(" ".join([item["name"], item["sku"]] + [s["text"] for s in item["signals"]]))
    extra = numbers(text) - known
    if extra:
        return "чужие цифры: " + ", ".join(f"{n:g}" for n in sorted(extra))
    types = {s["type"] for s in item["signals"]}
    m = MORE_ADS.search(text)
    if m and types & {"out", "stock", "ads"} and not re.search(r"\bне\s+$", text[:m.start()], re.I):
        return "советует больше рекламы"
    return None


def ask(prompt, data):
    """LLM_URL: любой OpenAI-совместимый адрес. LLM_MODEL=claude-cli: локальный Claude Code."""
    model = os.environ["LLM_MODEL"]
    if model.startswith("claude-cli"):
        name = model.partition(":")[2] or "haiku"
        run = subprocess.run(
            [shutil.which("claude") or "claude", "-p", "--model", name, "--tools", "",
             "--setting-sources", "", "--strict-mcp-config", "--system-prompt", prompt],
            input=data, capture_output=True, text=True, encoding="utf-8", timeout=120,
            check=True, cwd=tempfile.gettempdir())
        return run.stdout
    body = {"model": model, "temperature": 0.2,
            "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": data}]}
    req = urllib.request.Request(
        os.environ["LLM_URL"].rstrip("/") + "/chat/completions", json.dumps(body).encode(),
        {"Content-Type": "application/json", "Authorization": f"Bearer {os.environ.get('LLM_KEY', '')}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def parse(answer):
    m = re.search(r"\{.*\}", answer, re.S)
    data = json.loads(m.group(0)) if m else None
    if not isinstance(data, dict):
        raise ValueError("модель вернула не JSON")
    return data


def add_advice(items, ask=ask):
    """Дописывает каждому товару advice. Возвращает журнал для runs/."""
    log = {"answer": None, "rejected": {}, "error": None}
    advice = {}
    if items and os.environ.get("LLM_MODEL"):
        facts = [{k: i[k] for k in ("sku", "name", "signals")} for i in items]
        try:
            log["answer"] = ask(PROMPT.read_text(encoding="utf-8"), json.dumps(facts, ensure_ascii=False))
            advice = parse(log["answer"])
        except Exception as e:  # сводка должна уйти, даже если модель лежит
            log["error"] = f"{type(e).__name__}: {e}"
    for item in items:
        text = advice.get(item["sku"])
        why = problem(text, item)
        if why and advice:
            log["rejected"][item["sku"]] = {"text": text, "why": why}
        item["advice"] = fallback(item) if why else text.strip()
        item["by"] = "шаблон" if why else "модель"
    return log
