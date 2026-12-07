"""Независимая проверка библиотеки на Си средствами fractions.Fraction.

Одинаковые входные данные (случайные, seed фиксирован) подаются в библиотеку
через ctypes (gui/rational_lib.py) и в стандартный класс Fraction. Ожидаемые
значения вычисляются только средствами Python: операции — классом Fraction,
преобразование в double — float(Fraction) (корректное округление),
корень — проверкой свойства 0 <= x - sqrt(r) < eps в точной арифметике
(алгоритм Ньютона библиотеки здесь не повторяется).

Запуск из корня проекта: python tests/test_reference.py
Код возврата 1, если есть хотя бы одна непройденная проверка.
"""

import random
import sys
from fractions import Fraction
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "gui"))

import rational_lib  # noqa: E402
from rational_lib import RationalError, RationalStatus  # noqa: E402

SEED = 20261206
CASES_PER_OPERATION = 250
SQRT_CASES = 60

results = {"total": 0, "passed": 0}


def report(name, input_text, expected, actual):
    """Печатает строку проверки и учитывает её в итоге."""
    is_passed = expected == actual
    results["total"] += 1
    results["passed"] += is_passed
    print("[%s] %s | вход: %s | ожидается: %s | получено: %s"
          % ("PASS" if is_passed else "FAIL", name, input_text, expected, actual))


def random_integer(generator, allow_zero=True):
    """Целое со случайным числом цифр (1–40) и знаком."""
    digits = generator.choice([1, 1, 2, 3, 5, 9, 10, 18, 19, 25, 40])
    value = generator.randrange(10 ** (digits - 1) if digits > 1 else 0, 10 ** digits)
    if not allow_zero and value == 0:
        value = 1
    return -value if generator.random() < 0.4 else value


def random_fraction_text(generator, allow_zero=True):
    numerator = random_integer(generator, allow_zero)
    denominator = random_integer(generator, allow_zero=False)
    return "%d/%d" % (numerator, denominator), Fraction(numerator, denominator)


def parse_text(text):
    """Дробь из строки "a/b" или "a" (знак может стоять и у знаменателя)."""
    numerator_text, _, denominator_text = text.partition("/")
    return Fraction(int(numerator_text), int(denominator_text or "1"))


def fraction_text(value):
    return "%d/%d" % (value.numerator, value.denominator)


def library_result(library, operation, first_text, second_text):
    """Результат библиотеки: текст дроби, порядок или имя кода ошибки."""
    try:
        with library.parse_fraction(first_text) as first, \
                library.parse_fraction(second_text) as second:
            if operation == "compare":
                result = str(library.compare(first, second))
            else:
                with getattr(library, operation)(first, second) as value:
                    result = library.to_text(value)
    except RationalError as error:
        result = RationalStatus(error.status).name
    return result


def check_operations(library, generator):
    python_operations = {
        "add": lambda left, right: left + right,
        "sub": lambda left, right: left - right,
        "mul": lambda left, right: left * right,
        "div": lambda left, right: left / right,
    }
    for operation, python_function in python_operations.items():
        for index in range(CASES_PER_OPERATION):
            first_text, first = random_fraction_text(generator)
            second_text, second = random_fraction_text(generator, operation != "div")
            expected = fraction_text(python_function(first, second))
            actual = library_result(library, operation, first_text, second_text)
            report("%s №%d" % (operation, index + 1), "%s, %s" % (first_text, second_text),
                   expected, actual)
    for index in range(CASES_PER_OPERATION):
        first_text, first = random_fraction_text(generator)
        if generator.random() < 0.2:
            second_text, second = "%d/%d" % (first.numerator * 3, first.denominator * 3), first
        else:
            second_text, second = random_fraction_text(generator)
        expected = str((first > second) - (first < second))
        actual = library_result(library, "compare", first_text, second_text)
        report("compare №%d" % (index + 1), "%s, %s" % (first_text, second_text),
               expected, actual)


