import json
import os
import urllib.error
import urllib.request
from html import escape

TOP = 5  # больше пяти пунктов утром никто не прочитает


def money(n):
    return f"{n:,.0f}".replace(",", " ")


def build(items, total, date, problems):
    day = ".".join(reversed(date.split("-")[1:]))
    if items:
        lines = [f"<b>Сводка за {day}</b>", f"Внимания требуют {len(items)} из {total} товаров"]
    else:
        lines = [f"<b>Сводка за {day}</b>", f"Проверил {total} товаров, всё в норме"]
    for n, i in enumerate(items[:TOP], 1):
        lines += ["", f"<b>{n}. {escape(i['name'])}</b> ({escape(i['sku'])}), на кону ~{money(i['money'])} ₽/день",
                  "Что не так: " + escape("; ".join(s["text"] for s in i["signals"])),
                  "Что сделать: " + escape(i["advice"])]
    if len(items) > TOP:
        rest = "; ".join(f"{i['name']} ({', '.join(s['text'] for s in i['signals'])})" for i in items[TOP:])
        lines += ["", "Менее срочно: " + escape(rest)]
    if problems:
        lines += ["", "Проверь таблицу: " + escape("; ".join(problems[:5]))]
    return "\n".join(lines)


def send(text):
    api = os.environ.get("TELEGRAM_API", "https://api.telegram.org")
    url = f"{api}/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    body = {"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text, "parse_mode": "HTML"}
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Telegram не принял сводку: {e.read().decode('utf-8', 'replace')}")
    except urllib.error.URLError as e:
        raise SystemExit(f"Нет связи с Telegram: {e.reason}")
