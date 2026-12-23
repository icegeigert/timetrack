"""Сборка отчётных документов: отчёт по практике (docx), дневник (docx), презентация (pptx)."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, Cm, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PptxColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches as PptxInches
from pptx.util import Pt as PptxPt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "05_report"
SCREENS = OUT / "screens"
ARCH = ROOT / "docs" / "02_architecture"


# --------------------------------------------------------------------------- #
# docx helpers
# --------------------------------------------------------------------------- #

def new_document() -> Document:
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(14)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    pf = style.paragraph_format
    pf.line_spacing = 1.5
    pf.space_after = Pt(0)
    pf.first_line_indent = Cm(1.25)
    for section in doc.sections:
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin = Cm(3)
        section.right_margin = Cm(1.5)
    return doc


def add_page_number(doc: Document) -> None:
    footer = doc.sections[0].footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)


def para(doc, text="", bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
         indent=True, size=14, space_after=0, space_before=0):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.first_line_indent = Cm(1.25) if indent else Cm(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(space_before)
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    run.font.name = "Times New Roman"
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT if level > 1 else WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(14 if level == 1 else 14)
    run.font.name = "Times New Roman"
    return p


def bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.left_indent = Cm(1.0)
    p.paragraph_format.line_spacing = 1.5
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(13)
    return p


def table(doc, rows, header=True, widths=None, font_size=10.5):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            cell = t.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.0
            run = p.add_run(str(value))
            run.font.name = "Times New Roman"
            run.font.size = Pt(font_size)
            run.bold = header and i == 0
    if widths:
        for j, width in enumerate(widths):
            for row in t.rows:
                row.cells[j].width = Cm(width)
    doc.add_paragraph()
    return t


def picture(doc, path: Path, width: float, caption: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.add_run().add_picture(str(path), width=Inches(width))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.first_line_indent = Cm(0)
    run = c.add_run(caption)
    run.font.size = Pt(12)
    run.italic = True
    run.font.name = "Times New Roman"


def code_block(doc, text: str, size=9):
    for line in text.splitlines() or [""]:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(line if line else " ")
        run.font.name = "Courier New"
        run.font.size = Pt(size)


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# --------------------------------------------------------------------------- #
# Отчёт
# --------------------------------------------------------------------------- #

def build_report() -> Path:
    doc = new_document()
    add_page_number(doc)

    # --- титульный лист ---
    para(doc, "____________________________________________________________", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
    para(doc, "(наименование образовательной организации)", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=11, italic=True)
    para(doc, "")
    para(doc, "Отделение: ______________________", align=WD_ALIGN_PARAGRAPH.LEFT, indent=False)
    para(doc, "Специальность: 09.02.07 Информационные системы и программирование", align=WD_ALIGN_PARAGRAPH.LEFT, indent=False)
    for _ in range(5):
        para(doc, "")
    para(doc, "ОТЧЁТ", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=20)
    para(doc, "о прохождении производственной практики", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=16)
    para(doc, "по профессиональному модулю ПМ.01 «Разработка модулей программного обеспечения", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
    para(doc, "для компьютерных систем»", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
    para(doc, "")
    para(doc, "Тема индивидуального задания:", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, bold=True)
    para(doc, "«Веб-модуль учёта рабочего времени сотрудников отдела»", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, bold=True, size=15)
    for _ in range(5):
        para(doc, "")
    para(doc, "Студент: __________________ / ______________________ /", align=WD_ALIGN_PARAGRAPH.RIGHT, indent=False)
    para(doc, "Группа: __________________", align=WD_ALIGN_PARAGRAPH.RIGHT, indent=False)
    para(doc, "Наставник: ________________ / ______________________ /", align=WD_ALIGN_PARAGRAPH.RIGHT, indent=False)
    para(doc, "Оценка: __________________", align=WD_ALIGN_PARAGRAPH.RIGHT, indent=False)
    for _ in range(3):
        para(doc, "")
    para(doc, "20___ г.", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
    page_break(doc)

    # --- индивидуальное задание ---
    heading(doc, "Индивидуальное задание на производственную практику")
    para(doc, "Студент: ______________________________________, группа ____________.")
    para(doc, "Место практики: учебно-производственный полигон, отдел информационных технологий "
              "(условное предприятие «ТехноСервис»).")
    para(doc, "Срок практики: 18 рабочих дней, 108 академических часов.", space_after=6)
    table(doc, [
        ["Поле задания", "Содержание"],
        ["Тема", "№ 16. Учёт рабочего времени сотрудников отдела"],
        ["Бизнес-задача", "Табели ведутся вручную, руководитель не видит фактическую загрузку сотрудников"],
        ["Результат", "Веб-модуль отметки прихода/ухода и отчёта по часам"],
        ["Функции", "Отметка начала и окончания работы; перерывы; комментарий; отчёт за период; экспорт в CSV; роли «Сотрудник / Руководитель»"],
        ["Ограничения и НФТ", "Защита от повторной отметки; хранение в БД; валидация времени; журнал изменений"],
        ["Критерии приёмки", "Отметка сохраняется; повторная отметка блокируется; отчёт совпадает с контрольным расчётом; руководитель видит только свой отдел"],
        ["Компетенции", "ПК 1.2–1.4"],
    ], widths=[4.0, 12.5], font_size=11)
    para(doc, "Задание согласовано и принято к исполнению.", space_before=12)
    para(doc, "Наставник практики от предприятия: __________________ / ______________________ /", indent=False)
    para(doc, "«____» ______________ 20___ г.", indent=False)
    page_break(doc)

    # --- содержание ---
    heading(doc, "Содержание")
    for line in [
        "1. Характеристика предприятия и подразделения",
        "2. Постановка задачи и техническое задание",
        "3. Архитектура и модель данных",
        "4. Реализация веб-модуля",
        "5. Тестирование и качество",
        "6. Результаты и выводы",
        "Список использованных источников",
        "Приложение А. Скриншоты интерфейса",
        "Приложение Б. Фрагменты исходного кода",
        "Приложение В. Ссылка на репозиторий Git",
    ]:
        p = para(doc, line, align=WD_ALIGN_PARAGRAPH.LEFT, indent=False)
        p.paragraph_format.space_after = Pt(2)
    page_break(doc)

    # --- 1. характеристика ---
    heading(doc, "1. Характеристика предприятия и подразделения")
    para(doc, "Производственная практика проходила в отделе информационных технологий условного "
              "предприятия «ТехноСервис» (учебно-производственный полигон колледжа). Предприятие "
              "оказывает услуги по обслуживанию и сопровождению информационных систем малого и "
              "среднего бизнеса. Отдел информационных технологий насчитывает пять сотрудников: "
              "начальник отдела, два инженера-программиста и два специалиста по тестированию.")
    para(doc, "Основные задачи отдела: разработка внутренних веб-модулей, сопровождение "
              "существующих систем, ведение технической документации. Рабочие места оснащены "
              "современными персональными компьютерами, доступ к внешним информационным ресурсам "
              "ограничен регламентом информационной безопасности. Для прохождения практики "
              "предоставлен локальный тестовый контур: производственные данные и секреты не "
              "использовались.")
    para(doc, "В отделе отсутствовал единый инструмент учёта рабочего времени: табели велись "
              "вручную в электронных таблицах, руководитель получал сводку по запросу и не видел "
              "фактическую загрузку сотрудников в течение дня. Эта проблема стала основой "
              "индивидуального задания № 16.")
    para(doc, "В ходе практики студент выполнял функции разработчика: анализ требований, "
              "проектирование, реализация, тестирование, подготовка документации и защита "
              "результата. Работа велась в ежедневном режиме с фиксацией промежуточных "
              "результатов в репозитории Git.")

    # --- 2. ТЗ ---
    heading(doc, "2. Постановка задачи и техническое задание")
    para(doc, "Цель работы: заменить ручную отметку рабочего времени веб-модулем, в котором "
              "сотрудник самостоятельно фиксирует начало и окончание работы и перерывы, а "
              "руководитель получает отчёт по часам за период.")
    para(doc, "Пользователи системы и их права:")
    table(doc, [
        ["Роль", "Права"],
        ["Сотрудник", "Открыть и закрыть смену, начать и завершить перерыв, оставить комментарий, смотреть свои смены за период"],
        ["Руководитель", "Отчёт по часам своего отдела, экспорт CSV, корректировка смен с записью в журнал, просмотр журнала изменений, список сотрудников отдела"],
    ], widths=[3.5, 13.0], font_size=11)
    para(doc, "Функциональные требования:")
    table(doc, [
        ["Код", "Требование"],
        ["ФТ-01", "Вход по логину и паролю, пароль хранится в виде хеша PBKDF2-SHA256 с солью"],
        ["ФТ-02", "Отметка начала работы; в БД создаётся открытая смена"],
        ["ФТ-03", "Повторная отметка начала при открытой смене блокируется"],
        ["ФТ-04", "Отметка окончания работы; расчёт времени за вычетом перерывов"],
        ["ФТ-05", "Перерывы с причиной, одновременно допускается только один перерыв"],
        ["ФТ-06", "Смену нельзя закрыть при активном перерыве"],
        ["ФТ-07", "Комментарий при открытии, закрытии и корректировке смены"],
        ["ФТ-08", "Отчёт за период по отделу: строки «сотрудник – день» и итоги"],
        ["ФТ-09", "Экспорт отчёта в CSV (разделитель «;», UTF-8 с BOM)"],
        ["ФТ-10", "Список сотрудников отдела с текущим статусом"],
        ["ФТ-11", "Корректировка смены руководителем с фиксацией «до и после»"],
        ["ФТ-12", "Журнал изменений по всем значимым действиям"],
    ], widths=[2.2, 14.3], font_size=10.5)
    para(doc, "Нефункциональные требования: валидация времени и периодов, защита от повторной "
              "отметки на уровне сервиса и базы данных, хеширование паролей, отсутствие внешних "
              "сервисов, автотесты с покрытием не ниже 80%, понятные сообщения об ошибках.")
    para(doc, "Критерии приёмки: отметка сохраняется; повторная отметка блокируется; перерыв "
              "уменьшает отработанное время; отчёт совпадает с контрольным расчётом; руководитель "
              "видит только свой отдел; CSV открывается в Excel без настройки; корректировка "
              "отражается в отчёте и журнале; все автотесты и линтер проходят без замечаний.")
    para(doc, "Границы проекта зафиксированы в ТЗ: вне объёма остались отпуска и больничные, "
              "расчёт заработной платы, интеграция с 1С и системами контроля доступа, мобильное "
              "приложение и уведомления. Идеи сверх объёма вынесены в список «после практики».")

    # --- 3. архитектура ---
    heading(doc, "3. Архитектура и модель данных")
    para(doc, "Выбран стек Python 3.11+, Flask 3, SQLite 3 и шаблоны Jinja2. Выбор обоснован "
              "масштабом задачи: один веб-модуль с двумя ролями и пятью страницами не требует "
              "тяжёлого фреймворка и отдельной СУБД, а SQLite поддерживает частичные уникальные "
              "индексы и внешние ключи, что важно для защиты от повторных отметок.")
    para(doc, "Приложение разделено на слои. Веб-слой (web.py) принимает HTTP-запросы, проверяет "
              "сессию и роль, вызывает сервисы и показывает flash-сообщения. Сервисный слой "
              "(shift_service, report_service, auth) содержит бизнес-логику и не зависит от Flask. "
              "Модуль timecalc отвечает за чистые функции расчёта и валидации времени. Слой данных "
              "(db.py) выполняет SQL-выборки через параметризованные запросы.")
    picture(doc, ARCH / "architecture.png", 6.2, "Рисунок 1 – Архитектура веб-модуля")
    para(doc, "Модель данных включает пять таблиц: departments (отделы), users (пользователи с "
              "ролью и хешем пароля), shifts (смены), breaks (перерывы) и audit_log (журнал "
              "изменений). Связи: отдел – пользователи (1:N), пользователь – смены (1:N), "
              "смена – перерывы (1:N), пользователь – записи журнала (1:N).")
    picture(doc, ARCH / "er_model.png", 6.3, "Рисунок 2 – ER-модель базы данных")
    para(doc, "Ключевое проектное решение – частичные уникальные индексы: ux_shifts_one_open "
              "запрещает вторую открытую смену у сотрудника, ux_breaks_one_open – второй активный "
              "перерыв в смене. Даже если проверку в коде обойти, база данных не примет "
              "дублирующую запись. Отработанное время не хранится, а вычисляется: "
              "net = max((окончание – начало) – сумма перерывов, 0); для открытой смены вместо "
              "окончания берётся текущий момент.")
    para(doc, "Время передаётся в сервисы параметром now, что позволяет тестировать сценарии "
              "«рабочий день 09:00–18:00 с обедом 45 минут» без ожидания реального времени.")

    # --- 4. реализация ---
    heading(doc, "4. Реализация веб-модуля")
    para(doc, "Реализация велась по этапам: скелет проекта и схема БД, расчёт времени, смены и "
              "перерывы, вход и роли, отчёт и CSV, корректировка и журнал, демо-данные.")
    para(doc, "Страницы сотрудника. Раздел «Сегодня» показывает статус («Смена не начата», "
              "«Смена открыта с 09:00», «Перерыв с 13:00») и три показателя: прошло с начала "
              "смены, перерывы, отработано. Кнопки меняются по состоянию: «Начать работу», "
              "«Начать перерыв» / «Завершить перерыв», «Завершить работу». Раздел «Мои смены» "
              "выводит смены за период с итогом.")
    para(doc, "Защита от повторной отметки реализована на трёх уровнях: интерфейс не показывает "
              "кнопку начала при открытой смене, сервис open_shift бросает исключение "
              "ShiftAlreadyOpen, база данных отклоняет вставку по уникальному индексу.")
    para(doc, "Страницы руководителя. Отчёт строится за период: строки группируются по сотруднику "
              "и дню, две смены за один день суммируются, выводятся приход, уход, перерывы, "
              "отработано в формате Ч:ММ и в десятичных часах, комментарий и итоги. Открытые смены "
              "считаются на текущий момент и помечаются предупреждением. Экспорт CSV формирует "
              "файл с разделителем «;», кодировкой UTF-8 с BOM и итоговой строкой, что позволяет "
              "открыть его в Excel двойным щелчком.")
    para(doc, "Разграничение доступа. Декоратор role_required не пускает сотрудника в разделы "
              "руководителя, а сервисы корректировки дополнительно проверяют, что смена относится "
              "к отделу руководителя. Попытка открыть чужую смену возвращает отказ.")
    para(doc, "Журнал изменений. Открытие смены, начало и окончание перерыва, закрытие смены и "
              "корректировка пишутся в audit_log с актором, временем и деталями в JSON. Для "
              "корректировки сохраняются значения до и после.")
    para(doc, "Демо-данные. Скрипт seed.py создаёт два отдела, пять пользователей с паролями по "
              "ролям и смены за восемь прошлых рабочих дней с обеденными перерывами, чтобы отчёт "
              "был содержательным сразу после запуска.")

    # --- 5. тестирование ---
    heading(doc, "5. Тестирование и качество")
    para(doc, "Разработан тест-план, описаны 12 тест-кейсов по методу «чёрного ящика» с "
              "граничными значениями, выполнено ручное тестирование, оформлены таблица "
              "результатов и баг-репорты. Классификация кейсов: smoke (основные сценарии), "
              "regression (защита от повторного появления дефектов), граничные значения.")
    table(doc, [
        ["Набор автотестов", "Тестов", "Результат"],
        ["Расчёт времени (test_timecalc.py)", "11", "пройдены"],
        ["Аутентификация и роли (test_auth.py)", "7", "пройдены"],
        ["Смены, перерывы, корректировка (test_shift_service.py)", "21", "пройдены"],
        ["Отчёт и CSV (test_report_service.py)", "11", "пройдены"],
        ["Веб-сценарии (test_web.py)", "23", "пройдены"],
        ["Итого", "73", "73 passed, 0 failed"],
    ], widths=[9.5, 2.5, 4.5], font_size=10.5)
    para(doc, "Покрытие кода тестами составило 89% при пороге CI 80%; статический анализ ruff "
              "замечаний не выявил. Каждый тест работает с временной базой данных, а время "
              "подменяется фиксированным значением, поэтому результаты воспроизводимы.")
    para(doc, "Контрольный расчёт для сверки отчёта за 10–12 марта 2025 года:")
    table(doc, [
        ["Сотрудник", "Дата", "Приход", "Уход", "Перерывы, мин", "Отработано"],
        ["Орлова М. С.", "10.03.2025", "09:00", "17:00", "30", "7:30"],
        ["Орлова М. С.", "12.03.2025", "09:00", "открыта", "15", "0:45"],
        ["Смирнов И. В.", "10.03.2025", "09:00", "18:00", "45", "8:15"],
        ["Смирнов И. В.", "11.03.2025", "09:00", "17:00", "0", "7:00"],
        ["Итого", "", "", "", "90", "23:30 (23,50 ч)"],
    ], widths=[3.4, 2.5, 1.7, 2.0, 2.6, 3.0], font_size=10)
    para(doc, "Ручной подсчёт: 450 + 45 + 495 + 420 = 1410 минут, или 23,5 часа. Показатели "
              "отчёта совпали с контрольным расчётом.")
    para(doc, "В ходе работы найдено и исправлено четыре дефекта: падение страницы «Сегодня» "
              "после закрытия смены, ошибка шаблона из-за неверно объявленного фильтра ролей, "
              "повторное исключение при некорректном периоде отчёта и ошибка инициализации БД из-за "
              "комментария в файле схемы. На каждый дефект оформлен баг-репорт и добавлен "
              "автотест.")

    # --- 6. результаты ---
    heading(doc, "6. Результаты и выводы")
    para(doc, "Результат практики – работающий прототип веб-модуля учёта рабочего времени, "
              "документация и репозиторий Git с тегами по этапам. Прототип запускается одной "
              "командой, создаёт базу данных с демо-данными и демонстрирует полный сценарий: "
              "сотрудник отмечает приход, перерыв и уход, руководитель строит отчёт за период, "
              "выгружает CSV, корректирует забытую отметку и видит запись в журнале.")
    para(doc, "Производственная ценность результата: отдел получает инструмент, который "
              "устраняет ручное ведение табеля и даёт руководителю фактическую загрузку "
              "сотрудников за любой период. Пользователи – линейные специалисты отдела и "
              "начальник отдела. Ожидаемый эффект – сокращение времени на подготовку сводки по "
              "часам с нескольких часов в месяц до нескольких минут, прозрачность перерывов и "
              "достоверность данных за счёт журнала изменений.")
    para(doc, "В ходе практики сформированы компетенции ПК 1.2–1.4: разработка модулей "
              "программного обеспечения, проектирование и оптимизация интерфейса, отладка и "
              "тестирование. Освоены анализ требований, проектирование схемы данных, работа с "
              "Flask и SQLite, автоматизированное тестирование, оформление документации по "
              "стандартам практики.")
    para(doc, "Направления развития после практики: учёт отсутствий и отпусков, миграции схемы "
              "БД, экспорт в формат XLSX, уведомления о незакрытой смене, интеграция с "
              "календарём отдела.")

    # --- источники ---
    heading(doc, "Список использованных источников")
    sources = [
        "Общие указания к прохождению производственной практики по ПМ.01 «Разработка модулей "
        "программного обеспечения для компьютерных систем»: методические указания. – 2025.",
        "Flask Documentation [Электронный ресурс]. – URL: https://flask.palletsprojects.com/ "
        "(дата обращения: 2025).",
        "SQLite Documentation: Partial Indexes [Электронный ресурс]. – URL: "
        "https://www.sqlite.org/partialindex.html (дата обращения: 2025).",
        "Pytest Documentation [Электронный ресурс]. – URL: https://docs.pytest.org/ "
        "(дата обращения: 2025).",
        "Python Software Foundation. hashlib – Secure hashes and message digests [Электронный "
        "ресурс]. – URL: https://docs.python.org/3/library/hashlib.html (дата обращения: 2025).",
        "Документация python-docx и python-pptx [Электронный ресурс]. – URL: "
        "https://python-docx.readthedocs.io/ (дата обращения: 2025).",
    ]
    for i, s in enumerate(sources, 1):
        p = para(doc, f"{i}. {s}", align=WD_ALIGN_PARAGRAPH.LEFT, indent=False)
        p.paragraph_format.left_indent = Cm(0.75)
        p.paragraph_format.first_line_indent = Cm(-0.75)

    # --- приложение А: скриншоты ---
    page_break(doc)
    heading(doc, "Приложение А. Скриншоты интерфейса")
    shots = [
        ("01_login.png", "Рисунок А.1 – Страница входа в систему"),
        ("02_today_empty.png", "Рисунок А.2 – Страница «Сегодня» до начала смены"),
        ("03_today_open.png", "Рисунок А.3 – Смена открыта, показатели рабочего дня"),
        ("04_today_break.png", "Рисунок А.4 – Идёт перерыв"),
        ("05_today_closed.png", "Рисунок А.5 – Смена завершена, итоги дня"),
        ("06_history.png", "Рисунок А.6 – Свои смены за период"),
        ("07_report.png", "Рисунок А.7 – Отчёт руководителя по часам за период"),
        ("08_shift_edit.png", "Рисунок А.8 – Корректировка смены руководителем"),
        ("09_employees.png", "Рисунок А.9 – Сотрудники отдела и текущие статусы"),
        ("10_audit.png", "Рисунок А.10 – Журнал изменений"),
    ]
    for filename, caption in shots:
        path = SCREENS / filename
        if path.exists():
            picture(doc, path, 6.3, caption)

    # --- приложение Б: листинги ---
    page_break(doc)
    heading(doc, "Приложение Б. Фрагменты исходного кода")
    para(doc, "Б.1. Частичные уникальные индексы запрета повторной отметки (schema.sql)", bold=True, indent=False)
    code_block(doc, """CREATE UNIQUE INDEX IF NOT EXISTS ux_shifts_one_open
    ON shifts(user_id) WHERE ended_at IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS ux_breaks_one_open
    ON breaks(shift_id) WHERE ended_at IS NULL;""")
    para(doc, "")
    para(doc, "Б.2. Открытие смены с защитой от повторной отметки (shift_service.py)", bold=True, indent=False)
    code_block(doc, """def open_shift(con, user_id, now=None, comment=""):
    moment = _now(now)
    if db.open_shift_for_user(con, user_id) is not None:
        raise ShiftAlreadyOpen(
            "Смена уже открыта: сначала завершите текущую смену")
    cur = con.execute(
        "INSERT INTO shifts (user_id, work_date, started_at, ended_at,"
        " comment, created_at, updated_at) VALUES (?, ?, ?, NULL, ?, ?, ?)",
        (user_id, moment.strftime("%Y-%m-%d"), fmt_dt(moment),
         (comment or "").strip()[:500], fmt_dt(moment), fmt_dt(moment)))
    shift_id = int(cur.lastrowid)
    _write_audit(con, user_id, "shift.open", "shift", shift_id, moment,
                 {"started_at": fmt_dt(moment)})
    con.commit()
    return db.get_shift(con, shift_id)""")
    para(doc, "")
    para(doc, "Б.3. Расчёт отработанного времени с вычетом перерывов (timecalc.py)", bold=True, indent=False)
    code_block(doc, """def net_minutes(start, end, breaks=None, now=None):
    gross = duration_minutes(start, end)
    moment = now or end
    deducted = break_minutes(breaks or [], moment, start, end)
    return max(gross - deducted, 0)""")
    para(doc, "")
    para(doc, "Б.4. Экспорт отчёта в CSV (report_service.py)", bold=True, indent=False)
    code_block(doc, """def report_to_csv(report):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";", lineterminator="\\r\\n")
    writer.writerow(CSV_HEADER)
    for row in report.rows:
        writer.writerow([
            row.employee, row.position, row.work_date,
            row.first_in, row.last_out, row.break_minutes,
            f"{row.worked_hours:.2f}".replace(".", ","), row.comment])
    writer.writerow([])
    writer.writerow(["ИТОГО", "",
        f"{report.date_from} – {report.date_to}", "", "",
        report.total_break_minutes,
        f"{report.total_hours:.2f}".replace(".", ","), ""])
    return buffer.getvalue()""")
    para(doc, "")
    para(doc, "Полные листинги и история коммитов доступны в репозитории Git (Приложение В).", indent=False)

    # --- приложение В ---
    heading(doc, "Приложение В. Репозиторий Git")
    para(doc, "Проект ведётся в системе контроля версий Git. Локальный репозиторий расположен "
              "в каталоге timetrack, ветка main. Удалённый репозиторий: "
              "https://github.com/<пользователь>/timetrack (адрес уточняется при публикации).",
         indent=False)
    para(doc, "История коммитов по этапам практики:", indent=False)
    table(doc, [
        ["Тег", "Этап", "Содержание коммита"],
        ["v0.1", "I–II", "ТЗ, user stories, WBS, календарный план, архитектура, ER-модель, диаграммы"],
        ["v0.2", "III", "Ядро расчёта времени, смены и перерывы, роли, отчёт и CSV, веб-интерфейс"],
        ["v0.3", "IV", "Тесты (73), тест-план, 12 тест-кейсов, баг-репорты, CI"],
        ["v1.0", "V", "Руководства, отчёт, дневник, презентация, README"],
    ], widths=[1.8, 1.8, 12.9], font_size=10.5)
    para(doc, "Для передачи репозитория без сети подготовлен снимок всех веток и тегов "
              "в одном файле: docs/05_report/timetrack_repo.bundle. Восстановление: "
              "git clone timetrack_repo.bundle timetrack.", indent=False)
    para(doc, "Публикация на GitHub: создать пустой репозиторий timetrack, затем выполнить "
              "git remote add origin https://github.com/<пользователь>/timetrack.git, "
              "git push -u origin main и git push origin --tags.", indent=False)
    para(doc, "Запуск: pip install -e \".[dev]\", затем python run.py; тесты: pytest.", indent=False)

    path = OUT / "Отчёт_по_практике_Учёт_рабочего_времени.docx"
    doc.save(path)
    return path


# --------------------------------------------------------------------------- #
# Дневник
# --------------------------------------------------------------------------- #

DIARY = [
    ("1", "Изучение общих указаний и регламента практики. Согласование темы № 16 с наставником, черновик ТЗ"),
    ("2", "Описание целевой аудитории и сценариев. Составление user stories, фиксация границ проекта и backlog"),
    ("3", "Составление WBS и календарного плана. Оформление отчёта о первом этапе. Согласование ТЗ с наставником"),
    ("4", "Выбор стека (Python, Flask, SQLite), обоснование. Проектирование модели данных, черновик ER-модели"),
    ("5", "Разработка схемы БД: таблицы, связи, частичные уникальные индексы, ограничения целостности"),
    ("6", "Создание репозитория, структуры проекта, .gitignore, CI. Настройка окружения и зависимостей"),
    ("7", "Реализация слоя данных: подключение, инициализация схемы, выборки пользователей и смен"),
    ("8", "Разработка модуля расчёта времени: разбор дат, длительность, вычет перерывов, валидация"),
    ("9", "Реализация смен: открытие, закрытие, защита от повторной отметки на уровне сервиса и БД"),
    ("10", "Реализация перерывов, сводки смены и страницы «Сегодня»"),
    ("11", "Реализация входа, хеширования паролей, ролей и разграничения отделов"),
    ("12", "Отчёт за период, экспорт CSV, корректировка смен, журнал изменений. Демо-данные. Промежуточная демонстрация"),
    ("13", "Составление тест-плана и 12 тест-кейсов, ручное тестирование, таблица результатов"),
    ("14", "Написание unit-тестов и веб-тестов, прогон покрытия, настройка CI"),
    ("15", "Оформление баг-репортов, исправление дефектов, повторный прогон тестов и линтера"),
    ("16", "Подготовка руководства пользователя и руководства программиста, README"),
    ("17", "Оформление отчёта по практике и дневника, подготовка презентации к защите"),
    ("18", "Итоговая проверка, тег v1.0, публичная защита с демонстрацией прототипа"),
]


def build_diary() -> Path:
    doc = new_document()
    heading(doc, "Дневник прохождения производственной практики")
    para(doc, "Студент: ______________________________________, группа ____________.", indent=False)
    para(doc, "Место практики: отдел информационных технологий (условное предприятие «ТехноСервис»).", indent=False)
    para(doc, "ПМ.01 «Разработка модулей программного обеспечения для компьютерных систем», "
              "18 дней, 108 академических часов.", indent=False, space_after=6)
    rows = [["День", "Дата", "Содержание выполненной работы", "Отметка наставника"]]
    for day, content in DIARY:
        rows.append([day, "____", content, ""])
    table(doc, rows, widths=[1.3, 2.2, 10.5, 3.0], font_size=10)
    para(doc, "Наставник практики от предприятия: __________________ / ______________________ /", indent=False, space_before=18)
    para(doc, "Руководитель практики от колледжа: __________________ / ______________________ /", indent=False)
    para(doc, "М.П.", indent=False, space_before=18)
    path = OUT / "Дневник_практики.docx"
    doc.save(path)
    return path


# --------------------------------------------------------------------------- #
# Презентация
# --------------------------------------------------------------------------- #

def build_presentation() -> Path:
    prs = Presentation()
    prs.slide_width = PptxInches(13.333)
    prs.slide_height = PptxInches(7.5)
    blank = prs.slide_layouts[6]
    dark = PptxColor(0x1E, 0x29, 0x3B)
    accent = PptxColor(0x25, 0x63, 0xEB)
    gray = PptxColor(0x47, 0x55, 0x69)

    def add_slide(title, subtitle=None):
        slide = prs.slides.add_slide(blank)
        bar = slide.shapes.add_textbox(PptxInches(0.7), PptxInches(0.4), PptxInches(12), PptxInches(0.9))
        tf = bar.text_frame
        tf.text = title
        tf.paragraphs[0].runs[0].font.size = PptxPt(30)
        tf.paragraphs[0].runs[0].font.bold = True
        tf.paragraphs[0].runs[0].font.color.rgb = dark
        tf.paragraphs[0].runs[0].font.name = "Calibri"
        if subtitle:
            sub = slide.shapes.add_textbox(PptxInches(0.75), PptxInches(1.15), PptxInches(12), PptxInches(0.5))
            stf = sub.text_frame
            stf.text = subtitle
            stf.paragraphs[0].runs[0].font.size = PptxPt(16)
            stf.paragraphs[0].runs[0].font.color.rgb = gray
        return slide

    def add_bullets(slide, items, left=0.8, top=1.8, width=11.8, height=5.0, size=20):
        box = slide.shapes.add_textbox(PptxInches(left), PptxInches(top), PptxInches(width), PptxInches(height))
        tf = box.text_frame
        tf.word_wrap = True
        for i, (text, level) in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = ("• " if level == 0 else "– ") + text if level >= 0 else text
            p.level = max(level, 0)
            p.space_after = PptxPt(8)
            for run in p.runs:
                run.font.size = PptxPt(size if level == 0 else size - 3)
                run.font.name = "Calibri"
                run.font.color.rgb = dark if level == 0 else gray
        return box

    def add_notes(slide, text):
        slide.notes_slide.notes_text_frame.text = text

    # 1. Титульный
    slide = prs.slides.add_slide(blank)
    band = slide.shapes.add_shape(1, 0, 0, prs.slide_width, PptxInches(2.6))
    band.fill.solid()
    band.fill.fore_color.rgb = accent
    band.line.fill.background()
    tb = slide.shapes.add_textbox(PptxInches(0.8), PptxInches(0.55), PptxInches(11.8), PptxInches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.text = "Учёт рабочего времени сотрудников отдела"
    tf.paragraphs[0].runs[0].font.size = PptxPt(40)
    tf.paragraphs[0].runs[0].font.bold = True
    tf.paragraphs[0].runs[0].font.color.rgb = PptxColor(0xFF, 0xFF, 0xFF)
    p = tf.add_paragraph()
    p.text = "Веб-модуль отметки прихода, ухода и отчёта по часам"
    p.runs[0].font.size = PptxPt(20)
    p.runs[0].font.color.rgb = PptxColor(0xDB, 0xEA, 0xFE)

    tb2 = slide.shapes.add_textbox(PptxInches(0.8), PptxInches(3.2), PptxInches(11.8), PptxInches(3.5))
    tf2 = tb2.text_frame
    tf2.word_wrap = True
    lines = [
        "Производственная практика по ПМ.01 «Разработка модулей программного обеспечения для компьютерных систем»",
        "Индивидуальное задание № 16",
        "Выполнил: студент ______________________, группа ________",
        "Наставник: ______________________",
        "Стек: Python 3, Flask, SQLite, Jinja2",
    ]
    for i, line in enumerate(lines):
        p = tf2.paragraphs[0] if i == 0 else tf2.add_paragraph()
        p.text = line
        p.space_after = PptxPt(10)
        p.runs[0].font.size = PptxPt(17)
        p.runs[0].font.color.rgb = dark if i != 4 else gray
    add_notes(slide, "Доклад 7–10 минут. Тема: веб-модуль учёта рабочего времени сотрудников отдела, 18 дней практики, 108 часов.")

    # 2. Проблема и цель
    slide = add_slide("Проблема и цель", "Бизнес-задача отдела информационных технологий")
    add_bullets(slide, [
        ("Проблема: табели ведутся вручную, руководитель не видит фактическую загрузку", 0),
        ("Следствия: ошибки в часах, потеря времени на сводки, непрозрачные перерывы", 0),
        ("Цель: веб-модуль отметки прихода и ухода и отчёта по часам", 0),
        ("Пользователи: сотрудники отдела и руководитель отдела", 0),
        ("Ценность: сводка за период готовится за минуты и совпадает с фактическими отметками", 0),
    ], size=22)
    add_notes(slide, "Показать, какую задачу подразделения решает продукт и кто его пользователь.")

    # 3. Функции
    slide = add_slide("Что умеет модуль", "Требования из индивидуального задания")
    add_bullets(slide, [
        ("Сотрудник: отметка начала и окончания работы, перерывы с причиной, комментарий", 0),
        ("Сотрудник: свои смены за период с итогом", 0),
        ("Руководитель: отчёт по часам за период только по своему отделу", 0),
        ("Руководитель: экспорт в CSV для Excel, корректировка смен, журнал изменений", 0),
        ("Защита: повторная отметка блокируется, время валидируется, изменения журналируются", 0),
        ("Роли: «Сотрудник» и «Руководитель», вход по логину и паролю", 0),
    ], size=20)
    add_notes(slide, "Перечислить функции, затем перейти к архитектуре.")

    # 4. Архитектура
    slide = add_slide("Архитектура", "Flask, SQLite, шаблоны Jinja2, разделение на слои")
    slide.shapes.add_picture(str(ARCH / "architecture.png"), PptxInches(0.55), PptxInches(1.6), height=PptxInches(5.5))
    add_notes(slide, "Веб-слой, сервисный слой, чистый расчёт времени, слой данных, SQLite.")

    # 5. Модель данных
    slide = add_slide("Модель данных", "Пять таблиц и частичные уникальные индексы")
    slide.shapes.add_picture(str(ARCH / "er_model.png"), PptxInches(0.55), PptxInches(1.7), width=PptxInches(12.2))
    add_notes(slide, "departments, users, shifts, breaks, audit_log. Индекс ux_shifts_one_open не даёт открыть вторую смену.")

    # 6. Ключевые решения
    slide = add_slide("Как закрыты ключевые требования", "Защита от повторной отметки и расчёт времени")
    add_bullets(slide, [
        ("Антиповтор на трёх уровнях: интерфейс, сервис ShiftAlreadyOpen, уникальный индекс БД", 0),
        ("Расчёт: отработано = (уход – приход) – перерывы, не меньше нуля", 0),
        ("Валидация: уход позже прихода, перерыв внутри смены, период не перевёрнут, до 366 дней", 0),
        ("Роли: сотрудник не попадает в разделы руководителя, чужой отдел закрыт", 0),
        ("Журнал: открытие, перерывы, закрытие, корректировка с деталями «до и после»", 0),
        ("Пароли: PBKDF2-SHA256, 120 000 итераций, случайная соль", 0),
    ], size=19)
    add_notes(slide, "Пояснить, что защита дублируется на уровне БД.")

    # 7. Демонстрация: страница сотрудника
    slide = add_slide("Демонстрация: рабочий день сотрудника", "Смена открыта, идут перерывы, показатели считаются на лету")
    slide.shapes.add_picture(str(SCREENS / "03_today_open.png"), PptxInches(0.7), PptxInches(1.7), height=PptxInches(5.3))
    slide.shapes.add_picture(str(SCREENS / "04_today_break.png"), PptxInches(7.0), PptxInches(1.7), height=PptxInches(5.3))
    add_notes(slide, "Показать нажатия: начать работу, начать и завершить перерыв, завершить работу.")

    # 8. Демонстрация: отчёт
    slide = add_slide("Демонстрация: отчёт руководителя", "Строки «сотрудник – день», итоги, экспорт CSV, корректировка")
    slide.shapes.add_picture(str(SCREENS / "07_report.png"), PptxInches(0.7), PptxInches(1.6), height=PptxInches(5.5))
    add_bullets(slide, [
        ("Итог за период в Ч:ММ и в часах", 0),
        ("Открытые смены считаются на сейчас", 0),
        ("CSV: «;», UTF-8 с BOM, строка ИТОГО", 0),
        ("Корректировка → журнал изменений", 0),
    ], left=8.3, top=1.9, width=4.6, height=4.5, size=17)
    add_notes(slide, "Продемонстрировать выгрузку CSV и запись shift.correct в журнале.")

    # 9. Тестирование
    slide = add_slide("Тестирование и качество", "Автотесты, ручные кейсы, баг-репорты")
    add_bullets(slide, [
        ("73 автотеста: timecalc 11, auth 7, смены 21, отчёт 11, веб 23 – все пройдены", 0),
        ("Покрытие 89% при пороге CI 80%, ruff без замечаний", 0),
        ("12 ручных тест-кейсов: smoke, regression, граничные значения – 12 из 12", 0),
        ("Контрольный расчёт: 1410 минут = 23:30, совпал с отчётом", 0),
        ("4 дефекта найдены и исправлены: падение страницы, фильтр ролей, период отчёта, схема БД", 0),
        ("CI: GitHub Actions, ruff + pytest с порогом покрытия", 0),
    ], size=19)
    add_notes(slide, "Назвать ключевые кейсы: повторная отметка, двойной перерыв, чужой отдел, перевёрнутый период.")

    # 10. Итоги
    slide = add_slide("Результаты и выводы", "Производственная ценность результата")
    add_bullets(slide, [
        ("Работающий прототип: запуск одной командой, демо-данные, 10 экранов", 0),
        ("Документация: ТЗ, user stories, WBS, архитектура, ER, тест-план, руководства", 0),
        ("Репозиторий Git с тегами по этапам: v0.1, v0.2, v0.3, v1.0", 0),
        ("Эффект для отдела: сводка по часам за минуты вместо ручного табеля", 0),
        ("Компетенции ПК 1.2–1.4: разработка, интерфейс, отладка и тестирование", 0),
        ("Развитие: отпуска, миграции БД, XLSX, уведомления о незакрытой смене", 0),
        ("Спасибо за внимание! Вопросы?", 0),
    ], size=20)
    add_notes(slide, "Завершить фразой о производственной ценности и пригласить к вопросам.")

    path = OUT / "Презентация_Учёт_рабочего_времени.pptx"
    prs.save(path)
    return path


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    print("Отчёт:", build_report())
    print("Дневник:", build_diary())
    print("Презентация:", build_presentation())
