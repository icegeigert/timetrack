#!/usr/bin/env python3
"""Точка входа: запуск веб-модуля учёта рабочего времени.

Переменные окружения:
    TT_DB      путь к файлу БД (по умолчанию data/timetrack.db)
    TT_SECRET  секрет сессий (обязателен вне тестового контура)
    TT_HOST    адрес прослушивания (по умолчанию 127.0.0.1)
    TT_PORT    порт (по умолчанию 5000)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from timetrack import db, seed  # noqa: E402
from timetrack.web import create_app  # noqa: E402


def build() -> "object":
    db_path = os.environ.get("TT_DB", str(ROOT / "data" / "timetrack.db"))
    if not Path(db_path).exists():
        db.init_db(db_path)
        con = db.connect(db_path)
        try:
            seed.seed(con)
        finally:
            con.close()
    secret = os.environ.get("TT_SECRET", "dev-secret-change-me")
    return create_app(db_path, secret_key=secret)


def main() -> None:
    app = build()
    app.run(
        host=os.environ.get("TT_HOST", "127.0.0.1"),
        port=int(os.environ.get("TT_PORT", "5000")),
        debug=False,
    )


if __name__ == "__main__":
    main()
