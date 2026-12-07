# Библиотека подпрограмм для работы с рациональными числами

Курсовая работа по дисциплине «Основы программирования», БГТУ им. В. Г. Шухова,
кафедра программного обеспечения вычислительной техники и автоматизированных систем.
Тема: «Создание библиотеки подпрограмм для работы с рациональными числами,
представленными в виде обыкновенных дробей». Белгород, 2026.

## Задача и назначение

Тип `double` хранит число двоичной дробью конечной длины, поэтому 0,1 + 0,2 ≠ 0,3,
а (1 + 10⁻¹⁶) − 1 = 0. Библиотека хранит число точно — обыкновенной дробью p/q
с числителем и знаменателем произвольной длины — и выполняет над ним операции
без погрешности округления.

## Возможности

- длинные целые числа `BigInt` (основание 10⁹, разряды `uint32_t`, динамическая память):
  создание, копирование, чтение из строки и вывод в строку, сравнение, сложение,
  вычитание, умножение, деление с остатком, НОД (алгоритм Евклида);
- дроби `Rational` в нормализованной форме (знаменатель > 0, НОД = 1, нуль = 0/1);
- сложение, вычитание, умножение, деление, сравнение;
- квадратный корень методом Ньютона с гарантией 0 ≤ x − √r < ε;
- преобразование в `double`;
- коды состояния `RationalStatus` вместо аварийного завершения;
- модуль учёта памяти `memtrack`: текущий и пиковый объём, имитация отказов `malloc`;
- графическая оболочка на Python (tkinter + ctypes), консольное приложение,
  автоматические тесты, сравнение с `double` и `fractions.Fraction`.

## Технологии

Си (ISO C11), GCC/MinGW-w64 или Clang, Python 3 (только стандартная библиотека:
`tkinter`, `ctypes`, `fractions`), Make или CMake (необязательно).

## Архитектура

```
gui.py ──ctypes──► rational.dll / librational.so ─┐
main.c, experiment.c ──► librational.a ───────────┤ одни и те же исходники
tests/test_library.c ──► librational.a ───────────┘
                                                   │
rational.c, rational_sqrt.c (дроби) ──► bigint.c (длинная арифметика)
          └────────────── memtrack.c (память), status.c (коды и сообщения)
```

Подробнее: [docs/architecture.md](docs/architecture.md).

## Структура файлов

```
library/include/   status.h, memtrack.h, bigint.h, rational.h
library/src/       status.c, memtrack.c, bigint.c, rational.c, rational_sqrt.c
app/               main.c (меню), experiment.c, experiment.h (режим 7)
gui/               gui.py (окно), rational_lib.py (обёртка ctypes)
tests/             test_library.c, test_reference.py, test_gui.py, test_console.py
experiments/       fractions_reference.py (листинг А.4)
scripts/           check_environment.py, run_all_tests.py, run_benchmarks.py, fill_coursework.py
results/           логи тестов и замеры (создаются при запуске), screenshots/, reference_linux/
docs/              архитектура, сборка, тестирование
build.bat          сборка в Windows      Makefile    сборка в Linux
CMakeLists.txt     сборка через CMake (необязательно)
```

## Требования

| Компонент | Обязателен | Зачем |
|---|---|---|
| GCC: MinGW-w64 в Windows, gcc в Linux | да | сборка библиотеки и программ |
| Python 3.8+ с Tcl/Tk | да, для оболочки и тестов на Python | окно, обёртка, тесты |
| Git | для работы с репозиторием | загрузка и публикация |
| VS Code | нет | удобное редактирование |
| CMake, Make | нет | альтернативная сборка |

Разрядность Python и компилятора должна совпадать (обычно 64 бита).
Проверка: `gcc -dumpmachine` (нужно `x86_64-w64-mingw32`) и
`python -c "import struct; print(struct.calcsize('P')*8)"` (нужно `64`).

## Сборка

Windows (из корня проекта):

```
build.bat
```

Создаются `librational.a`, `app.exe`, `tests.exe`, `gui\rational.dll`.

Linux:

```
make
```

Создаются `build/librational.a`, `build/app`, `build/tests`, `gui/librational.so`.

## Полный цикл на Windows (CMD или терминал VS Code)

```
python scripts\check_environment.py        проверка GCC, Python, Tk, разрядности
build.bat                                  сборка
python scripts\run_all_tests.py            все тесты -> results\test_*.txt
python scripts\run_benchmarks.py           замеры -> results\benchmark.csv
python gui\gui.py                          окно; снимок -> results\screenshots\main_window.png
python scripts\fill_coursework.py "путь\к\курсовой.docx" [ссылка на GitHub]
```

