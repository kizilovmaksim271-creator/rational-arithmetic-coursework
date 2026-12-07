"""Сравнительный эксперимент: библиотека на Си, double и fractions.Fraction.

Режим 7 консольного приложения и эталонный скрипт experiments/fractions_reference.py
(листинг А.4) запускаются по RUNS раз; в таблицу заносится медиана.
Точность оценивается независимо, средствами fractions и decimal.
Результаты: results/benchmark.csv, results/benchmark_report.md,
сырые выводы — results/benchmark_raw.txt.

Запуск из корня проекта после сборки: python scripts/run_benchmarks.py
"""

import csv
import decimal
import json
import platform
import re
import statistics
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = PROJECT_DIR / "results"
APP_CANDIDATES = [PROJECT_DIR / "app.exe", PROJECT_DIR / "build" / "app.exe",
                  PROJECT_DIR / "build" / "app"]
REFERENCE_SCRIPT = PROJECT_DIR / "experiments" / "fractions_reference.py"
RUNS = 3
TITLES = ["0,1 + 0,2", "Сумма 0,1 по 1000 слагаемых", "(1 + 10⁻¹⁶) − 1",
          "Корень из 2, ε = 10⁻³⁰", "Сумма 1/i, i = 1…200"]
REFERENCE_NAMES = ["0,1 + 0,2", "сумма 0,1 x 1000", "(1 + 10^-16) - 1", "корень из 2",
                   "сумма 1/i"]


def run(command, input_text=""):
    completed = subprocess.run(command, input=input_text.encode("utf-8"),
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               cwd=str(PROJECT_DIR), timeout=1800)
    return completed.stdout.decode("utf-8", errors="replace")


def parse_app_output(text):
    """Значения по каждому эксперименту из вывода режима 7."""
    blocks = re.split(r"\nЭксперимент \d+\. ", text)[1:]
    parsed = []
    for block in blocks:
        def field(pattern):
            match = re.search(pattern, block)
            return match.group(1) if match else ""
        parsed.append({
            "library": field(r"Библиотека: ([^\n]+)"),
            "equivalent": field(r"Вещественный эквивалент: ([^\n]+)"),
            "double": field(r"В double: ([^\n]+)"),
            "difference": field(r"Расхождение: ([^\n]+)"),
            "rational_us": float(field(r"Время дробей: ([0-9.e+-]+) мкс")),
            "rational_repeats": int(field(r"Время дробей: [^(]+\(повторов: (\d+)")),
            "double_us": float(field(r"Время double: ([0-9.e+-]+) мкс")),
            "double_repeats": int(field(r"Время double: [^(]+\(повторов: (\d+)")),
            "peak_bytes": int(field(r"Пик памяти: (\d+) байт")),
        })
    return parsed


def parse_reference_output(text):
    values = {}
    for name in REFERENCE_NAMES:
        match = re.search(re.escape(name) + r" ([0-9.]+) мкс", text)
        values[name] = float(match.group(1)) if match else float("nan")
    return values


def harmonic(count):
    return sum(Fraction(1, index) for index in range(1, count + 1))


def newton_sqrt_two():
    """Независимый расчёт: число итераций и результат метода (1.9) для eps = 10^-30."""
    radicand, epsilon, current = Fraction(2), Fraction(1, 10 ** 30), Fraction(2)
    iterations = 0
    while True:
        following = (current + radicand / current) / 2
        iterations += 1
        if abs(following - current) < epsilon:
            return following, iterations
        current = following


def accuracy_rows():
    """Точный результат, абсолютная ошибка double относительно него."""
    decimal.getcontext().prec = 150
    root, iterations = newton_sqrt_two()
    sqrt_two = decimal.Decimal(2).sqrt()
    tenth_sum = 0.0
    for _ in range(1000):
        tenth_sum += 0.1
    harmonic_double = 0.0
    for index in range(1, 201):
        harmonic_double += 1.0 / index
    harmonic_exact = harmonic(200)
    rows = [
        ("0,1 + 0,2", "3/10", abs(Fraction(0.1 + 0.2) - Fraction(3, 10)), None),
        ("Сумма 0,1 по 1000 слагаемых", "100/1", abs(Fraction(tenth_sum) - 100), None),
        ("(1 + 10⁻¹⁶) − 1", "1/10000000000000000",
         abs(Fraction((1.0 + 1e-16) - 1.0) - Fraction(1, 10 ** 16)), None),
        ("Корень из 2, ε = 10⁻³⁰",
         "x₇: %d и %d цифр, итераций %d" % (len(str(root.numerator)),
                                             len(str(root.denominator)), iterations),
         None, (abs(decimal.Decimal(root.numerator) / decimal.Decimal(root.denominator)
                    - sqrt_two),
                abs(decimal.Decimal(2.0 ** 0.5) - sqrt_two))),
        ("Сумма 1/i, i = 1…200", "дробь из %d и %d цифр" % (len(str(harmonic_exact.numerator)),
                                                          len(str(harmonic_exact.denominator))),
         abs(Fraction(harmonic_double) - harmonic_exact), None),
    ]
    return rows, root


