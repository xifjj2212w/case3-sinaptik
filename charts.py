#!/usr/bin/env python3
"""Кейс 3: строит графики для отчёта из aggregates/*.csv."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
AGG = ROOT / "aggregates"
OUT = ROOT / "charts"
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams["font.family"] = "DejaVu Sans"
BLUE, GREEN, ORANGE, RED, GRAY = "#2F6DB5", "#2E9E6B", "#E08A2E", "#C0504D", "#8C9BAB"


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=190, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def funnel():
    df = pd.read_csv(AGG / "funnel.csv")
    fig, ax = plt.subplots(figsize=(8.4, 3.6))
    vals = df.users.tolist()
    labels = df.step.tolist()
    colors = [GRAY, BLUE, GREEN, ORANGE]
    bars = ax.barh(range(len(vals)), vals, color=colors, height=0.62)
    ax.set_yticks(range(len(vals)), labels)
    ax.invert_yaxis()
    for b, v in zip(bars, vals):
        ax.text(v * 1.01, b.get_y() + b.get_height() / 2, f"{v:,}".replace(",", " "), va="center", fontsize=10)
    ax.set_xlim(0, max(vals) * 1.18)
    ax.set_xlabel("Пользователей")
    ax.set_title("Воронка: регистрация → заказ → оплата")
    ax.grid(axis="x", alpha=0.25)
    ax.set_axisbelow(True)
    save(fig, "funnel.png")


def cohorts():
    df = pd.read_csv(AGG / "cohorts.csv")
    fig, ax = plt.subplots(figsize=(9.2, 4.0))
    ax.bar(df.cohort, df.users / 1000, color="#C9D6E5", label="Регистрации, тыс.")
    ax.set_ylabel("Регистрации, тыс.")
    ax.tick_params(axis="x", rotation=45)
    ax2 = ax.twinx()
    ax2.plot(df.cohort, df.pct30, color=RED, marker="o", linewidth=2, label="Оплата за 30 дней, %")
    for x, y in zip(df.cohort, df.pct30):
        ax2.annotate(f"{y:.2f}", (x, y), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8, color=RED)
    ax2.set_ylabel("Конверсия за 30 дней, %")
    ax2.set_ylim(0, max(df.pct30) * 1.35)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8)
    ax.set_title("Рост регистраций и конверсия когорт 2026 года")
    ax.grid(axis="y", alpha=0.2)
    save(fig, "cohorts.png")


def days():
    df = pd.read_csv(AGG / "days_to_pay.csv").set_index("grp")
    cols = ["d0", "d1_3", "d4_7", "d8_30", "d31_90", "d90p"]
    names = ["0 дней", "1–3", "4–7", "8–30", "31–90", "90+"]
    fig, ax = plt.subplots(figsize=(8.6, 4.0))
    bottom = None
    colors = ["#2F6DB5", "#4F97D1", "#7FBCE0", "#A8D0E8", "#D3E6F3", "#EDF4FA"]
    data = {c: [df.loc["direct", c], df.loc["via_trial", c]] for c in cols}
    bottom = [0, 0]
    for c, n, col in zip(cols, names, colors):
        vals = data[c]
        ax.bar(["Без триала", "Через триал"], vals, bottom=bottom, color=col, label=n, width=0.55)
        for i, v in enumerate(vals):
            if v > 300:
                ax.text(i, bottom[i] + v / 2, f"{v:,}".replace(",", " "), ha="center", va="center", fontsize=8)
        bottom = [bottom[i] + vals[i] for i in range(2)]
    ax.set_ylabel("Пользователей")
    ax.set_title("Сколько дней проходит от регистрации до первой оплаты")
    ax.legend(title="Срок", fontsize=8, ncol=2)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)
    save(fig, "days_to_pay.png")


def products():
    df = pd.read_csv(AGG / "products.csv").sort_values("success_pct")
    fig, ax = plt.subplots(figsize=(8.6, 3.8))
    bars = ax.barh(df["product"], df.success_pct, color=BLUE, height=0.6)
    for b, p, n in zip(bars, df.success_pct, df.orders):
        ax.text(p + 0.8, b.get_y() + b.get_height() / 2, f"{p:.1f}%  ({n:,} заказов)".replace(",", " "), va="center", fontsize=9)
    ax.set_xlim(0, 75)
    ax.set_xlabel("Доля успешных оплат, %")
    ax.set_title("Успешность оплаты по тарифам (без триала)")
    ax.grid(axis="x", alpha=0.2)
    ax.set_axisbelow(True)
    save(fig, "products.png")


def limits():
    df = pd.read_csv(AGG / "limits.csv")
    names = {"none": "Без лимитов", "time": "Только время", "traffic": "Только трафик", "both": "Оба лимита"}
    df["name"] = df.grp.map(names)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.4, 3.9))
    ax1.bar(df["name"], df.users, color=[GRAY, ORANGE, BLUE, RED], width=0.6)
    for i, v in enumerate(df.users):
        ax1.text(i, v + 6, str(v), ha="center", fontsize=9)
    ax1.set_ylabel("Пользователей в логах")
    ax1.set_title("Кто упирается в лимиты")
    ax1.tick_params(axis="x", rotation=15)
    ax1.grid(axis="y", alpha=0.2)
    ax2.bar(df["name"], df.med_ads, color=[GRAY, ORANGE, BLUE, RED], width=0.6)
    for i, (v, a) in enumerate(zip(df.med_ads, df.avg_ads)):
        ax2.text(i, v + 0.2, f"медиана {v:g}\nсреднее {a:g}", ha="center", fontsize=8)
    ax2.set_ylabel("Просмотров рекламы на пользователя")
    ax2.set_title("Реклама у пользователей с лимитами")
    ax2.tick_params(axis="x", rotation=15)
    ax2.grid(axis="y", alpha=0.2)
    save(fig, "limits.png")


def main():
    funnel()
    cohorts()
    days()
    products()
    limits()
    print("готово:", OUT)


if __name__ == "__main__":
    main()
