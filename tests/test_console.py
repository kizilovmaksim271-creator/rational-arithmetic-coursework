"""Проверка консольного приложения: сценарии подаются на стандартный ввод,
в выводе ищутся ожидаемые строки (в заданном порядке).


Запуск из корня проекта: python tests/test_console.py
"""


import os
import re
import subprocess
import sys
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
CANDIDATES = [PROJECT_DIR / "app.exe", PROJECT_DIR / "build" / "app.exe",
              PROJECT_DIR / "build" / "app"]


# (название, ввод, ожидаемые строки вывода по порядку)
SCENARIOS = [
    ("Сложение 1/6 + 1/4", "1\n1/6\n1/4\n0\n",
     ["Результат: 5/12", "Вещественный эквивалент: 0.41666666666666669",
      "В double: 0.41666666666666663", "Расхождение: 5.55e-17"]),
    ("Ввод парой чисел", "1\n1 2\n1 3\n0\n", ["Результат: 5/6"]),
    ("Вычитание", "2\n3/4\n5/6\n0\n", ["Результат: -1/12"]),
    ("Умножение", "3\n-2/3\n9/10\n0\n", ["Результат: -3/5"]),
    ("Деление", "4\n2/5\n4/15\n0\n", ["Результат: 3/2"]),
    ("Сравнение", "5\n-2/3\n-3/4\n5\n3/4\n6/8\n5\n1/3\n1/2\n0\n",
     ["Первое число больше второго.", "Числа равны.", "Первое число меньше второго."]),
    ("Корень из 2", "6\n2\n1/1000\n0\n",
     ["Результат: 665857/470832", "sqrt: 1.4142135623730951", "Расхождение: 1.59e-12"]),
    ("Деление на ноль", "4\n1/2\n0/5\n0\n", ["Ошибка данных: деление на ноль."]),
    ("Нулевой знаменатель и продолжение работы", "1\n1/0\n1\n1/2\n1/3\n0\n",
     ["Ошибка данных: нулевой знаменатель.", "Результат: 5/6"]),
    ("Неверный пункт меню", "9\nabc\n0\n",
     ["Нет такого пункта меню.", "Нет такого пункта меню."]),
    ("Неверный формат", "1\n1.5\n0\n", ["Ошибка данных: неверный формат числа."]),
    ("Корень: eps = 0", "6\n4\n0\n0\n", ["Ошибка данных: точность должна быть положительной."]),
    ("Конец ввода без пункта 0", "1\n1/2\n1/2\n", ["Результат: 1/1"]),
]



def find_app():
    existing = [path for path in CANDIDATES if path.is_file()]
    return existing[0] if existing else None



def run_app(app_path, input_text):
    completed = subprocess.run([str(app_path)], input=input_text.encode("utf-8"),
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    text = completed.stdout.decode("utf-8", errors="replace")
    # Windows (MinGW) печатает порядок числа тремя цифрами (e-017); приводим к виду e-17
    text = re.sub(r"e([+-])0+(\d)", r"e\1\2", text)
    return completed.returncode, text



def lines_in_order(output, expected_lines):
    position = 0
    missing = None
    for line in expected_lines:
        found = output.find(line, position)
        if found < 0 and missing is None:
            missing = line
        position = found + len(line) if found >= 0 else position
    return missing



def main():
    app_path = find_app()
    total = passed = 0
    if app_path is None:
        print("[FAIL] Не найден исполняемый файл консольного приложения: соберите проект")
        total = 1
    else:
        print("Приложение: %s" % app_path)
        for name, input_text, expected_lines in SCENARIOS:
            exit_code, output = run_app(app_path, input_text)
            missing = lines_in_order(output, expected_lines)
            is_passed = missing is None and exit_code == 0
            total += 1
            passed += is_passed
            print("[%s] %s | вход: %s | ожидается: %s | получено: %s"
                  % ("PASS" if is_passed else "FAIL", name, input_text.replace("\n", "⏎"),
                     "; ".join(expected_lines),
                     "все строки найдены, код завершения 0" if is_passed
                     else "нет строки «%s», код %d" % (missing, exit_code)))
    print("Total: %d\nPassed: %d\nFailed: %d" % (total, passed, total - passed))
    return 0 if passed == total else 1



if __name__ == "__main__":
    sys.exit(main())