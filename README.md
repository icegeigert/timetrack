# Учёт рабочего времени сотрудников отдела

Веб-модуль отметки прихода, ухода и перерывов с отчётом по часам и экспортом в CSV.
Учебный проект производственной практики по ПМ.01 «Разработка модулей программного обеспечения
для компьютерных систем».

## Технологии

- Python 3.11+ (проверено на 3.13), Flask 3.1, SQLite 3 (модуль `sqlite3`, без ORM)
- Jinja2-шаблоны, собственный CSS без внешних библиотек
- Тесты: pytest, pytest-cov; линтер: ruff
- Внешних сервисов и production-данных нет: всё работает в локальном тестовом контуре

## Быстрый старт

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

python run.py                 # поднимет http://127.0.0.1:5000, создаст data/timetrack.db с демо-данными
```

Переменные окружения (см. `env.example`): `TT_DB`, `TT_SECRET`, `TT_HOST`, `TT_PORT`.

Демо-доступы:

| Роль | Логин | Пароль | Отдел |
|---|---|---|---|
| Руководитель | `kuznetsov` | `manager123` | Отдел информационных технологий |
| Сотрудник | `smirnov` | `employee123` | Отдел информационных технологий |
| Сотрудник | `orlova` | `employee123` | Отдел информационных технологий |
| Руководитель | `volkova` | `manager123` | Отдел кадров |
| Сотрудник | `novikov` | `employee123` | Отдел кадров |

Наполнить базу отдельно:

```bash
python -m timetrack.seed --db data/timetrack.db
```

## Тесты и проверки

```bash
pytest                                  # 73 теста
pytest --cov=timetrack --cov-report=term-missing
ruff check src tests run.py
```

## Структура репозитория

```
run.py                         точка входа
src/timetrack/
    schema.sql                 схема БД
    db.py                      подключение и выборки
    timecalc.py                расчёт длительности, валидация времени
    auth.py                    пароли (PBKDF2), вход, проверка отдела руководителя
    shift_service.py           смены, перерывы, корректировка, журнал
    report_service.py          отчёт за период, CSV
    web.py                     Flask-маршруты и роли
    seed.py                    демо-данные
    templates/                 Jinja2-шаблоны
    static/style.css           оформление
tests/                         unit- и веб-тесты
docs/01_tz/                    ТЗ, user stories, WBS, календарный план
docs/02_architecture/          архитектура, ER-модель, диаграммы
docs/03_testing/               тест-план, 12 тест-кейсов, результаты, баг-репорты
docs/04_guides/                руководство пользователя и программиста
docs/05_report/                отчёт по практике, дневник, презентация
```

## Публикация на GitHub

Локальный репозиторий уже содержит историю коммитов и теги v0.1–v1.0. Чтобы выложить его:

```bash
# 1. создать на GitHub пустой репозиторий timetrack (без README и .gitignore)
git remote add origin https://github.com/<пользователь>/timetrack.git
git push -u origin main
git push origin --tags
```

Если нет доступа к сети с этой машины, перенесите файл
`docs/05_report/timetrack_repo.bundle` (снимок всех веток и тегов) и восстановите:

```bash
git clone timetrack_repo.bundle timetrack
cd timetrack
git remote add origin https://github.com/<пользователь>/timetrack.git
git push -u origin main && git push origin --tags
```

## Роли и правила

- Сотрудник открывает и закрывает смену, ставит перерывы с причиной и комментарии, видит свои смены за период.
- Руководитель видит отчёт только по своему отделу, экспортирует CSV, корректирует смены, смотрит журнал изменений.
- Повторная отметка блокируется: в БД действует частичный уникальный индекс на одну открытую смену,
  в сервисе – проверка с понятным сообщением.
- Смена не закрывается при активном перерыве; уход раньше прихода отклоняется; перерывы вне границ смены отклоняются.
- Все действия пишутся в `audit_log`, корректировки хранят значения до и после.

Подробности: [ТЗ](docs/01_tz/01_tehnicheskoe_zadanie.md),
[архитектура](docs/02_architecture/architecture.md),
[тест-план](docs/03_testing/test_plan.md),
[руководство пользователя](docs/04_guides/user_guide.md).
