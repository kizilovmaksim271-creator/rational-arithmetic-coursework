"""Проверка графической оболочки.

1. Сценарии таблицы 3.1 выполняются функцией gui.calculate — той же, что
   вызывает окно при нажатии «Вычислить», — с реальной библиотекой на Си.
   Ожидаемый вывод вычислен независимо (fractions.Fraction и float в Python).
2. Разбор строки split_fraction и сообщения format_status.
3. Если доступен tkinter и экран, создаётся настоящее окно: поля заполняются,
   нажимается «Вычислить», проверяется текст результата и строки состояния.
   Без tkinter эта часть помечается SKIP и в число пройденных не входит.

Запуск из корня проекта: python tests/test_gui.py
"""

import sys
import time
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "gui"))

import gui  # noqa: E402
import rational_lib  # noqa: E402
from rational_lib import RationalError, RationalStatus  # noqa: E402

BIG_155 = "1" + "0" * 155
X7 = ("4946041176255201878775086487573351061418968498177/"
      "3497379255757941172020851852070562919437964212608")

# (сценарий, [(операция, первое поле, второе поле)], ожидаемый вывод окна)
SCENARIOS = [
    ("1. Сложение: строкой", [("add", "1/2", "1/3")],
     "Результат: 5/6 | Вещественный эквивалент: 0.83333333333333337 | "
     "В double: 0.83333333333333326 | Расхождение: 1.11e-16"),
    ("1. Сложение: парой чисел", [("add", "1 2", "1 3")],
     "Результат: 5/6 | Вещественный эквивалент: 0.83333333333333337 | "
     "В double: 0.83333333333333326 | Расхождение: 1.11e-16"),
    ("1. Сложение: сокращение", [("add", "2/4", "1/2")],
     "Результат: 1/1 | Вещественный эквивалент: 1 | В double: 1 | Расхождение: 0"),
    ("2. Нулевой и отрицательные операнды", [("add", "0/-25", "6/-8"), ("add", "-1/2", "1/3")],
     "Результат: -3/4 | Вещественный эквивалент: -0.75 | В double: -0.75 | Расхождение: 0"
     " || Результат: -1/6 | Вещественный эквивалент: -0.16666666666666666 | "
     "В double: -0.16666666666666669 | Расхождение: 2.78e-17"),
    ("3. Вычитание", [("sub", "3/4", "5/6"), ("sub", "1/2", "1/2")],
     "Результат: -1/12 | Вещественный эквивалент: -0.083333333333333329 | "
     "В double: -0.08333333333333337 | Расхождение: 4.16e-17"
     " || Результат: 0/1 | Вещественный эквивалент: 0 | В double: 0 | Расхождение: 0"),
    ("4. Умножение; числа больше long long",
     [("mul", "-2/3", "9/10"), ("mul", "4000000000", "4000000000")],
     "Результат: -3/5 | Вещественный эквивалент: -0.59999999999999998 | "
     "В double: -0.59999999999999998 | Расхождение: 0"
     " || Результат: 16000000000000000000/1 | Вещественный эквивалент: 1.6e+19 | "
     "В double: 1.6e+19 | Расхождение: 0"),
    ("5. Деление", [("div", "2/5", "4/15"), ("div", "1/2", "-1/4")],
     "Результат: 3/2 | Вещественный эквивалент: 1.5 | В double: 1.5 | "
     "Расхождение: 0"
     " || Результат: -2/1 | Вещественный эквивалент: -2 | В double: -2 | Расхождение: 0"),
    ("6. Сравнение", [("compare", "-2/3", "-3/4"), ("compare", "3/4", "6/8"),
                      ("compare", "1/3", "1/2")],
     "Первое число больше второго. || Числа равны. || Первое число меньше второго."),
    ("7. Точность сложения", [("add", "1/10", "1/5")],
     "Результат: 3/10 | Вещественный эквивалент: 0.29999999999999999 | "
     "В double: 0.30000000000000004 | Расхождение: 5.55e-17"),
    ("8. Вычитание близких величин", [("sub", "10000000000000001/10000000000000000", "1")],
     "Результат: 1/10000000000000000 | Вещественный эквивалент: 9.9999999999999998e-17 | "
     "В double: 0 | Расхождение: 1e-16"),
    ("9. Корень из 2, eps = 1/1000", [("sqrt", "2", "1/1000")],
     "Результат: 665857/470832 | Вещественный эквивалент: 1.4142135623746899 | "
     "sqrt: 1.4142135623730951 | Расхождение: 1.59e-12"),
    ("10. Корень из 1/4, eps = 1/1000", [("sqrt", "1/4", "1/1000")],
     "Результат: 21523361/43046720 | Вещественный эквивалент: 0.50000002323057369 | "
     "sqrt: 0.5 | Расхождение: 2.32e-08"),
    ("11. Корень из 0 и из 1", [("sqrt", "0", "1/10"), ("sqrt", "1", "1/1000")],
     "Результат: 0/1 | Вещественный эквивалент: 0 | sqrt: 0 | Расхождение: 0"
     " || Результат: 1/1 | Вещественный эквивалент: 1 | sqrt: 1 | Расхождение: 0"),
    ("12. Корень из 2, eps = 10^-30", [("sqrt", "2", "1/1" + "0" * 30)],
     "Результат: " + X7 + " | Вещественный эквивалент: 1.4142135623730951 | "
     "sqrt: 1.4142135623730951 | Расхождение: 0"),
    ("13. Нулевой знаменатель", [("add", "1/0", "")],
     "Ошибка данных: нулевой знаменатель."),
    ("14. Деление на ноль", [("div", "1/2", "0/5")], "Ошибка данных: деление на ноль."),
    ("15. Корень из отрицательного числа", [("sqrt", "-4", "1/1000")],
     "Ошибка данных: корень из отрицательного числа."),
    ("16. Некорректная точность", [("sqrt", "4", "0"), ("sqrt", "4", "-1/5")],
     "Ошибка данных: точность должна быть положительной. || "
     "Ошибка данных: точность должна быть положительной."),
    ("17. Неверный формат ввода", [("add", "1 2 3", ""), ("add", "1/abc", ""),
                                   ("add", "1.5", ""), ("add", "", "")],
     " || ".join(["Ошибка данных: неверный формат числа."] * 4)),
    ("18. Работа после ошибки", [("add", "1/0", "1/2"), ("add", "1/2", "1/3")],
     "Ошибка данных: нулевой знаменатель. || Результат: 5/6 | "
     "Вещественный эквивалент: 0.83333333333333337 | В double: 0.83333333333333326 | "
     "Расхождение: 1.11e-16"),
    ("19. Значение, не представимое в double", [("mul", BIG_155, BIG_155)],
     "Результат: 1" + "0" * 310 + "/1 | "
     "Вещественный эквивалент недоступен: превышен допустимый размер или диапазон."),
]

