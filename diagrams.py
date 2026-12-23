"""Генерация схем (архитектура и ER-модель) для документации и отчёта."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parents[1] / "docs" / "02_architecture"
COLORS = {
    "web": "#dbeafe",
    "service": "#dcfce7",
    "data": "#fef3c7",
    "db": "#ede9fe",
    "link": "#334155",
}


def box(ax, x, y, w, h, title, lines, color):
    patch = FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.02",
        linewidth=1.2, edgecolor="#334155", facecolor=color,
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h - 0.035, title, ha="center", va="top", fontsize=10, fontweight="bold")
    body = "\n".join(lines)
    ax.text(x + w / 2, y + h - 0.085, body, ha="center", va="top", fontsize=8.5, color="#1f2933")


def arrow(ax, start, end, label=""):
    ax.add_patch(
        FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=14,
                        linewidth=1.2, color=COLORS["link"])
    )
    if label:
        ax.text((start[0] + end[0]) / 2 + 0.01, (start[1] + end[1]) / 2 + 0.012,
                label, fontsize=7.5, color="#475569")


def architecture():
    fig, ax = plt.subplots(figsize=(10, 7.2), dpi=170)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    box(ax, 0.28, 0.86, 0.44, 0.11, "Браузер: сотрудник / руководитель",
        ["HTML-формы, кнопки отметки, отчёты"], COLORS["web"])
    box(ax, 0.18, 0.62, 0.64, 0.18, "Flask: web.py",
        ["маршруты /today, /shift/*, /break/*, /report, /report.csv",
         "декораторы login_required и role_required, flash-сообщения",
         "шаблоны Jinja2 и статический CSS"], COLORS["web"])
    box(ax, 0.05, 0.34, 0.28, 0.2, "auth.py",
        ["PBKDF2-SHA256", "вход по логину", "проверка отдела", "руководителя"], COLORS["service"])
    box(ax, 0.36, 0.34, 0.28, 0.2, "shift_service.py",
        ["open / close смены", "перерывы", "корректировка", "журнал изменений"], COLORS["service"])
    box(ax, 0.67, 0.34, 0.28, 0.2, "report_service.py",
        ["отчёт за период", "итоги по отделу", "экспорт CSV"], COLORS["service"])
    box(ax, 0.36, 0.15, 0.28, 0.13, "timecalc.py",
        ["длительность, вычет перерывов,", "валидация времени, форматирование"], COLORS["service"])
    box(ax, 0.05, 0.04, 0.9, 0.09, "db.py → SQLite data/timetrack.db",
        ["departments, users, shifts, breaks, audit_log"], COLORS["db"])

    arrow(ax, (0.5, 0.86), (0.5, 0.80), "HTTP")
    arrow(ax, (0.32, 0.62), (0.19, 0.54), "вызовы")
    arrow(ax, (0.5, 0.62), (0.5, 0.54))
    arrow(ax, (0.68, 0.62), (0.81, 0.54))
    arrow(ax, (0.5, 0.34), (0.5, 0.28), "расчёт")
    arrow(ax, (0.19, 0.34), (0.5, 0.13), "SQL")
    arrow(ax, (0.5, 0.15), (0.5, 0.13), "")
    arrow(ax, (0.5, 0.13), (0.5, 0.09), "")

    fig.savefig(OUT / "architecture.png", bbox_inches="tight")
    plt.close(fig)


def er_model():
    fig, ax = plt.subplots(figsize=(11, 6.6), dpi=170)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    box(ax, 0.02, 0.6, 0.2, 0.26, "departments",
        ["id (PK)", "name UNIQUE"], COLORS["db"])
    box(ax, 0.3, 0.6, 0.28, 0.33, "users",
        ["id (PK)", "full_name, position", "login UNIQUE", "password_hash",
         "role: employee / manager", "department_id (FK)"], COLORS["web"])
    box(ax, 0.66, 0.52, 0.31, 0.4, "shifts",
        ["id (PK)", "user_id (FK)", "work_date", "started_at", "ended_at (NULL = открыта)",
         "comment"], COLORS["service"])
    box(ax, 0.66, 0.08, 0.31, 0.32, "breaks",
        ["id (PK)", "shift_id (FK)", "started_at", "ended_at (NULL = идёт)", "reason"],
        COLORS["service"])
    box(ax, 0.3, 0.08, 0.28, 0.33, "audit_log",
        ["id (PK)", "at, actor_id (FK)", "action", "entity, entity_id", "details (JSON)"],
        COLORS["data"])

    arrow(ax, (0.22, 0.73), (0.3, 0.73), "1 : N")
    arrow(ax, (0.58, 0.74), (0.66, 0.74), "1 : N")
    arrow(ax, (0.815, 0.52), (0.815, 0.40), "1 : N")
    arrow(ax, (0.44, 0.6), (0.44, 0.41), "actor_id")

    ax.text(0.5, 0.015,
            "Частичные уникальные индексы: ux_shifts_one_open (user_id) WHERE ended_at IS NULL; "
            "ux_breaks_one_open (shift_id) WHERE ended_at IS NULL",
            ha="center", fontsize=7.5, color="#475569")
    fig.savefig(OUT / "er_model.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    architecture()
    er_model()
    print("Диаграммы сохранены в", OUT)
