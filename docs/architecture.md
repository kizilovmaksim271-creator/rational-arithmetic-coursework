# Архитектура

## Модули

| Модуль | Файлы | Основные подпрограммы |
|---|---|---|
| Коды состояния | status.h, status.c | rational_status_message |
| Учёт памяти | memtrack.h, memtrack.c | rat_malloc, rat_free, memtrack_live_bytes, memtrack_peak_bytes, memtrack_reset_peak, memtrack_fail_after |
| Длинная арифметика | bigint.h, bigint.c | bigint_create, bigint_copy, bigint_from_long, bigint_from_string, bigint_to_string, bigint_compare, bigint_add, bigint_sub, bigint_mul, bigint_divmod, bigint_gcd |
| Дроби | rational.h, rational.c | rational_create, rational_destroy, rational_copy, rational_from_long, rational_assemble, rational_normalize, rational_add, rational_sub, rational_mul, rational_div, rational_compare, rational_to_double |
| Корень | rational_sqrt.c | rational_sqrt (static: rational_sqrt_newton, rational_newton_step, rational_abs_diff) |
| Консольное приложение | app/main.c, app/experiment.c | main, handle_binary, handle_sqrt, read_fraction, split_fraction, report_status, run_experiments |
| Графическая оболочка | gui/gui.py, gui/rational_lib.py | RationalApp, calculate, format_status, RationalLibrary |

Зависимости направлены вниз: приложения → дроби → длинная арифметика → учёт памяти
и коды состояния. Библиотека не выполняет ввода-вывода.

## Данные

```c
typedef struct { size_t sign : 2; size_t length; size_t capacity; uint32_t *digits; } BigInt;
typedef struct { BigInt *numerator; BigInt *denominator; } Rational;
```

Разряды хранятся от младшего к старшему по основанию 10⁹; нуль — `length = 0`.
Дробь всегда нормализована: знаменатель положителен, НОД = 1, нуль — 0/1.

## Соглашения

- Каждая подпрограмма, способная завершиться ошибкой, возвращает `RationalStatus`.
- Результат записывается в выходной параметр только при `RAT_OK`;
  при ошибке выходной параметр не меняется, временные объекты освобождены.
- Новые объекты освобождает вызывающий код (`rational_destroy`, `bigint_destroy`,
  строки — `rat_free`); повторное уничтожение безопасно.
- Один вход и один выход в каждой подпрограмме; шаги выполняются под условием
  `status == RAT_OK`, блок освобождения выполняется всегда.

## Алгоритмы

- Умножение «в столбик», O(n·m); промежуточные значения в `uint64_t`.
- Деление с остатком «школьное»: цифра частного ищется бинарным поиском в [0; 10⁹ − 1].
- НОД — алгоритм Евклида на копиях модулей.
- Сравнение дробей — по перекрёстным произведениям a·d и c·b.
- Корень — метод Ньютона x(k+1) = (x(k) + r/x(k))/2, x0 = max(r, 1),
  остановка при |x(k+1) − x(k)| < ε; гарантируется 0 ≤ x(k+1) − √r < ε.
- Преобразование в double — текст целого q = trunc(|a|·10^s / b) не короче 40 цифр
  и `strtod("qe-s")`.

## Оболочка

`rational_lib.py` объявляет `argtypes`/`restype` каждой функции, повторяет структуры
`BigInt`, `Rational` и перечисление `RationalStatus`. Каждая созданная дробь —
объект `RationalHandle`, освобождаемый в блоке `with`/`ExitStack`.
`gui.py` выполняет вычисление в отдельном потоке; результат передаётся в поток окна
через очередь и `after`, поэтому элементы tkinter меняются только из главного потока.
Вкладка «Эксперименты» запускает режим 7 консольного приложения и скрипт
`experiments/fractions_reference.py`.
