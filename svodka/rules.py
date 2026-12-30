"""Разбор таблицы. Все цифры в сводке считаются здесь, модель их не трогает."""
import csv
from collections import defaultdict

AD_SHARE_MAX = 0.15     # реклама больше 15% выручки
STOCK_DAYS_MIN = 7      # остатка меньше чем на 7 дней продаж
DROP_MIN = 0.30         # заказов на 30% меньше, чем в прошлые дни
DROP_MIN_ORDERS = 10    # на мелких продажах падение 3 -> 1 это шум

COLUMNS = ["date", "sku", "name", "orders", "revenue", "ads", "stock"]


def load(path):
    """Возвращает {sku: [строки по дням]} и список проблем в данных."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit(f"В таблице нет колонок: {', '.join(missing)}")
        raw = list(reader)

    products, problems, seen = defaultdict(list), [], set()
    for n, row in enumerate(raw, start=2):
        try:
            for c in ("orders", "revenue", "ads", "stock"):
                row[c] = float(row[c])
                if not 0 <= row[c] < float("inf"):
                    raise ValueError
        except (TypeError, ValueError):
            problems.append(f"строка {n} ({row['sku']}): не число или минус")
            continue
        if (row["date"], row["sku"]) in seen:
            problems.append(f"строка {n} ({row['sku']}): повтор за {row['date']}")
            continue
        seen.add((row["date"], row["sku"]))
        products[row["sku"]].append(row)

    if not products:
        raise SystemExit("В таблице нет ни одной нормальной строки")
    last = max(r["date"] for days in products.values() for r in days)
    for sku in list(products):
        products[sku].sort(key=lambda r: r["date"])
        if products[sku][-1]["date"] != last:
            problems.append(f"{sku}: нет данных за {last}, не разбирал")
            del products[sku]
    return dict(products), problems, last


def check(days):
    """Сигналы по одному товару. money: сколько рублей в день примерно на кону."""
    today, before = days[-1], days[:-1]
    revenue = sum(d["revenue"] for d in days)
    ads = sum(d["ads"] for d in days)
    # Дни с нулевым остатком и нулём заказов занижают спрос, поэтому их не берём
    selling = [d for d in days if d["orders"] or d["stock"]]
    per_day = sum(d["orders"] for d in selling) / len(selling) if selling else 0
    rev_day = sum(d["revenue"] for d in selling) / len(selling) if selling else 0
    found = []

    if today["stock"] == 0:
        text = "товар закончился"
        if today["ads"]:
            text += f", а реклама идёт: {today['ads']:.0f} ₽ за день"
        found.append(("out", text, rev_day))
    elif per_day and today["stock"] / per_day < STOCK_DAYS_MIN:
        left = today["stock"] / per_day
        found.append(("stock", f"остаток {today['stock']:.0f} шт., это {round(left, 1):g} дн. продаж", rev_day))

    if ads and not revenue:
        found.append(("ads", f"реклама {ads:.0f} ₽ за {len(days)} дн., заказов нет", ads / len(days)))
    elif revenue and ads / revenue > AD_SHARE_MAX:
        over = (ads - revenue * AD_SHARE_MAX) / len(days)
        found.append(("ads", f"реклама {ads / revenue:.0%} выручки при норме {AD_SHARE_MAX:.0%}", over))

    # Если товара нет на складе, падение заказов это следствие, а не отдельная беда
    if before and today["stock"] > 0:
        usual = sum(d["orders"] for d in before) / len(before)
        if usual >= DROP_MIN_ORDERS and today["orders"] <= usual * (1 - DROP_MIN):
            usual_rev = sum(d["revenue"] for d in before) / len(before)
            found.append(("drop", f"заказов {today['orders']:.0f} вместо обычных {usual:.0f}",
                          usual_rev - today["revenue"]))

    if not found:
        return None
    return {
        "sku": today["sku"],
        "name": today["name"],
        "signals": [{"type": t, "text": text} for t, text, _ in found],
        "money": round(max(m for _, _, m in found)),
    }


def analyze(products):
    items = [item for days in products.values() if (item := check(days))]
    return sorted(items, key=lambda i: -i["money"])
