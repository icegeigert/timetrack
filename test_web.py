from datetime import datetime

from tests.conftest import login
from timetrack import db, shift_service
from timetrack.db import connect


def run_sql(app, sql, params=()):
    con = connect(app.config["DB_PATH"])
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def open_shift_direct(app, login_name, started, ended=None):
    con = connect(app.config["DB_PATH"])
    try:
        user = db.get_user_by_login(con, login_name)
        shift_service.open_shift(con, user["id"], started)
        if ended:
            shift_service.close_shift(con, user["id"], ended)
    finally:
        con.close()


# --- доступ и вход ----------------------------------------------------------

def test_healthz(client):
    assert client.get("/healthz").get_json() == {"status": "ok"}


def test_anonymous_redirected_to_login(client):
    response = client.get("/today")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_login_page_renders(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert "Учёт рабочего времени" in response.get_data(as_text=True)


def test_login_wrong_password(client):
    response = login(client, "smirnov", "wrong-pass")
    assert "Неверный логин или пароль" in response.get_data(as_text=True)


def test_login_employee_opens_today(client):
    response = login(client)
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Рабочий день" in text
    assert "Смена не начата" in text


def test_logout_clears_session(client):
    login(client)
    client.post("/logout")
    assert client.get("/today").status_code == 302


def test_employee_cannot_open_report(client):
    login(client)
    response = client.get("/report", follow_redirects=True)
    assert "Недостаточно прав" in response.get_data(as_text=True)


def test_employee_cannot_open_csv(client):
    login(client)
    response = client.get("/report.csv", follow_redirects=True)
    assert "Недостаточно прав" in response.get_data(as_text=True)


# --- отметки сотрудника -----------------------------------------------------

def test_start_shift_saves_mark(app, client):
    login(client)
    response = client.post("/shift/start", data={"comment": "Начало работы"}, follow_redirects=True)
    text = response.get_data(as_text=True)
    assert "Отметка о начале работы сохранена" in text
    assert "Смена открыта с 09:00" in text
    rows = run_sql(app, "SELECT * FROM shifts")
    assert len(rows) == 1
    assert rows[0]["ended_at"] is None
    assert rows[0]["comment"] == "Начало работы"


def test_repeat_start_blocked(app, client):
    login(client)
    client.post("/shift/start")
    response = client.post("/shift/start", follow_redirects=True)
    assert "Смена уже открыта" in response.get_data(as_text=True)
    assert len(run_sql(app, "SELECT * FROM shifts")) == 1


def test_break_and_finish_flow(app, client, clock):
    login(client)
    client.post("/shift/start")

    clock["now"] = datetime(2025, 3, 12, 13, 0)
    response = client.post("/break/start", data={"reason": "Обед"}, follow_redirects=True)
    assert "Перерыв начат" in response.get_data(as_text=True)

    clock["now"] = datetime(2025, 3, 12, 13, 45)
    response = client.post("/break/end", follow_redirects=True)
    assert "Перерыв завершён" in response.get_data(as_text=True)

    clock["now"] = datetime(2025, 3, 12, 18, 0)
    response = client.post("/shift/finish", data={"comment": "Готово"}, follow_redirects=True)
    text = response.get_data(as_text=True)
    assert "Смена завершена" in text
    assert "8:15" in text

    shift = run_sql(app, "SELECT * FROM shifts")[0]
    assert shift["ended_at"] == "2025-03-12 18:00:00"
    assert shift["comment"] == "Готово"


def test_finish_without_start_reports_error(client):
    login(client)
    response = client.post("/shift/finish", follow_redirects=True)
    assert "Нет открытой смены" in response.get_data(as_text=True)


def test_break_without_shift_reports_error(client):
    login(client)
    response = client.post("/break/start", follow_redirects=True)
    assert "Нет открытой смены" in response.get_data(as_text=True)


def test_finish_while_on_break_reports_error(app, client, clock):
    login(client)
    client.post("/shift/start")
    clock["now"] = datetime(2025, 3, 12, 13, 0)
    client.post("/break/start")
    clock["now"] = datetime(2025, 3, 12, 18, 0)
    response = client.post("/shift/finish", follow_redirects=True)
    assert "Сначала завершите перерыв" in response.get_data(as_text=True)
    assert run_sql(app, "SELECT ended_at FROM shifts")[0]["ended_at"] is None


def test_history_page_shows_shifts(app, client):
    open_shift_direct(app, "smirnov", datetime(2025, 3, 10, 9, 0), datetime(2025, 3, 10, 18, 0))
    login(client)
    response = client.get("/history?from=2025-03-01&to=2025-03-31")
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "2025-03-10" in text
    assert "9:00" in text


# --- отчёт и CSV руководителя ----------------------------------------------

def test_report_shows_only_own_department(app, client):
    open_shift_direct(app, "smirnov", datetime(2025, 3, 10, 9, 0), datetime(2025, 3, 10, 18, 0))
    open_shift_direct(app, "novikov", datetime(2025, 3, 10, 8, 0), datetime(2025, 3, 10, 16, 0))
    login(client, "kuznetsov", "manager123")
    response = client.get("/report?from=2025-03-10&to=2025-03-12")
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Смирнов Илья Викторович" in text
    assert "Новиков Дмитрий Олегович" not in text
    assert "9:00" in text and "18:00" in text


def test_report_rejects_reversed_period(client):
    login(client, "kuznetsov", "manager123")
    response = client.get("/report?from=2025-03-12&to=2025-03-10", follow_redirects=True)
    text = response.get_data(as_text=True)
    assert "Дата окончания периода раньше даты начала" in text


def test_csv_download(app, client):
    open_shift_direct(app, "smirnov", datetime(2025, 3, 10, 9, 0), datetime(2025, 3, 10, 18, 0))
    login(client, "kuznetsov", "manager123")
    response = client.get("/report.csv?from=2025-03-10&to=2025-03-12")
    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/csv")
    assert "attachment; filename=\"hours_report_2025-03-10_2025-03-12.csv\"" == response.headers[
        "Content-Disposition"
    ]
    body = response.get_data(as_text=True)
    assert body.startswith("\ufeff")
    assert "Сотрудник;Должность;Дата;Приход;Уход;Перерывы, мин;Отработано, ч;Комментарий" in body
    assert "Смирнов Илья Викторович;Инженер-программист;2025-03-10;09:00;18:00;0;9,00" in body


def test_employees_page_shows_statuses(app, client, clock):
    login(client)
    client.post("/shift/start")
    client.post("/logout")

    login(client, "kuznetsov", "manager123")
    response = client.get("/employees")
    text = response.get_data(as_text=True)
    assert "Смирнов Илья Викторович" in text
    assert "Работает" in text
    assert "Новиков" not in text


# --- корректировка и журнал -------------------------------------------------

def test_manager_corrects_shift_and_audit_logs(app, client):
    open_shift_direct(app, "smirnov", datetime(2025, 3, 10, 9, 0), datetime(2025, 3, 10, 18, 0))
    shift_id = run_sql(app, "SELECT id FROM shifts")[0]["id"]

    login(client, "kuznetsov", "manager123")
    page = client.get(f"/shifts/{shift_id}/edit")
    assert page.status_code == 200

    response = client.post(
        f"/shifts/{shift_id}/edit",
        data={
            "started_at": "2025-03-10 08:30",
            "ended_at": "2025-03-10 17:30",
            "comment": "Уточнено руководителем",
        },
        follow_redirects=True,
    )
    text = response.get_data(as_text=True)
    assert "Изменения сохранены" in text

    shift = run_sql(app, "SELECT * FROM shifts WHERE id = ?", (shift_id,))[0]
    assert shift["started_at"] == "2025-03-10 08:30:00"
    assert shift["ended_at"] == "2025-03-10 17:30:00"

    audit = client.get("/audit").get_data(as_text=True)
    assert "shift.correct" in audit
    assert "08:30" in audit

    # Отчёт после корректировки пересчитан: 8:30–17:30 = 9 часов
    report = client.get("/report?from=2025-03-10&to=2025-03-10").get_data(as_text=True)
    assert "8:30" in report and "17:30" in report


def test_manager_cannot_edit_foreign_shift(app, client):
    open_shift_direct(app, "smirnov", datetime(2025, 3, 10, 9, 0), datetime(2025, 3, 10, 18, 0))
    shift_id = run_sql(app, "SELECT id FROM shifts")[0]["id"]
    login(client, "volkova", "manager123")
    response = client.get(f"/shifts/{shift_id}/edit", follow_redirects=True)
    assert "относится к другому отделу" in response.get_data(as_text=True)


def test_manager_edit_invalid_interval(app, client):
    open_shift_direct(app, "smirnov", datetime(2025, 3, 10, 9, 0), datetime(2025, 3, 10, 18, 0))
    shift_id = run_sql(app, "SELECT id FROM shifts")[0]["id"]
    login(client, "kuznetsov", "manager123")
    response = client.post(
        f"/shifts/{shift_id}/edit",
        data={"started_at": "2025-03-10 18:00", "ended_at": "2025-03-10 09:00", "comment": ""},
        follow_redirects=True,
    )
    assert "Время окончания должно быть позже времени начала" in response.get_data(as_text=True)
    shift = run_sql(app, "SELECT * FROM shifts WHERE id = ?", (shift_id,))[0]
    assert shift["started_at"] == "2025-03-10 09:00:00"


def test_unknown_page_returns_404(client):
    assert client.get("/no-such-page").status_code == 404
