"""Веб-слой: Flask-приложение с ролями «Сотрудник» и «Руководитель»."""

from __future__ import annotations

import functools
import sqlite3
from datetime import date, datetime

from flask import (
    Flask,
    Response,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from . import auth, db, report_service, shift_service
from .timecalc import TimeTrackError, fmt_dt_minute, fmt_time, minutes_to_hhmm, parse_dt


def create_app(db_path: str, secret_key: str = "dev-secret-change-me", clock=None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secret_key,
        DB_PATH=str(db_path),
        CLOCK=clock or datetime.now,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    app.jinja_env.filters["dt"] = fmt_dt_minute
    app.jinja_env.filters["tm"] = fmt_time
    app.jinja_env.filters["hhmm"] = minutes_to_hhmm
    app.jinja_env.filters["role_title"] = lambda r: auth.ROLE_TITLES.get(r, r)

    def now() -> datetime:
        return app.config["CLOCK"]().replace(microsecond=0)

    def get_con() -> sqlite3.Connection:
        if "con" not in g:
            g.con = db.connect(app.config["DB_PATH"])
        return g.con

    @app.teardown_appcontext
    def close_con(_exc):
        con = g.pop("con", None)
        if con is not None:
            con.close()

    @app.before_request
    def load_user():
        user_id = session.get("user_id")
        g.user = db.get_user(get_con(), user_id) if user_id else None

    def login_required(view):
        @functools.wraps(view)
        def wrapper(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)

        return wrapper

    def role_required(role: str):
        def decorator(view):
            @functools.wraps(view)
            def wrapper(*args, **kwargs):
                if g.user is None:
                    return redirect(url_for("login"))
                if g.user["role"] != role:
                    flash("Недостаточно прав для этого раздела", "error")
                    return redirect(url_for("today"))
                return view(*args, **kwargs)

            return wrapper

        return decorator

    def period_from_request() -> tuple[str, str]:
        default_from, default_to = report_service.default_period(now().date())
        return (
            request.args.get("from") or default_from,
            request.args.get("to") or default_to,
        )

    # --- вход и выход -------------------------------------------------------

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = auth.authenticate(
                get_con(), request.form.get("login", ""), request.form.get("password", "")
            )
            if user is None:
                flash("Неверный логин или пароль", "error")
            else:
                session.clear()
                session["user_id"] = user["id"]
                flash(f"Добро пожаловать, {user['full_name']}", "success")
                target = request.args.get("next")
                if target and target.startswith("/") and not target.startswith("//"):
                    return redirect(target)
                return redirect(url_for("today"))
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/")
    @login_required
    def index():
        return redirect(url_for("today"))

    # --- сотрудник ----------------------------------------------------------

    @app.route("/today")
    @login_required
    def today():
        status = shift_service.today_status(get_con(), g.user["id"], now())
        return render_template("today.html", status=status, now=now())

    @app.post("/shift/start")
    @login_required
    def shift_start():
        try:
            shift_service.open_shift(
                get_con(), g.user["id"], now(), request.form.get("comment", "")
            )
            flash("Отметка о начале работы сохранена", "success")
        except TimeTrackError as exc:
            flash(str(exc), "error")
        return redirect(url_for("today"))

    @app.post("/shift/finish")
    @login_required
    def shift_finish():
        try:
            shift_service.close_shift(
                get_con(), g.user["id"], now(), request.form.get("comment")
            )
            flash("Смена завершена", "success")
        except TimeTrackError as exc:
            flash(str(exc), "error")
        return redirect(url_for("today"))

    @app.post("/break/start")
    @login_required
    def break_start():
        try:
            shift_service.start_break(
                get_con(), g.user["id"], now(), request.form.get("reason", "")
            )
            flash("Перерыв начат", "success")
        except TimeTrackError as exc:
            flash(str(exc), "error")
        return redirect(url_for("today"))

    @app.post("/break/end")
    @login_required
    def break_end():
        try:
            shift_service.end_break(get_con(), g.user["id"], now())
            flash("Перерыв завершён", "success")
        except TimeTrackError as exc:
            flash(str(exc), "error")
        return redirect(url_for("today"))

    @app.route("/history")
    @login_required
    def history():
        date_from, date_to = period_from_request()
        try:
            start, end = report_service.parse_period(date_from, date_to)
        except TimeTrackError as exc:
            flash(str(exc), "error")
            start, end = (date.fromisoformat(v) for v in report_service.default_period(now().date()))
        con = get_con()
        shifts = db.shifts_for_user_between(con, g.user["id"], start.isoformat(), end.isoformat())
        rows = [shift_service.shift_summary(con, s, now()) for s in shifts]
        total = sum(r["worked_minutes"] for r in rows)
        return render_template(
            "history.html",
            rows=rows,
            total=total,
            date_from=start.isoformat(),
            date_to=end.isoformat(),
        )

    # --- руководитель -------------------------------------------------------

    @app.route("/report")
    @role_required("manager")
    def report():
        date_from, date_to = period_from_request()
        try:
            start, end = report_service.parse_period(date_from, date_to)
        except TimeTrackError as exc:
            flash(str(exc), "error")
            start, end = (date.fromisoformat(v) for v in report_service.default_period(now().date()))
        rep = report_service.build_report(get_con(), start, end, g.user["department_id"], now())
        return render_template(
            "report.html",
            report=rep,
            date_from=start.isoformat(),
            date_to=end.isoformat(),
        )

    @app.route("/report.csv")
    @role_required("manager")
    def report_csv():
        date_from, date_to = period_from_request()
        try:
            start, end = report_service.parse_period(date_from, date_to)
            rep = report_service.build_report(get_con(), start, end, g.user["department_id"], now())
        except TimeTrackError as exc:
            flash(str(exc), "error")
            return redirect(url_for("report"))
        payload = "\ufeff" + report_service.report_to_csv(rep)
        filename = report_service.csv_filename(start, end)
        return Response(
            payload,
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.route("/employees")
    @role_required("manager")
    def employees():
        con = get_con()
        users = db.list_users(con, g.user["department_id"])
        statuses = []
        for user in users:
            status = shift_service.today_status(con, user["id"], now())
            statuses.append({"user": user, "status": status})
        return render_template("employees.html", statuses=statuses)

    @app.route("/shifts/<int:shift_id>/edit", methods=["GET", "POST"])
    @role_required("manager")
    def shift_edit(shift_id: int):
        con = get_con()
        shift = db.get_shift(con, shift_id)
        if shift is None:
            flash("Смена не найдена", "error")
            return redirect(url_for("report"))
        owner = db.get_user(con, shift["user_id"])
        if owner is None or owner["department_id"] != g.user["department_id"]:
            flash("Смена относится к другому отделу", "error")
            return redirect(url_for("report"))
        if request.method == "POST":
            try:
                shift_service.correct_shift(
                    con,
                    g.user,
                    shift_id,
                    parse_dt(request.form["started_at"]),
                    parse_dt(request.form["ended_at"]),
                    request.form.get("comment", ""),
                    now(),
                )
                flash("Изменения сохранены и записаны в журнал", "success")
                return redirect(url_for("report"))
            except (TimeTrackError, ValueError, KeyError) as exc:
                flash(str(exc), "error")
        breaks = db.list_breaks(con, shift_id)
        return render_template("shift_edit.html", shift=shift, owner=owner, breaks=breaks)

    @app.route("/audit")
    @role_required("manager")
    def audit():
        entries = db.audit_entries(get_con(), g.user["department_id"], limit=200)
        return render_template("audit.html", entries=entries)

    @app.route("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("error.html", message="Доступ запрещён"), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", message="Страница не найдена"), 404

    return app