def environment():
    """Условия измерений: из results/environment.json (scripts/check_environment.py)."""
    path = RESULTS_DIR / "environment.json"
    if not path.is_file():
        subprocess.run([sys.executable, str(PROJECT_DIR / "scripts" / "check_environment.py")],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return {
        "ОС": "%s, %s бит" % (data.get("os_release", platform.platform()), data.get("os_bits", "?")),
        "Процессор": data.get("cpu", platform.processor()),
        "Оперативная память": "%s ГБ" % data.get("memory_gb", "?"),
        "Компилятор": "%s (%s)" % (data.get("gcc_version_line", "?"), data.get("gcc_target", "?")),
        "Уровень оптимизации": "-O0 (по умолчанию, ключи листинга 2.1)",
        "Python": "%s, %s бит" % (data.get("python_version", platform.python_version()),
                                   data.get("python_bits", "?")),
    }


SQRT_LIMIT_CODE = r"""
import sys, time
sys.path.insert(0, sys.argv[1])
import rational_lib
library = rational_lib.RationalLibrary()
with library.parse_fraction(sys.argv[2]) as radicand, library.parse_fraction("1/1000") as epsilon:
    start = time.perf_counter()
    with library.sqrt(radicand, epsilon) as root:
        seconds = time.perf_counter() - start
        numerator, denominator = library.to_text(root).lstrip("-").split("/")
print("%.4f %d %d" % (seconds, len(numerator), len(denominator)))
"""


def sqrt_limit(radicand_text, timeout_seconds=60):
    """Время корня при eps = 1/1000 в отдельном процессе с ограничением по времени."""
    try:
        completed = subprocess.run([sys.executable, "-c", SQRT_LIMIT_CODE,
                                    str(PROJECT_DIR / "gui"), radicand_text],
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   timeout=timeout_seconds)
        parts = completed.stdout.decode("utf-8", errors="replace").split()
        result = {"radicand": radicand_text, "finished": True, "seconds": float(parts[0]),
                  "numerator_digits": int(parts[1]), "denominator_digits": int(parts[2])}
    except subprocess.TimeoutExpired:
        result = {"radicand": radicand_text, "finished": False, "timeout_seconds": timeout_seconds}
    except (IndexError, ValueError):
        result = {"radicand": radicand_text, "finished": False, "error": "библиотека не загружена"}
    return result


def format_number(value):
    return "%.4g" % value


def main():
    RESULTS_DIR.mkdir(exist_ok=True)
    app_path = next((path for path in APP_CANDIDATES if path.is_file()), None)
    if app_path is None:
        print("Не найдено консольное приложение: сначала соберите проект")
        return 1
    raw_parts = []
    app_runs = []
    reference_runs = []
    for run_number in range(1, RUNS + 1):
        print("Запуск %d из %d..." % (run_number, RUNS))
        app_text = run([str(app_path)], "7\n0\n")
        reference_text = run([sys.executable, str(REFERENCE_SCRIPT)])
        raw_parts.append("=== app, режим 7, запуск %d ===\n%s\n=== fractions, запуск %d ===\n%s\n"
                         % (run_number, app_text, run_number, reference_text))
        app_runs.append(parse_app_output(app_text))
        reference_runs.append(parse_reference_output(reference_text))
    (RESULTS_DIR / "benchmark_raw.txt").write_text("".join(raw_parts), encoding="utf-8")

    rows = []
    for index, title in enumerate(TITLES):
        runs = [one_run[index] for one_run in app_runs]
        reference_name = REFERENCE_NAMES[index]
        rows.append({
            "experiment": title,
            "library_result": runs[0]["library"],
            "equivalent": runs[0]["equivalent"],
            "double": runs[0]["double"],
            "difference": runs[0]["difference"],
            "rational_us": statistics.median(run_["rational_us"] for run_ in runs),
            "double_us": statistics.median(run_["double_us"] for run_ in runs),
            "fractions_us": statistics.median(one[reference_name] for one in reference_runs),
            "peak_bytes": statistics.median(run_["peak_bytes"] for run_ in runs),
            "rational_repeats": runs[0]["rational_repeats"],
            "double_repeats": runs[0]["double_repeats"],
            "all_rational_us": ", ".join(format_number(run_["rational_us"]) for run_ in runs),
            "all_fractions_us": ", ".join(format_number(one[reference_name])
                                          for one in reference_runs),
        })

    with open(RESULTS_DIR / "benchmark.csv", "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(["Эксперимент", "Время дробей, мкс (медиана)", "Время double, мкс",
                         "Время fractions, мкс", "Пик памяти, байт", "Дроби/double, раз",
                         "Дроби/fractions, раз", "Запуски дробей, мкс", "Запуски fractions, мкс"])
        for row in rows:
            writer.writerow([row["experiment"], format_number(row["rational_us"]),
                             format_number(row["double_us"]), format_number(row["fractions_us"]),
                             int(row["peak_bytes"]),
                             format_number(row["rational_us"] / row["double_us"]),
                             format_number(row["rational_us"] / row["fractions_us"]),
                             row["all_rational_us"], row["all_fractions_us"]])

    accuracy, _ = accuracy_rows()
    env = environment()
    lines = ["# Сравнительный эксперимент: библиотека, double, fractions.Fraction", "",
             "## Условия измерений", ""]
    lines += ["- %s: %s" % (key, value) for key, value in env.items()]
    lines += [
        "- Время библиотеки и double: среднее на одну задачу по clock(); число повторов "
        "удваивается, пока серия не займёт не менее 0,25 с (повторы указаны ниже).",
        "- Время fractions.Fraction: timeit, листинг А.4 (фиксированное число повторов).",
        "- Каждая задача включает создание операндов и уничтожение результата.",
        "- Память: пик пользовательских данных библиотеки по memtrack_peak_bytes "
        "(без служебных данных malloc); для fractions не измерялась.",
        "- Запусков: %d, в таблицу занесена медиана." % RUNS, "",
        "## Время и память (медиана %d запусков)" % RUNS, "",
        "| Эксперимент | Дроби, мкс | double, мкс | fractions, мкс | Пик памяти, байт "
        "| Дроби/double | Дроби/fractions |",
        "|---|---|---|---|---|---|---|"]
    for row in rows:
        lines.append("| %s | %s | %s | %s | %d | %s | %s |" % (
            row["experiment"], format_number(row["rational_us"]), format_number(row["double_us"]),
            format_number(row["fractions_us"]), int(row["peak_bytes"]),
            format_number(row["rational_us"] / row["double_us"]),
            format_number(row["rational_us"] / row["fractions_us"])))
    lines += ["", "Отдельные запуски (дроби, мкс; fractions, мкс):", ""]
    lines += ["- %s: %s; %s (повторов дробей %d, double %d)" % (
        row["experiment"], row["all_rational_us"], row["all_fractions_us"],
        row["rational_repeats"], row["double_repeats"]) for row in rows]
    lines += ["", "## Точность", "",
              "Расхождение — модуль разности двух значений double: вещественного эквивалента "
              "результата библиотеки и результата той же задачи в double. Абсолютная ошибка — "
              "отклонение результата double от точного значения (вычислено fractions/decimal).",
              "", "| Эксперимент | Результат библиотеки | Эквивалент | double | Расхождение "
              "| Абс. ошибка double |", "|---|---|---|---|---|---|"]
    for row, (title, exact_text, double_error, sqrt_errors) in zip(rows, accuracy):
        error_text = ("%.3g" % float(double_error)) if double_error is not None else \
            "%.3g (у x₇: %.3g)" % (float(sqrt_errors[1]), float(sqrt_errors[0]))
        library_text = row["library_result"]
        if len(library_text) > 60:
            library_text = exact_text
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            title, library_text, row["equivalent"], row["double"], row["difference"], error_text))
    lines += ["", "Для корня: %s. Абсолютная ошибка результата библиотеки x₇ относительно √2 "
              "приведена в скобках." % accuracy[3][1]]
    limits = [sqrt_limit("100"), sqrt_limit("10000")]
    (RESULTS_DIR / "sqrt_limit.json").write_text(json.dumps(limits, ensure_ascii=False, indent=2),
                                                 encoding="utf-8")
    lines += ["", "## Ограничение метода Ньютона (eps = 1/1000)", ""]
    for limit in limits:
        if limit["finished"]:
            lines.append("- r = %s: %.3f с, дробь из %d и %d цифр" % (
                limit["radicand"], limit["seconds"], limit["numerator_digits"],
                limit["denominator_digits"]))
        else:
            lines.append("- r = %s: не завершилось за %s с" % (
                limit["radicand"], limit.get("timeout_seconds", "?")))
    report = "\n".join(lines) + "\n"
    (RESULTS_DIR / "benchmark_report.md").write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
