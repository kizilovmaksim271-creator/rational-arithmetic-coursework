/* experiment.c — пять вычислительных экспериментов: результат библиотеки
 * и типа double, их расхождение, среднее время одной задачи (по clock)
 * и пиковый объём данных библиотеки (по memtrack_peak_bytes). */
#define __USE_MINGW_ANSI_STDIO 1
#include <math.h>
#include <stdio.h>
#include <time.h>

#include "experiment.h"
#include "rational.h"

/* Минимальная длительность серии повторов для одного замера, секунды. */
#define MIN_SERIES_SECONDS 0.25
/* Дроби длиннее этого числа цифр печатаются только длиной. */
#define MAX_PRINTED_DIGITS 120

typedef RationalStatus (*RationalTask)(Rational **out_result);
typedef double (*DoubleTask)(void);

typedef struct {
    const char *title;
    RationalTask rational_task;
    DoubleTask double_task;
} Experiment;

static volatile double double_sink = 0.0;

/* ---------- задачи в дробях ---------- */

static RationalStatus make_fraction(long numerator, const char *denominator_text,
                                    Rational **out_value)
{
    RationalStatus status = RAT_OK;
    BigInt *numerator_value = NULL;
    BigInt *denominator_value = NULL;

    status = bigint_from_long(numerator, &numerator_value);
    if (status == RAT_OK) {
        status = bigint_from_string(denominator_text, &denominator_value);
    }
    if (status == RAT_OK) {
        status = rational_create(numerator_value, denominator_value, out_value);
    }
    bigint_destroy(&numerator_value);
    bigint_destroy(&denominator_value);
    return status;
}

static RationalStatus task_tenths_sum(Rational **out_result)
{
    RationalStatus status = RAT_OK;
    Rational *first = NULL;
    Rational *second = NULL;

    status = make_fraction(1, "10", &first);
    if (status == RAT_OK) {
        status = make_fraction(2, "10", &second);
    }
    if (status == RAT_OK) {
        status = rational_add(first, second, out_result);
    }
    rational_destroy(&first);
    rational_destroy(&second);
    return status;
}

static RationalStatus task_tenth_times_thousand(Rational **out_result)
{
    RationalStatus status = RAT_OK;
    Rational *tenth = NULL;
    Rational *sum = NULL;
    Rational *next_sum = NULL;
    int index = 0;

    status = make_fraction(1, "10", &tenth);
    if (status == RAT_OK) {
        status = rational_from_long(0, &sum);
    }
    for (index = 0; status == RAT_OK && index < 1000; index++) {
        status = rational_add(sum, tenth, &next_sum);
        if (status == RAT_OK) {
            rational_destroy(&sum);
            sum = next_sum;
            next_sum = NULL;
        }
    }
    if (status == RAT_OK) {
        *out_result = sum;
        sum = NULL;
    }
    rational_destroy(&tenth);
    rational_destroy(&sum);
    return status;
}

static RationalStatus task_close_values(Rational **out_result)
{
    RationalStatus status = RAT_OK;
    Rational *almost_one = NULL;
    Rational *one = NULL;
    BigInt *numerator = NULL;
    BigInt *denominator = NULL;

    status = bigint_from_string("10000000000000001", &numerator);
    if (status == RAT_OK) {
        status = bigint_from_string("10000000000000000", &denominator);
    }
    if (status == RAT_OK) {
        status = rational_create(numerator, denominator, &almost_one);
    }
    if (status == RAT_OK) {
        status = rational_from_long(1, &one);
    }
    if (status == RAT_OK) {
        status = rational_sub(almost_one, one, out_result);
    }
    bigint_destroy(&numerator);
    bigint_destroy(&denominator);
    rational_destroy(&almost_one);
    rational_destroy(&one);
    return status;
}

static RationalStatus task_sqrt_two(Rational **out_result)
{
    RationalStatus status = RAT_OK;
    Rational *two = NULL;
    Rational *epsilon = NULL;

    status = rational_from_long(2, &two);
    if (status == RAT_OK) {
        status = make_fraction(1, "1000000000000000000000000000000", &epsilon);
    }
    if (status == RAT_OK) {
        status = rational_sqrt(two, epsilon, out_result);
    }
    rational_destroy(&two);
    rational_destroy(&epsilon);
    return status;
}

