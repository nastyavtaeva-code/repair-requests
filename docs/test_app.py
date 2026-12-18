#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Автоматическое тестирование веб-приложения «Учёт заявок на ремонт оборудования».

Запуск:  python3 test_app.py  (нужен пакет playwright и установленный chromium)

Проверяются: добавление заявки, валидация (пустые поля, короткое описание),
сохранение в localStorage после перезагрузки, поиск, фильтр по приоритету,
смена статуса New/Done, удаление, граничные случаи (пробелы, XSS-строка),
отсутствие ошибок в консоли.
"""

import json
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

APP_URL = "http://127.0.0.1:8021/index.html"
PASSED, FAILED = [], []


def check(name, condition, details=""):
    if condition:
        PASSED.append(name)
        print(f"  PASS  {name}")
    else:
        FAILED.append((name, details))
        print(f"  FAIL  {name}  {details}")


def make_request(page, title, description, priority="medium"):
    page.fill("#title", title)
    page.fill("#description", description)
    page.select_option("#priority", priority)
    page.click("button[type=submit]")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()

        console_errors = []
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: console_errors.append(str(e)))

        page.goto(APP_URL)
        page.evaluate("localStorage.clear()")
        page.reload()

        print("TC-01. Пустая форма: оба поля обязательны")
        page.click("button[type=submit]")
        check("ошибка под заголовком", page.inner_text("#title-error") == "Введите заголовок заявки.")
        check("ошибка под описанием", page.inner_text("#description-error") == "Введите описание неисправности.")
        check("заявка не добавлена", page.locator(".request-item").count() == 0)

        print("TC-02. Только заголовок, описание пустое")
        page.fill("#title", "Тест")
        page.click("button[type=submit]")
        check("ошибка описания показана", "Введите описание" in page.inner_text("#description-error"))
        check("заявка не добавлена", page.locator(".request-item").count() == 0)

        print("TC-03. Описание короче 10 символов")
        page.fill("#description", "  123456789  ")  # 9 символов после trim
        page.click("button[type=submit]")
        check("сообщение о минимальной длине",
              page.inner_text("#description-error") == "Описание должно содержать не менее 10 символов.")
        check("заявка не добавлена", page.locator(".request-item").count() == 0)

        print("TC-04. Пробелы в заголовке считаются пустым полем")
        page.fill("#title", "     ")
        page.fill("#description", "Достаточно длинное описание неисправности")
        page.click("button[type=submit]")
        check("ошибка заголовка", page.inner_text("#title-error") == "Введите заголовок заявки.")

        print("TC-05. Корректное добавление заявки; ошибка исчезает при вводе")
        page.fill("#title", "Не включается монитор")
        page.fill("#description", "Монитор в кабинете 214 не подаёт признаков жизни после отключения света")
        page.select_option("#priority", "high")
        page.click("button[type=submit]")
        check("заявка появилась", page.locator(".request-item").count() == 1)
        check("заголовок отображается", page.inner_text(".item-title") == "Не включается монитор")
        check("бейдж приоритета «Высокий»", page.inner_text(".badge-high") == "Высокий")
        check("бейдж статуса «Новая»", page.inner_text(".badge-new") == "Новая")
        check("форма очищена", page.input_value("#title") == "" and page.input_value("#description") == "")
        check("приоритет сброшен на «Средний»", page.input_value("#priority") == "medium")
        check("счётчик: всего 1", "Всего: 1" in page.inner_text("#stats"))

        print("TC-06. Добавление ещё двух заявок с разными приоритетами")
        make_request(page, "Замена картриджа в принтере", "Принтер HP LaserJet выдаёт ошибку тонера, нужна замена картриджа", "medium")
        make_request(page, "Скрипит вентилятор ноутбука", "Ноутбук шумит при работе, требуется чистка системы охлаждения", "low")
        check("всего 3 заявки", page.locator(".request-item").count() == 3)
        check("порядок: новые сверху", page.locator(".item-title").first.inner_text() == "Скрипит вентилятор ноутбука")

        print("TC-07. Данные сохраняются в localStorage и переживают перезагрузку")
        stored = json.loads(page.evaluate("localStorage.getItem('repairRequests')"))
        check("в localStorage 3 записи", len(stored) == 3)
        check("структура Request: id, title, description, priority, status, createdAt",
              all(set(r.keys()) == {"id", "title", "description", "priority", "status", "createdAt"} for r in stored))
        page.reload()
        check("после перезагрузки 3 заявки", page.locator(".request-item").count() == 3)

        print("TC-08. Поиск по заголовку (регистронезависимый)")
        page.fill("#search", "ПРИНТЕР")
        check("найдена 1 заявка", page.locator(".request-item").count() == 1)
        check("найден принтер", "картриджа" in page.inner_text(".item-title").lower())

        print("TC-09. Поиск без совпадений")
        page.fill("#search", "ксерокс")
        check("список пуст", page.locator(".request-item").count() == 0)
        check("показано сообщение", page.inner_text("#empty-state") == "По заданным условиям заявок не найдено.")
        page.fill("#search", "")

        print("TC-10. Фильтрация по приоритету")
        page.select_option("#filter", "high")
        check("только «Высокий»: 1 заявка", page.locator(".request-item").count() == 1)
        check("это монитор", page.inner_text(".item-title") == "Не включается монитор")
        page.select_option("#filter", "low")
        check("только «Низкий»: 1 заявка", page.locator(".request-item").count() == 1)
        page.select_option("#filter", "medium")
        check("только «Средний»: 1 заявка", page.locator(".request-item").count() == 1)
        page.select_option("#filter", "all")
        check("«Все приоритеты»: 3 заявки", page.locator(".request-item").count() == 3)

        print("TC-11. Поиск + фильтр одновременно")
        page.fill("#search", "вентилятор")
        page.select_option("#filter", "high")
        check("комбинация даёт 0", page.locator(".request-item").count() == 0)
        page.select_option("#filter", "all")
        page.fill("#search", "")

        print("TC-12. Смена статуса New → Done → New")
        first = page.locator(".request-item").first
        title_before = first.locator(".item-title").inner_text()
        first.locator("button", has_text="Отметить выполненной").click()
        first = page.locator(".request-item").first
        check("статус «Выполнена»", first.locator(".badge-done").count() == 1)
        check("класс is-done", "is-done" in first.get_attribute("class"))
        check("кнопка «Вернуть в работу»", first.locator("button", has_text="Вернуть в работу").count() == 1)
        check("счётчик выполнено: 1", "выполнено: 1" in page.inner_text("#stats"))
        page.reload()
        first = page.locator(".request-item").first
        check("статус сохранился после перезагрузки", first.locator(".badge-done").count() == 1)
        first.locator("button", has_text="Вернуть в работу").click()
        check("статус снова «Новая»", page.locator(".request-item").first.locator(".badge-new").count() == 1)

        print("TC-13. Удаление записи")
        page.locator(".request-item").first.locator("button", has_text="Удалить").click()
        check("осталось 2 заявки", page.locator(".request-item").count() == 2)
        stored = json.loads(page.evaluate("localStorage.getItem('repairRequests')"))
        check("в localStorage тоже 2", len(stored) == 2)
        check("удалена именно выбранная", all(r["title"] != title_before for r in stored))

        print("TC-14. XSS-безопасность: HTML в полях выводится как текст")
        make_request(page, "<img src=x onerror=alert(1)>", "Описание с тегом <b>жирный</b> и ещё текстом", "low")
        check("тег не исполнился, показан текстом", page.locator(".item-title").first.inner_text() == "<img src=x onerror=alert(1)>")
        check("жирный тег не создан", page.locator(".request-item b").count() == 0)

        print("TC-15. Граница длины описания: ровно 10 символов — допустимо")
        make_request(page, "Ровно 10 символов", "1234567890", "medium")
        check("заявка добавлена", page.locator(".request-item").count() == 4)

        print("TC-16. Повреждённые данные в localStorage не ломают приложение")
        page.evaluate("localStorage.setItem('repairRequests', '{битый JSON')")
        page.reload()
        check("приложение запустилось с пустым списком", page.locator(".request-item").count() == 0)
        check("показано пустое состояние", page.locator("#empty-state").is_visible())

        print("TC-17. Консоль браузера без ошибок")
        check("ошибок в консоли нет", len(console_errors) == 0, "; ".join(console_errors[:3]))

        print("TC-18. Массив неверной схемы в localStorage ([1,2,3]) не ломает приложение")
        page.evaluate("localStorage.setItem('repairRequests', '[1,2,3]')")
        page.reload()
        make_request(page, "Заявка после сброса", "Проверка работы формы после отбрасывания неверных данных", "medium")
        check("неверный массив отброшен, новая заявка добавлена", page.locator(".request-item").count() == 1)

        browser.close()

    print("\n" + "=" * 60)
    print(f"ИТОГО: пройдено {len(PASSED)}, провалено {len(FAILED)}")
    if FAILED:
        for name, det in FAILED:
            print("  ПРОВАЛ:", name, det)
        sys.exit(1)


if __name__ == "__main__":
    main()