Последняя команда создаёт рядом с курсовой новый файл `<имя>_ЗАПОЛНЕНО.docx`, заполненный
только результатами, полученными на этом компьютере. Каталог `results/reference_linux`
содержит образец тех же результатов, полученных в Linux (GCC 13.3.0).

## Запуск

| Действие | Windows | Linux |
|---|---|---|
| Графическая оболочка | `python gui\gui.py` | `python3 gui/gui.py` |
| Консольное приложение | `app.exe` | `./build/app` |
| Все тесты | `python scripts\run_all_tests.py` | `make test` или `python3 scripts/run_all_tests.py` |
| Эксперименты (медиана 3 запусков) | `python scripts\run_benchmarks.py` | `python3 scripts/run_benchmarks.py` |
| Проверка окружения | `python scripts\check_environment.py` | `python3 scripts/check_environment.py` |

Меню консольного приложения: 1–4 — арифметика, 5 — сравнение, 6 — корень,
7 — эксперименты, 0 — выход. Дробь вводится как `p/q`, `p q` или `p`.

## Пример (вывод реального запуска)

```
Выберите пункт: 1
Первая дробь: 1/10
Вторая дробь: 1/5
Результат: 3/10
Вещественный эквивалент: 0.29999999999999999
В double: 0.30000000000000004
Расхождение: 5.55e-17
```

Итог `python3 scripts/run_all_tests.py` (Linux, GCC 13.3.0):

```
Модульные тесты на Си (tests)         Total:    86  Passed:    86  Failed:   0
Сверка с fractions.Fraction           Total:  1582  Passed:  1582  Failed:   0
Графическая оболочка (логика и окно)  Total:    32  Passed:    32  Failed:   0  Skipped: 1
Консольное приложение                 Total:    13  Passed:    13  Failed:   0
ИТОГ: все наборы пройдены
```

`Skipped: 1` — проверка настоящего окна: в среде запуска не было Tcl/Tk.
На компьютере с tkinter эта проверка выполняется.

## Коды ошибок

| Код | Значение | Сообщение |
|---|---|---|
| RAT_OK (0) | успешно | — |
| RAT_ERR_NULL_PTR (1) | нулевой указатель | Системная ошибка: нулевой указатель. |
| RAT_ERR_ZERO_DENOM (2) | знаменатель равен нулю | Ошибка данных: нулевой знаменатель. |
| RAT_ERR_DIV_BY_ZERO (3) | деление на нулевую дробь | Ошибка данных: деление на ноль. |
| RAT_ERR_NEGATIVE_SQRT (4) | корень из отрицательного | Ошибка данных: корень из отрицательного числа. |
| RAT_ERR_INVALID_EPS (5) | ε ≤ 0 | Ошибка данных: точность должна быть положительной. |
| RAT_ERR_MEMORY_ALLOC (6) | нет памяти | Системная ошибка: недостаточно динамической памяти. |
| RAT_ERR_OVERFLOW (7) | размер или диапазон превышен | Системная ошибка: превышен допустимый размер или диапазон. |
| RAT_ERR_INVALID_FORMAT (8) | неверная строка | Ошибка данных: неверный формат числа. |

## Использование библиотеки из Си

```c
BigInt *one = NULL, *ten = NULL;
Rational *a = NULL, *b = NULL, *sum = NULL;
bigint_from_long(1, &one);
bigint_from_long(10, &ten);
rational_create(one, ten, &a);            /* 1/10 */
rational_from_long(2, &b);
if (rational_add(a, b, &sum) == RAT_OK) { /* 21/10 */ }
rational_destroy(&sum); rational_destroy(&a); rational_destroy(&b);
bigint_destroy(&one); bigint_destroy(&ten);
```

## Ограничения

- Время и память растут вместе с длиной чисел; библиотека медленнее `double`
  в 10³–10⁵ раз и медленнее `fractions.Fraction` в 4,7–308 раз
  (см. [results/reference_linux/benchmark_report.md](results/reference_linux/benchmark_report.md)).
- Метод Ньютона с x₀ = max(r, 1) при больших r удваивает число цифр на каждом шаге
  ещё до сходимости: корень из 100 вычисляется за 0,01 с, корень из 10 000
  за 60 с не завершается.

Подробные инструкции: [docs/build_instructions.md](docs/build_instructions.md),
[docs/testing_instructions.md](docs/testing_instructions.md).
