import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from . import advice, rules, telegram

ROOT = Path(__file__).parent.parent


def load_env():
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.lstrip().startswith("#") and value.strip():
                os.environ.setdefault(key.strip(), value.strip())


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="svodka", description="Утренняя сводка по магазину")
    p.add_argument("csv", nargs="?", default=ROOT / "data" / "sales.csv")
    p.add_argument("--dry", action="store_true", help="показать сводку и не отправлять")
    args = p.parse_args()
    load_env()

    products, problems, date = rules.load(args.csv)
    items = rules.analyze(products)
    print(f"Прочитал {len(products)} товаров, с сигналами {len(items)}")
    log = advice.add_advice(items)
    if log["error"]:
        print("Модель не ответила, беру готовые советы:", log["error"])
    for sku, r in log["rejected"].items():
        print(f"Совет модели для {sku} отклонён ({r['why']}): {r['text']}")

    text = telegram.build(items, len(products), date, problems)
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    out = runs / f"{datetime.now():%Y-%m-%d_%H-%M-%S}.json"
    out.write_text(json.dumps({"date": date, "items": items, "problems": problems, "llm": log, "text": text},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + re.sub(r"</?b>", "", text) + "\n")
    if args.dry:
        return print("Не отправлял (--dry)")
    if not (os.environ.get("TELEGRAM_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID")):
        raise SystemExit("Заполни TELEGRAM_TOKEN и TELEGRAM_CHAT_ID в .env или запусти с --dry")
    telegram.send(text)
    print("Сводка ушла в Telegram")


main()
