"""Рисует docs/scheme.png. Нужен только matplotlib."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

plt.rcParams["font.family"] = "Segoe UI"
fig, ax = plt.subplots(figsize=(13, 5.4))
ax.set(xlim=(0, 13), ylim=(0, 5.4))
ax.axis("off")


def box(x, y, title, text, color):
    ax.add_patch(FancyBboxPatch((x, y), 2.6, 1.5, boxstyle="round,pad=0.02,rounding_size=0.08", fc=color, ec="#1f3a36", lw=1.4))
    ax.text(x + 1.3, y + 1.15, title, ha="center", va="center", fontsize=13, weight="bold", color="#13241f")
    ax.text(x + 1.3, y + 0.52, text, ha="center", va="center", fontsize=10.5, color="#13241f", linespacing=1.35)


def arrow(a, b, label="", dx=0, dy=0.2):
    ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", lw=1.6, color="#1f3a36", mutation_scale=16))
    if label:
        ax.text((a[0] + b[0]) / 2 + dx, (a[1] + b[1]) / 2 + dy, label, ha="center", fontsize=10, color="#445a54")


CODE, LLM, OUT = "#cfe5dc", "#f6d99b", "#d5dff0"
box(0.1, 3.3, "Таблица", "sales.csv: заказы, выручка,\nреклама, остаток", OUT)
box(3.5, 3.3, "Разбор", "код считает сигналы и\nсортирует по деньгам", CODE)
box(6.9, 3.3, "Проверка советов", "чужие цифры, вредный\nсовет, не тот товар", CODE)
box(10.3, 3.3, "Telegram", "до 5 товаров: что не так\nи что сделать", OUT)
box(3.5, 0.5, "Модель", "пишет совет к готовым\nсигналам, не считает", LLM)
box(6.9, 0.5, "Готовые советы", "если модель молчит\nили ошиблась", CODE)
box(10.3, 0.5, "Папка runs", "цифры, ответ модели,\nчто отклонено и почему", OUT)
arrow((2.75, 4.05), (3.45, 4.05))
arrow((6.15, 4.05), (6.85, 4.05))
arrow((9.55, 4.05), (10.25, 4.05))
arrow((4.8, 3.25), (4.8, 2.05), "сигналы", dx=-0.45, dy=-0.05)
arrow((5.7, 2.05), (7.2, 3.25), "советы", dx=-0.4, dy=0.05)
arrow((8.2, 2.05), (8.2, 3.25), "замена", dx=0.42, dy=-0.05)
arrow((9.4, 3.25), (10.6, 2.05), "журнал", dx=0.45, dy=0)
fig.savefig(Path(__file__).with_name("scheme.png"), dpi=130, bbox_inches="tight", facecolor="white")
