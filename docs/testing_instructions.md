# Тестирование и эксперименты

## Все тесты одной командой

```
python scripts\run_all_tests.py        (Linux: python3 scripts/run_all_tests.py или make test)
```

Перед запуском соберите проект. Успех — строка `ИТОГ: все наборы пройдены` и код
возврата 0. Логи сохраняются в `results/`:

| Набор | Файл теста | Лог | Что проверяет |
|---|---|---|---|
| Модульные тесты на Си | tests/test_library.c | test_library.txt | BigInt, дроби, корень, double, ошибки, отказы памяти, 100 000 циклов |
| Сверка с fractions | tests/test_reference.py | test_reference.txt | 1582 случайных и граничных случая (seed 20261206) |
| Оболочка | tests/test_gui.py | test_gui.txt | 19 сценариев таблицы 3.1 через `calculate`, окно tkinter |
| Консольное приложение | tests/test_console.py | test_console.txt | меню, ввод, сообщения, работа после ошибок |

Каждая строка лога: `[PASS|FAIL] название | вход | ожидается | получено`.
В конце — `Total`, `Passed`, `Failed`; при непройденной проверке код возврата 1.

## Проверка памяти

- Модуль `memtrack` считает байты данных библиотеки; после всех тестов должно быть занято 0.
- `memtrack_fail_after(n)` заставляет отказать выделение номер n + 1 и все следующие:
  группа Т3 перебирает n = 0, 1, 2, … для add, sub, mul, div, cmp, sqrt.
- Linux: `make sanitize` (AddressSanitizer + UndefinedBehaviorSanitizer),
  `make valgrind` (Valgrind memcheck). Логи: `results/sanitizers.txt`, `results/valgrind.txt`.

## Эксперименты

```
python scripts\run_benchmarks.py
```

Три запуска режима 7 консольного приложения и скрипта листинга А.4; в
`results/benchmark.csv` и `results/benchmark_report.md` — медианы времени, пик памяти,
точность (абсолютная ошибка double и расхождение двух приближений).
Единицы: время — мкс на одну задачу, память — байты данных библиотеки.

## Скриншоты

Окно сохраняется вручную: Win + Shift + S → выделить окно → вставить в Paint →
сохранить в `results/screenshots/` (например, `main_window.png`, `sqrt.png`,
`error.png`, `experiments.png`).
