-- Схема базы данных модуля учёта рабочего времени.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS departments (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT NOT NULL,
    position      TEXT NOT NULL DEFAULT '',
    login         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('employee', 'manager')),
    department_id INTEGER NOT NULL REFERENCES departments(id),
    is_active     INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS shifts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    work_date  TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at   TEXT,
    comment    TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- Защита от повторной отметки на уровне БД: у сотрудника может быть
-- только одна незакрытая смена.
CREATE UNIQUE INDEX IF NOT EXISTS ux_shifts_one_open
    ON shifts(user_id) WHERE ended_at IS NULL;

CREATE INDEX IF NOT EXISTS ix_shifts_user_date ON shifts(user_id, work_date);
CREATE INDEX IF NOT EXISTS ix_shifts_date ON shifts(work_date);

CREATE TABLE IF NOT EXISTS breaks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    shift_id   INTEGER NOT NULL REFERENCES shifts(id) ON DELETE CASCADE,
    started_at TEXT NOT NULL,
    ended_at   TEXT,
    reason     TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS ix_breaks_shift ON breaks(shift_id);

-- Одна незакрытая смена не может содержать больше одного активного перерыва.
CREATE UNIQUE INDEX IF NOT EXISTS ux_breaks_one_open
    ON breaks(shift_id) WHERE ended_at IS NULL;

CREATE TABLE IF NOT EXISTS audit_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    at        TEXT NOT NULL,
    actor_id  INTEGER REFERENCES users(id),
    action    TEXT NOT NULL,
    entity    TEXT NOT NULL,
    entity_id INTEGER,
    details   TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS ix_audit_at ON audit_log(at);
