# Модель данных

## 1. ER-модель

```
departments 1 ──── N users 1 ──── N shifts 1 ──── N breaks
                                   │
                                   └── audit_log (полиморфная ссылка entity + entity_id)
```

Картинка: `er_model.png` (генерируется `scripts/diagrams.py`).

## 2. Таблицы

### departments – отделы

| Поле | Тип | Ограничения | Описание |
|---|---|---|---|
| id | INTEGER | PK, AUTOINCREMENT | Идентификатор |
| name | TEXT | NOT NULL, UNIQUE | Название отдела |

### users – пользователи

| Поле | Тип | Ограничения | Описание |
|---|---|---|---|
| id | INTEGER | PK | Идентификатор |
| full_name | TEXT | NOT NULL | ФИО |
| position | TEXT | NOT NULL, по умолчанию пусто | Должность |
| login | TEXT | NOT NULL, UNIQUE | Логин для входа |
| password_hash | TEXT | NOT NULL | `pbkdf2_sha256$итерации$соль$хеш` |
| role | TEXT | CHECK IN ('employee','manager') | Роль |
| department_id | INTEGER | NOT NULL, FK → departments.id | Отдел |
| is_active | INTEGER | NOT NULL DEFAULT 1 | Признак действующей учётной записи |

### shifts – смены

| Поле | Тип | Ограничения | Описание |
|---|---|---|---|
| id | INTEGER | PK | Идентификатор |
| user_id | INTEGER | NOT NULL, FK → users.id | Сотрудник |
| work_date | TEXT | NOT NULL | Дата смены ГГГГ-ММ-ДД (по времени начала) |
| started_at | TEXT | NOT NULL | Начало, `ГГГГ-ММ-ДД ЧЧ:ММ:СС` |
| ended_at | TEXT | NULL | Окончание; NULL означает открытую смену |
| comment | TEXT | NOT NULL DEFAULT '' | Комментарий |
| created_at, updated_at | TEXT | NOT NULL | Служебные метки |

Индексы: `ux_shifts_one_open` – уникальный частичный по `user_id` где `ended_at IS NULL`,
`ix_shifts_user_date`, `ix_shifts_date`.

### breaks – перерывы

| Поле | Тип | Ограничения | Описание |
|---|---|---|---|
| id | INTEGER | PK | Идентификатор |
| shift_id | INTEGER | NOT NULL, FK → shifts.id ON DELETE CASCADE | Смена |
| started_at | TEXT | NOT NULL | Начало перерыва |
| ended_at | TEXT | NULL | Окончание, NULL – перерыв идёт |
| reason | TEXT | NOT NULL DEFAULT '' | Причина (обед, планёрка) |

Индекс: `ux_breaks_one_open` – уникальный частичный по `shift_id` где `ended_at IS NULL`.

### audit_log – журнал изменений

| Поле | Тип | Ограничения | Описание |
|---|---|---|---|
| id | INTEGER | PK | Идентификатор |
| at | TEXT | NOT NULL | Время события |
| actor_id | INTEGER | FK → users.id | Кто выполнил |
| action | TEXT | NOT NULL | `shift.open`, `break.start`, `break.end`, `shift.close`, `shift.correct` |
| entity | TEXT | NOT NULL | Тип объекта: `shift` или `break` |
| entity_id | INTEGER | | Идентификатор объекта |
| details | TEXT | NOT NULL DEFAULT '' | JSON с параметрами, для корректировки – `before` и `after` |

## 3. Целостность и правила

- Внешние ключи включены (`PRAGMA foreign_keys = ON`) при каждом соединении.
- У сотрудника не может быть двух открытых смен – частичный уникальный индекс.
- В смене не может быть двух активных перерывов – частичный уникальный индекс.
- Удаление смены каскадно удаляет её перерывы (в интерфейсе удаление не предусмотрено).
- Открытая смена не закрывается при активном перерыве – правило сервиса, проверяется до UPDATE.
- Даты и время хранятся строками в формате `ГГГГ-ММ-ДД ЧЧ:ММ:СС`, что даёт корректное
  лексикографическое сравнение и сортировку в SQLite.
- Проверка «уход позже прихода» выполняется и в сервисе, и при корректировке.

## 4. Почему не хранится итог в shifts

Отработанные часы – производная величина от начала, окончания и перерывов. Хранение дублирующего
поля потребовало бы синхронизации при каждой корректировке. Расчёт выполняется в `timecalc`
и одинаково используется в отчёте, на странице «Сегодня» и в тестах.