static RationalStatus task_harmonic_sum(Rational **out_result)
{
    RationalStatus status = RAT_OK;
    Rational *sum = NULL;
    Rational *term = NULL;
    Rational *next_sum = NULL;
    BigInt *one = NULL;
    BigInt *index_value = NULL;
    long index = 0;

    status = rational_from_long(0, &sum);
    if (status == RAT_OK) {
        status = bigint_from_long(1, &one);
    }
    for (index = 1; status == RAT_OK && index <= 200; index++) {
        status = bigint_from_long(index, &index_value);
        if (status == RAT_OK) {
            status = rational_create(one, index_value, &term);
        }
        if (status == RAT_OK) {
            status = rational_add(sum, term, &next_sum);
        }
        if (status == RAT_OK) {
            rational_destroy(&sum);
            sum = next_sum;
            next_sum = NULL;
        }
        bigint_destroy(&index_value);
        rational_destroy(&term);
    }
    if (status == RAT_OK) {
        *out_result = sum;
        sum = NULL;
    }
    bigint_destroy(&one);
    rational_destroy(&sum);
    return status;
}

/* ---------- те же задачи в double ---------- */

static double double_tenths_sum(void)
{
    volatile double first = 0.1;
    volatile double second = 0.2;
    return first + second;
}

static double double_tenth_times_thousand(void)
{
    volatile double tenth = 0.1;
    double sum = 0.0;
    int index = 0;

    for (index = 0; index < 1000; index++) {
        sum += tenth;
    }
    return sum;
}

static double double_close_values(void)
{
    volatile double tiny = 1e-16;
    return (1.0 + tiny) - 1.0;
}

static double double_sqrt_two(void)
{
    volatile double two = 2.0;
    return sqrt(two);
}

static double double_harmonic_sum(void)
{
    double sum = 0.0;
    volatile double one = 1.0;
    int index = 0;

    for (index = 1; index <= 200; index++) {
        sum += one / index;
    }
    return sum;
}

/* ---------- измерения ---------- */

/* Среднее время одной задачи в микросекундах: число повторов удваивается,
 * пока серия не займёт не менее MIN_SERIES_SECONDS. */
static RationalStatus measure_rational(RationalTask task, double *out_microseconds,
                                       unsigned long *out_repeats)
{
    RationalStatus status = RAT_OK;
    Rational *result = NULL;
    unsigned long repeats = 1;
    unsigned long index = 0;
    clock_t start = 0;
    double seconds = 0.0;
    int is_enough = 0;

    while (status == RAT_OK && !is_enough) {
        start = clock();
        for (index = 0; status == RAT_OK && index < repeats; index++) {
            status = task(&result);
            rational_destroy(&result);
        }
        seconds = (double)(clock() - start) / CLOCKS_PER_SEC;
        if (seconds >= MIN_SERIES_SECONDS) {
            is_enough = 1;
        } else {
            repeats *= 2;
        }
    }
    if (status == RAT_OK) {
        *out_microseconds = seconds * 1e6 / (double)repeats;
        *out_repeats = repeats;
    }
    return status;
}

static void measure_double(DoubleTask task, double *out_microseconds,
                           unsigned long *out_repeats)
{
    unsigned long repeats = 1;
    unsigned long index = 0;
    clock_t start = 0;
    double seconds = 0.0;
    int is_enough = 0;

    while (!is_enough) {
        start = clock();
        for (index = 0; index < repeats; index++) {
            double_sink = task();
        }
        seconds = (double)(clock() - start) / CLOCKS_PER_SEC;
        if (seconds >= MIN_SERIES_SECONDS) {
            is_enough = 1;
        } else {
            repeats *= 2;
        }
    }
    *out_microseconds = seconds * 1e6 / (double)repeats;
    *out_repeats = repeats;
}