counters = {"total": 0, "passed": 0, "skipped": 0}


def report(name, input_text, expected, actual):
    is_passed = expected == actual
    counters["total"] += 1
    counters["passed"] += is_passed
    print("[%s] %s | вход: %s | ожидается: %s | получено: %s"
          % ("PASS" if is_passed else "FAIL", name, input_text, expected, actual))


def window_output(library, operation, first_text, second_text):
    """То, что окно покажет: строки результата или текст строки состояния."""
    try:
        text = " | ".join(gui.calculate(library, operation, first_text, second_text))
    except RationalError as error:
        text = gui.format_status(library, error.status)
    return text


def shorten(text, limit=160):
    return text if len(text) <= limit else text[:70] + " … " + text[-70:]


def check_scenarios(library):
    for title, runs, expected in SCENARIOS:
        actual = " || ".join(window_output(library, *one_run) for one_run in runs)
        inputs = "; ".join("%s(%s, %s)" % (operation, shorten(first) or "''",
                                           shorten(second) or "''")
                           for operation, first, second in runs)
        report("Сценарий " + title, inputs, shorten(expected, 400), shorten(actual, 400))


def check_helpers(library):
    split_cases = [("  3/4 ", (0, "3", "4")), ("3 4", (0, "3", "4")), ("-7", (0, "-7", "1")),
                   ("1 2 3", (int(RationalStatus.RAT_ERR_INVALID_FORMAT), "1", "2 3")),
                   ("5 / 6", (0, "5", "6"))]
    for text, expected in split_cases:
        status, numerator, denominator = rational_lib.split_fraction(text)
        report("split_fraction", repr(text), str(expected),
               str((int(status), numerator, denominator)))
    expected_messages = {
        RationalStatus.RAT_ERR_ZERO_DENOM: "Ошибка данных: нулевой знаменатель.",
        RationalStatus.RAT_ERR_MEMORY_ALLOC: "Системная ошибка: недостаточно динамической памяти.",
        RationalStatus.RAT_ERR_OVERFLOW: "Системная ошибка: превышен допустимый размер или диапазон.",
        RationalStatus.RAT_ERR_NULL_PTR: "Системная ошибка: нулевой указатель.",
        42: "Неизвестный код состояния: 42.",
    }
    for status, expected in expected_messages.items():
        report("format_status", str(int(status)), expected, gui.format_status(library, status))
    report("освобождение памяти оболочкой", "memtrack_live_bytes() после сценариев", "0",
           str(library.live_bytes()))


def run_window_until_done(root, application, timeout_seconds=60):
    deadline = time.monotonic() + timeout_seconds
    root.update()
    while application.runner.busy and time.monotonic() < deadline:
        root.update()
        time.sleep(0.01)
    root.update()


def check_window():
    """Настоящее окно tkinter: ввод, нажатие «Вычислить», чтение результата."""
    if gui.tk is None:
        counters["skipped"] += 1
        print("[SKIP] Окно tkinter: модуль tkinter недоступен в этой среде")
        return
    try:
        root = gui.tk.Tk()
    except gui.tk.TclError as error:
        counters["skipped"] += 1
        print("[SKIP] Окно tkinter: нет экрана (%s)" % error)
        return
    application = gui.RationalApp(root)
    window_cases = [("add", "1/10", "1/5", "Результат: 3/10", "Готово."),
                    ("sqrt", "2", "1/1000", "Результат: 665857/470832", "Готово."),
                    ("div", "1/2", "0/5", "", "Ошибка данных: деление на ноль.")]
    for operation, first_text, second_text, expected_first_line, expected_status in window_cases:
        application.operation.set(operation)
        application._update_labels()
        application.first_entry.delete(0, "end")
        application.first_entry.insert(0, first_text)
        application.second_entry.delete(0, "end")
        application.second_entry.insert(0, second_text)
        application._on_calculate()
        run_window_until_done(root, application)
        first_line = application.result_box.get("1.0", "2.0").strip()
        report("Окно: %s" % operation, "%s, %s" % (first_text, second_text),
               "%s / %s" % (expected_first_line, expected_status),
               "%s / %s" % (first_line, application.status_text.get()))
    root.destroy()


def main():
    library = rational_lib.RationalLibrary()
    print("Библиотека: %s" % library.path)
    check_scenarios(library)
    check_helpers(library)
    check_window()
    failed = counters["total"] - counters["passed"]
    print("Total: %d\nPassed: %d\nFailed: %d\nSkipped: %d"
          % (counters["total"], counters["passed"], failed, counters["skipped"]))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
