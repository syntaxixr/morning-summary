"""Сравнение: модель ищет проблемы по сырой таблице сама или только пишет советы к готовым сигналам.

python -m eval.compare 5    (нужен LLM_MODEL в .env или окружении)
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from svodka import advice, rules

CSV = Path(__file__).parent.parent / "data" / "sales.csv"
RAW = """Разбери таблицу продаж магазина. Последний день считается сегодняшним. Найди товары с проблемами:
out: остаток 0;
stock: остаток больше 0, но меньше чем на 7 дней продаж (средние заказы в день за все дни);
ads: реклама за все дни больше 15% выручки за все дни или есть реклама без выручки;
drop: остаток не 0, заказов за последний день на 30% и больше меньше среднего за прошлые дни, и это среднее не ниже 10.
Ответь только JSON: {"SKU": {"types": ["ads"], "ad_share": доля рекламы в процентах за все дни}}. Только товары с проблемами."""


def raw_run(_):
    products = rules.load(CSV)[0]
    truth = {i["sku"]: {s["type"] for s in i["signals"]} for i in rules.analyze(products)}
    try:
        got = advice.parse(advice.ask(RAW, CSV.read_text(encoding="utf-8")))
        found = {k: set(v["types"]) for k, v in got.items()}
        wrong_share = []
        for sku, v in got.items():
            days = products.get(sku, [])
            rev = sum(d["revenue"] for d in days)
            if rev and abs(float(v["ad_share"]) - 100 * sum(d["ads"] for d in days) / rev) > 1:
                wrong_share.append(sku)
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}
    return {"missed": sorted(k for k in truth if truth[k] - found.get(k, set())),
            "extra": {k: sorted(found[k] - truth.get(k, set())) for k in sorted(found) if found[k] - truth.get(k, set())},
            "wrong_share": wrong_share}


def advice_run(_):
    items = rules.analyze(rules.load(CSV)[0])
    log = advice.add_advice(items)
    return {"error": log["error"], "rejected": log["rejected"], "advice": {i["sku"]: i["advice"] for i in items}}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    with ThreadPoolExecutor(6) as pool:
        raw, adv = pool.map(raw_run, range(n)), pool.map(advice_run, range(n))
        print(json.dumps({"raw_table": list(raw), "advice_only": list(adv)}, ensure_ascii=False, indent=1))