/* Пик данных библиотеки при одном выполнении задачи, байт. */
static RationalStatus measure_peak(RationalTask task, Rational **out_result,
                                   unsigned long *out_peak)
{
    RationalStatus status = RAT_OK;
    size_t live_before = memtrack_live_bytes();

    memtrack_reset_peak();
    status = task(out_result);
    if (status == RAT_OK) {
        *out_peak = (unsigned long)(memtrack_peak_bytes() - live_before);
    }
    return status;
}

/* ---------- вывод ---------- */

static RationalStatus print_fraction(const Rational *value)
{
    RationalStatus status = RAT_OK;
    char *numerator_text = NULL;
    char *denominator_text = NULL;
    size_t numerator_digits = bigint_decimal_digits(value->numerator);
    size_t denominator_digits = bigint_decimal_digits(value->denominator);

    if (numerator_digits + denominator_digits > MAX_PRINTED_DIGITS) {
        printf("  Библиотека: дробь из %lu и %lu цифр\n",
               (unsigned long)numerator_digits, (unsigned long)denominator_digits);
    } else {
        status = bigint_to_string(value->numerator, &numerator_text);
        if (status == RAT_OK) {
            status = bigint_to_string(value->denominator, &denominator_text);
        }
        if (status == RAT_OK) {
            printf("  Библиотека: %s/%s (цифр: %lu и %lu)\n", numerator_text,
                   denominator_text, (unsigned long)numerator_digits,
                   (unsigned long)denominator_digits);
        }
    }
    rat_free(numerator_text);
    rat_free(denominator_text);
    return status;
}

static RationalStatus run_one(int number, const Experiment *experiment)
{
    RationalStatus status = RAT_OK;
    Rational *result = NULL;
    unsigned long peak = 0;
    unsigned long rational_repeats = 0;
    unsigned long double_repeats = 0;
    double rational_microseconds = 0.0;
    double double_microseconds = 0.0;
    double equivalent = 0.0;
    double double_result = experiment->double_task();

    printf("\nЭксперимент %d. %s\n", number, experiment->title);
    status = measure_peak(experiment->rational_task, &result, &peak);
    if (status == RAT_OK) {
        status = print_fraction(result);
    }
    if (status == RAT_OK) {
        status = rational_to_double(result, &equivalent);
    }
    if (status == RAT_OK) {
        printf("  Вещественный эквивалент: %.17g\n", equivalent);
        printf("  В double: %.17g\n", double_result);
        printf("  Расхождение: %.3g\n", fabs(equivalent - double_result));
        status = measure_rational(experiment->rational_task, &rational_microseconds,
                                  &rational_repeats);
    }
    if (status == RAT_OK) {
        measure_double(experiment->double_task, &double_microseconds, &double_repeats);
        printf("  Время дробей: %.4g мкс (повторов: %lu)\n",
               rational_microseconds, rational_repeats);
        printf("  Время double: %.4g мкс (повторов: %lu)\n",
               double_microseconds, double_repeats);
        printf("  Пик памяти: %lu байт\n", peak);
    }
    rational_destroy(&result);
    return status;
}

RationalStatus run_experiments(void)
{
    static const Experiment experiments[] = {
        {"0,1 + 0,2", task_tenths_sum, double_tenths_sum},
        {"Сумма 0,1 по 1000 слагаемых", task_tenth_times_thousand,
         double_tenth_times_thousand},
        {"(1 + 10^-16) - 1", task_close_values, double_close_values},
        {"Корень из 2, eps = 10^-30", task_sqrt_two, double_sqrt_two},
        {"Сумма 1/i, i = 1..200", task_harmonic_sum, double_harmonic_sum},
    };
    RationalStatus status = RAT_OK;
    size_t index = 0;
    size_t count = sizeof experiments / sizeof experiments[0];

    printf("Эксперименты: время — среднее на одну задачу по clock(), память — пик\n"
           "данных библиотеки по memtrack_peak_bytes (без служебных данных malloc).\n");
    for (index = 0; status == RAT_OK && index < count; index++) {
        status = run_one((int)index + 1, &experiments[index]);
    }
    return status;
}
