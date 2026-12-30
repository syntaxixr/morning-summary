import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from svodka import advice, rules, telegram

CSV = Path(__file__).parent.parent / "data" / "sales.csv"


def day(d, orders, revenue, ads, stock):
    return {"date": d, "sku": "X-1", "name": "Товар", "orders": orders, "revenue": revenue, "ads": ads, "stock": stock}


def types(days):
    item = rules.check(days)
    return [s["type"] for s in item["signals"]] if item else []


def test_demo_table_matches_hand_check():
    products, problems, date = rules.load(CSV)
    got = {i["sku"]: [s["type"] for s in i["signals"]] for i in rules.analyze(products)}
    assert got == {"PLAID-07": ["stock"], "ORG-09": ["stock", "ads"], "MAT-08": ["out"],
                   "CANDLE-05": ["drop"], "MUG-12": ["ads"], "CLOCK-06": ["ads"]}
    assert (problems, date, len(products)) == ([], "2026-12-29", 12)


def test_borders():
    assert types([day("1", 10, 1000, 150, 70)]) == []           # ровно 15% и ровно 7 дней
    assert types([day("1", 10, 1000, 151, 69)]) == ["stock", "ads"]
    assert types([day("1", 3, 300, 0, 90), day("2", 1, 100, 0, 89)]) == []  # мало заказов, шум
    assert types([day("1", 10, 1000, 0, 900), day("2", 7, 700, 0, 893)]) == ["drop"]


def test_bad_rows_are_reported(tmp_path):
    f = tmp_path / "t.csv"
    f.write_text("date,sku,name,orders,revenue,ads,stock\n"
                 "2026-01-01,A,А,1,100,0,50\n2026-01-01,A,А,1,100,0,50\n"
                 "2026-01-01,B,Б,ой,100,0,50\n2025-12-31,C,В,1,100,0,50\n", encoding="utf-8")
    products, problems, _ = rules.load(f)
    assert list(products) == ["A"] and len(problems) == 3


@pytest.mark.parametrize("text,ok", [
    ("Закажи поставку и снизь рекламу", True),
    ("Не увеличивай рекламу, пока товар не приедет", True),
    ("Закажи поставку, 60.0 штук мало", True),
    ("Закажи 500 штук", False),
    ("Увеличь рекламу, чтобы продать остаток", False),
    ("", False), (None, False), ("а" * 300, False),
])
def test_advice_filter(text, ok):
    item = {"sku": "X-1", "name": "Товар", "signals": [{"type": "stock", "text": "остаток 60 шт."}]}
    assert (advice.problem(text, item) is None) == ok


@pytest.mark.parametrize("answer", ["не знаю", '["список"]', '{"ДРУГОЙ": "Проверь цену"}', '{"MUG-12": 5}'])
def test_broken_model_answer_falls_back(monkeypatch, answer):
    monkeypatch.setenv("LLM_MODEL", "test")
    items = rules.analyze(rules.load(CSV)[0])
    advice.add_advice(items, ask=lambda *_: answer)
    assert all(i["by"] == "шаблон" and i["advice"] for i in items)


def test_http_llm_and_telegram(monkeypatch):
    got = {}

    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            got[self.path] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            out = json.dumps({"ok": True, "choices": [{"message": {"content": '{"MUG-12": "Снизь ставки"}'}}]})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(out.encode())

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    for k, v in {"LLM_URL": base + "/v1", "LLM_MODEL": "m", "TELEGRAM_API": base,
                 "TELEGRAM_TOKEN": "T", "TELEGRAM_CHAT_ID": "7"}.items():
        monkeypatch.setenv(k, v)
    items = rules.analyze(rules.load(CSV)[0])
    advice.add_advice(items)
    telegram.send(telegram.build(items, 12, "2026-12-29", []))
    server.shutdown()
    assert next(i for i in items if i["sku"] == "MUG-12")["advice"] == "Снизь ставки"
    assert got["/botT/sendMessage"]["chat_id"] == "7" and "Сводка за 29.12" in got["/botT/sendMessage"]["text"]