def check_to_double(library, generator):
    special = ["1/3", "-1/8", "3/10", "1/10000000000000000", "2/3",
               "1/" + "1" + "0" * 310, "123456789012345678901234567890/7"]
    texts = special + [random_fraction_text(generator)[0] for _ in range(CASES_PER_OPERATION)]
    for index, text in enumerate(texts):
        expected = repr(float(parse_text(text)))
        try:
            with library.parse_fraction(text) as value:
                actual = repr(library.to_double(value))
        except RationalError as error:
            actual = RationalStatus(error.status).name
        report("to_double №%d" % (index + 1), text, expected, actual)
    text = "1" + "0" * 310
    try:
        with library.parse_fraction(text) as value:
            actual = repr(library.to_double(value))
    except RationalError as error:
        actual = RationalStatus(error.status).name
    report("to_double: 10^310 не представимо в double", "1 и 310 нулей",
           "RAT_ERR_OVERFLOW", actual)


def sqrt_bound_holds(root, radicand, epsilon):
    """0 <= x - sqrt(r) < eps, проверяется без извлечения корня."""
    lower = root - epsilon
    return root >= 0 and root * root >= radicand and (lower < 0 or lower * lower < radicand)


def check_sqrt(library, generator):
    epsilons = ["1/10", "1/1000", "1/1000000", "1/" + "1" + "0" * 20, "1/" + "1" + "0" * 30]
    fixed = [("2", "1/1000", "665857/470832"),
             ("1/4", "1/1000", "21523361/43046720"),
             ("0", "1/10", "0/1"), ("1", "1/1000", "1/1")]
    for radicand_text, epsilon_text, expected in fixed:
        actual = library_result(library, "sqrt", radicand_text, epsilon_text)
        report("sqrt (контрольный пример)", "%s, eps %s" % (radicand_text, epsilon_text),
               expected, actual)
    for index in range(SQRT_CASES):
        numerator = generator.randrange(0, 60)
        denominator = generator.randrange(1, 60)
        radicand = Fraction(numerator, denominator)
        epsilon_text = generator.choice(epsilons)
        actual_text = library_result(library, "sqrt", "%d/%d" % (numerator, denominator),
                                     epsilon_text)
        try:
            holds = sqrt_bound_holds(parse_text(actual_text), radicand, parse_text(epsilon_text))
        except ValueError:
            holds = False
        report("sqrt №%d: граница погрешности" % (index + 1),
               "%d/%d, eps %s" % (numerator, denominator, epsilon_text),
               "0 <= x - sqrt(r) < eps", "0 <= x - sqrt(r) < eps" if holds else actual_text)


def check_errors(library):
    cases = [
        ("add", "1/0", "1", "RAT_ERR_ZERO_DENOM"),
        ("div", "1/2", "0/5", "RAT_ERR_DIV_BY_ZERO"),
        ("sqrt", "-4", "1/1000", "RAT_ERR_NEGATIVE_SQRT"),
        ("sqrt", "4", "0", "RAT_ERR_INVALID_EPS"),
        ("sqrt", "4", "-1/5", "RAT_ERR_INVALID_EPS"),
        ("add", "1 2 3", "1", "RAT_ERR_INVALID_FORMAT"),
        ("add", "1/abc", "1", "RAT_ERR_INVALID_FORMAT"),
        ("add", "1.5", "1", "RAT_ERR_INVALID_FORMAT"),
        ("add", "", "1", "RAT_ERR_INVALID_FORMAT"),
    ]
    for operation, first_text, second_text, expected in cases:
        actual = library_result(library, operation, first_text, second_text)
        report("ошибка: %s" % expected, "%s(%r, %r)" % (operation, first_text, second_text),
               expected, actual)


def main():
    library = rational_lib.RationalLibrary()
    generator = random.Random(SEED)
    print("Библиотека: %s; seed = %d" % (library.path, SEED))
    check_operations(library, generator)
    check_to_double(library, generator)
    check_sqrt(library, generator)
    check_errors(library)
    report("утечки после всех проверок", "memtrack_live_bytes()", "0", str(library.live_bytes()))
    failed = results["total"] - results["passed"]
    print("Total: %d\nPassed: %d\nFailed: %d" % (results["total"], results["passed"], failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
