"""Снятие скриншотов интерфейса через headless Chromium (Playwright).

Запуск: сначала сервер (`python run.py` на порту из TT_PORT), затем
`python scripts/screenshots.py http://127.0.0.1:5066`.
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "docs" / "05_report" / "screens"


def main(base_url: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-sandbox"])
        ctx = browser.new_context(viewport={"width": 1280, "height": 860}, locale="ru-RU")
        page = ctx.new_page()

        page.goto(f"{base_url}/login")
        page.screenshot(path=OUT / "01_login.png")

        page.fill("input[name=login]", "smirnov")
        page.fill("input[name=password]", "employee123")
        page.click("button[type=submit]")
        page.wait_for_load_state("networkidle")
        page.screenshot(path=OUT / "02_today_empty.png", full_page=True)

        page.fill("input[name=comment]", "Плановые задачи на день")
        page.click("button:has-text('Начать работу')")
        page.wait_for_load_state("networkidle")
        page.screenshot(path=OUT / "03_today_open.png", full_page=True)

        page.fill("input[name=reason]", "Обед")
        page.click("button:has-text('Начать перерыв')")
        page.wait_for_load_state("networkidle")
        page.screenshot(path=OUT / "04_today_break.png", full_page=True)

        page.click("button:has-text('Завершить перерыв')")
        page.wait_for_load_state("networkidle")
        page.click("button:has-text('Завершить работу')")
        page.wait_for_load_state("networkidle")
        page.screenshot(path=OUT / "05_today_closed.png", full_page=True)

        page.goto(f"{base_url}/history")
        page.screenshot(path=OUT / "06_history.png", full_page=True)
        ctx.close()

        mgr = browser.new_context(viewport={"width": 1400, "height": 900}, locale="ru-RU")
        page = mgr.new_page()
        page.goto(f"{base_url}/login")
        page.fill("input[name=login]", "kuznetsov")
        page.fill("input[name=password]", "manager123")
        page.click("button[type=submit]")
        page.wait_for_load_state("networkidle")

        page.goto(f"{base_url}/report")
        page.screenshot(path=OUT / "07_report.png", full_page=True)

        edit = page.locator("a:has-text('Исправить')").first
        if edit.count() > 0:
            edit.click()
            page.wait_for_load_state("networkidle")
            page.screenshot(path=OUT / "08_shift_edit.png", full_page=True)

        page.goto(f"{base_url}/employees")
        page.screenshot(path=OUT / "09_employees.png", full_page=True)

        page.goto(f"{base_url}/audit")
        page.screenshot(path=OUT / "10_audit.png", full_page=True)
        mgr.close()
        browser.close()
    print("Скриншоты сохранены в", OUT)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5066")
