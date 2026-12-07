"""Запуск всех автоматических тестов одной командой; логи — в results/.

Перед запуском соберите проект (build.bat в Windows, make в Linux).
Запуск из корня проекта: python scripts/run_all_tests.py
Код возврата 0 — все проверки пройдены.
"""

import re
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = PROJECT_DIR / "results"
TEST_BINARIES = [PROJECT_DIR / "tests.exe", PROJECT_DIR / "build" / "tests.exe",
                 PROJECT_DIR / "build" / "tests"]


def find_test_binary():
    existing = [path for path in TEST_BINARIES if path.is_file()]
    return existing[0] if existing else None


def run_suite(title, command, log_name):
    """Запускает набор тестов, сохраняет лог и возвращает строку итога."""
    try:
        completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   cwd=str(PROJECT_DIR), timeout=1800)
        output = completed.stdout.decode("utf-8", errors="replace")
        exit_code = completed.returncode
    except (OSError, subprocess.TimeoutExpired) as error:
        output, exit_code = "Не удалось запустить: %s\n" % error, 1
    (RESULTS_DIR / log_name).write_text(output, encoding="utf-8")
    numbers = {key: re.search(r"^%s: (\d+)" % key, output, re.MULTILINE)
               for key in ("Total", "Passed", "Failed", "Skipped")}
    values = {key: (int(match.group(1)) if match else 0) for key, match in numbers.items()}
    summary = ("%-46s Total: %5d  Passed: %5d  Failed: %3d  Skipped: %d  код: %d  лог: results/%s"
               % (title, values["Total"], values["Passed"], values["Failed"],
                  values["Skipped"], exit_code, log_name))
    return summary, exit_code == 0 and values["Failed"] == 0 and values["Total"] > 0


def main():
    RESULTS_DIR.mkdir(exist_ok=True)
    test_binary = find_test_binary()
    suites = [
        ("Модульные тесты на Си (tests)",
         [str(test_binary)] if test_binary else ["tests-not-built"], "test_library.txt"),
        ("Сверка с fractions.Fraction", [sys.executable, "tests/test_reference.py"],
         "test_reference.txt"),
        ("Графическая оболочка (логика и окно)", [sys.executable, "tests/test_gui.py"],
         "test_gui.txt"),
        ("Консольное приложение", [sys.executable, "tests/test_console.py"],
         "test_console.txt"),
    ]
    lines = []
    all_passed = True
    for title, command, log_name in suites:
        print("Запуск: %s..." % title)
        summary, is_passed = run_suite(title, command, log_name)
        lines.append(summary)
        all_passed = all_passed and is_passed
    lines.append("ИТОГ: %s" % ("все наборы пройдены" if all_passed else "ЕСТЬ НЕПРОЙДЕННЫЕ"))
    report = "\n".join(lines) + "\n"
    (RESULTS_DIR / "test_report.txt").write_text(report, encoding="utf-8")
    print(report)
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
