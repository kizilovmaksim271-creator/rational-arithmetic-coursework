/* test_library.c — автоматические проверки библиотеки.
 * Каждая проверка печатает строку: статус, название, входные данные,
 * ожидаемый и фактический результат. В конце — итог; при хотя бы одной
 * непройденной проверке программа завершается с кодом 1.
 * Группы: Т0 — длинная арифметика и учёт памяти; Т1 — операции над дробями,
 * сравнение, корень, double; Т2 — ошибочные входные данные; Т3 — отказы
 * выделения памяти; Т4 — массовое создание и уничтожение. */
#define __USE_MINGW_ANSI_STDIO 1
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "rational.h"

/* Сообщения проверок собираются в буферы фиксированного размера; усечение
 * очень длинного текста в сообщении допустимо и на результат не влияет. */
#if defined(__GNUC__) && !defined(__clang__) && __GNUC__ >= 7
#pragma GCC diagnostic ignored "-Wformat-truncation"
#endif

#define TEXT_SIZE 2048

static int total_checks = 0;
static int passed_checks = 0;

/* ---------- инфраструктура ---------- */

static void check(const char *name, const char *input, const char *expected,
                  const char *actual)
{
    int is_passed = strcmp(expected, actual) == 0;

    total_checks++;
    passed_checks += is_passed;
    printf("[%s] %s | вход: %s | ожидается: %s | получено: %s\n",
           is_passed ? "PASS" : "FAIL", name, input, expected, actual);
}

static void check_true(const char *name, const char *input, const char *expected,
                       int condition, const char *actual)
{
    check(name, input, expected, condition ? expected : actual);
}

static const char *status_name(RationalStatus status)
{
    static const char *const names[] = {
        "RAT_OK", "RAT_ERR_NULL_PTR", "RAT_ERR_ZERO_DENOM", "RAT_ERR_DIV_BY_ZERO",
        "RAT_ERR_NEGATIVE_SQRT", "RAT_ERR_INVALID_EPS", "RAT_ERR_MEMORY_ALLOC",
        "RAT_ERR_OVERFLOW", "RAT_ERR_INVALID_FORMAT"
    };
    const char *name = "НЕИЗВЕСТНЫЙ КОД";

    if ((int)status >= 0 && (int)status <= (int)RAT_ERR_INVALID_FORMAT) {
        name = names[status];
    }
    return name;
}

/* Текст числа BigInt или имя кода ошибки. */
static void bigint_text(const BigInt *number, char *buffer)
{
    char *text = NULL;
    RationalStatus status = bigint_to_string(number, &text);

    if (status == RAT_OK) {
        snprintf(buffer, TEXT_SIZE, "%s", text);
    } else {
        snprintf(buffer, TEXT_SIZE, "%s", status_name(status));
    }
    rat_free(text);
}

static void rational_text(const Rational *value, char *buffer)
{
    char numerator[TEXT_SIZE];
    char denominator[TEXT_SIZE];

    bigint_text(value->numerator, numerator);
    bigint_text(value->denominator, denominator);
    snprintf(buffer, TEXT_SIZE, "%s/%s", numerator, denominator);
}

/* Дробь из строки "a/b" (или "a"). */
static RationalStatus fraction(const char *text, Rational **out_value)
{
    RationalStatus status = RAT_OK;
    char numerator_text[TEXT_SIZE];
    const char *denominator_text = "1";
    char *separator = NULL;
    BigInt *numerator = NULL;
    BigInt *denominator = NULL;

    snprintf(numerator_text, sizeof numerator_text, "%s", text);
    separator = strchr(numerator_text, '/');
    if (separator != NULL) {
        *separator = '\0';
        denominator_text = separator + 1;
    }
    status = bigint_from_string(numerator_text, &numerator);
    if (status == RAT_OK) {
        status = bigint_from_string(denominator_text, &denominator);
    }
    if (status == RAT_OK) {
        status = rational_create(numerator, denominator, out_value);
    }
    bigint_destroy(&numerator);
    bigint_destroy(&denominator);
    return status;
}

/* Строка из единицы и count нулей. */
static void power_of_ten_text(int count, char *buffer)
{
    buffer[0] = '1';
    memset(buffer + 1, '0', (size_t)count);
    buffer[count + 1] = '\0';
}

typedef enum { OP_ADD, OP_SUB, OP_MUL, OP_DIV, OP_CMP, OP_SQRT } Operation;

static RationalStatus apply(Operation operation, const Rational *first,
                            const Rational *second, Rational **out_result, int *out_order)
{
    RationalStatus status = RAT_OK;

    switch (operation) {
        case OP_ADD:
            status = rational_add(first, second, out_result);
            break;
        case OP_SUB:
            status = rational_sub(first, second, out_result);
            break;
        case OP_MUL:
            status = rational_mul(first, second, out_result);
            break;
        case OP_DIV:
            status = rational_div(first, second, out_result);
            break;
        case OP_CMP:
            status = rational_compare(first, second, out_order);
            break;
        default:
            status = rational_sqrt(first, second, out_result);
            break;
    }
    return status;
}

/* Результат операции над двумя дробями в виде текста. */
static void operation_text(Operation operation, const char *first_text,
                           const char *second_text, char *buffer)
{
    RationalStatus status = RAT_OK;
    Rational *first = NULL;
    Rational *second = NULL;
    Rational *result = NULL;
    int order = 99;

    status = fraction(first_text, &first);
    if (status == RAT_OK) {
        status = fraction(second_text, &second);
    }
    if (status == RAT_OK) {
        status = apply(operation, first, second, &result, &order);
    }
    if (status != RAT_OK) {
        snprintf(buffer, TEXT_SIZE, "%s", status_name(status));
    } else if (operation == OP_CMP) {
        snprintf(buffer, TEXT_SIZE, "%d", order);
    } else {
        rational_text(result, buffer);
    }
    rational_destroy(&first);
    rational_destroy(&second);
    rational_destroy(&result);
}

static void check_operation(const char *name, Operation operation, const char *first_text,
                            const char *second_text, const char *expected)
{
    static const char *const symbols[] = {" + ", " - ", " * ", " / ", " ? ", ", eps "};
    char input[TEXT_SIZE];
    char actual[TEXT_SIZE];

    snprintf(input, sizeof input, "%s%s%s", first_text, symbols[operation], second_text);
    operation_text(operation, first_text, second_text, actual);
    check(name, input, expected, actual);
}

/* ---------- Т0. Длинная арифметика и учёт памяти ---------- */

static void bigint_binary_text(int operation, const char *left_text, const char *right_text,
                               char *buffer)
{
    RationalStatus status = RAT_OK;
    BigInt *left = NULL;
    BigInt *right = NULL;
    BigInt *result = NULL;
    BigInt *remainder = NULL;
    char quotient_text[TEXT_SIZE];
    char remainder_text[TEXT_SIZE];

    status = bigint_from_string(left_text, &left);
    if (status == RAT_OK) {
        status = bigint_from_string(right_text, &right);
    }
    if (status == RAT_OK) {
        switch (operation) {
            case '+':
                status = bigint_add(left, right, &result);
                break;
            case '-':
                status = bigint_sub(left, right, &result);
                break;
            case '*':
                status = bigint_mul(left, right, &result);
                break;
            case '/':
                status = bigint_divmod(left, right, &result, &remainder);
                break;
            case 'g':
                status = bigint_gcd(left, right, &result);
                break;
            default:
                snprintf(buffer, TEXT_SIZE, "%d", bigint_compare(left, right));
                break;
        }
    }
    if (status != RAT_OK) {
        snprintf(buffer, TEXT_SIZE, "%s", status_name(status));
    } else if (operation == '/') {
        bigint_text(result, quotient_text);
        bigint_text(remainder, remainder_text);
        snprintf(buffer, TEXT_SIZE, "q=%s r=%s", quotient_text, remainder_text);
    } else if (result != NULL) {
        bigint_text(result, buffer);
    }
    bigint_destroy(&left);
    bigint_destroy(&right);
    bigint_destroy(&result);
    bigint_destroy(&remainder);
}

static void check_bigint(const char *name, int operation, const char *left,
                         const char *right, const char *expected)
{
    char input[TEXT_SIZE];
    char actual[TEXT_SIZE];

    snprintf(input, sizeof input, "%s %c %s", left, operation, right);
    bigint_binary_text(operation, left, right, actual);
    check(name, input, expected, actual);
}

static void check_parse(const char *name, const char *text, const char *expected)
{
    BigInt *number = NULL;
    char actual[TEXT_SIZE];
    RationalStatus status = bigint_from_string(text, &number);

    if (status == RAT_OK) {
        bigint_text(number, actual);
    } else {
        snprintf(actual, sizeof actual, "%s", status_name(status));
    }
    check(name, text[0] == '\0' ? "(пустая строка)" : text, expected, actual);
    bigint_destroy(&number);
}

static void group_bigint(void)
{
    BigInt *number = NULL;
    void *block = NULL;
    size_t live_before = memtrack_live_bytes();
    char actual[TEXT_SIZE];
    char big_power[TEXT_SIZE];
    char expected[TEXT_SIZE];

    printf("\n== Т0. Длинная арифметика и учёт памяти ==\n");
    bigint_create(5, &number);
    snprintf(actual, sizeof actual, "length=%lu sign=%d capacity=%lu",
             (unsigned long)number->length, (int)number->sign,
             (unsigned long)number->capacity);
    check("Т0.01 bigint_create: нуль заданной ёмкости", "capacity=5",
          "length=0 sign=0 capacity=5", actual);
    bigint_destroy(&number);
    bigint_destroy(&number);
    snprintf(actual, sizeof actual, "%s, занято %lu байт",
             number == NULL ? "NULL" : "не NULL",
             (unsigned long)(memtrack_live_bytes() - live_before));
    check("Т0.02 bigint_destroy: обнуление, повторный вызов", "два вызова",
          "NULL, занято 0 байт", actual);

    check_parse("Т0.03 bigint_from_string: положительное", "123456789012345678901234567890",
                "123456789012345678901234567890");
    check_parse("Т0.04 bigint_from_string: отрицательное", "-98765432109876543210",
                "-98765432109876543210");
    check_parse("Т0.05 bigint_from_string: нуль со знаком", "-0", "0");
    check_parse("Т0.06 bigint_from_string: ведущие нули", "+000000000000123", "123");
    check_parse("Т0.07 bigint_from_string: за пределами long long",
                "9223372036854775808", "9223372036854775808");

    check_bigint("Т0.08 bigint_add: перенос через разряд", '+', "999999999", "1",
                 "1000000000");
    check_bigint("Т0.09 bigint_add: разные знаки", '+', "-1000000000000", "1",
                 "-999999999999");
    check_bigint("Т0.10 bigint_sub: отрицательный результат", '-', "5", "1000000000000000000",
                 "-999999999999999995");
    check_bigint("Т0.11 bigint_sub: равные числа", '-', "123456789123", "123456789123", "0");
    check_bigint("Т0.12 bigint_mul: 4·10^9 · 4·10^9", '*', "4000000000", "4000000000",
                 "16000000000000000000");
    check_bigint("Т0.13 bigint_mul: знаки", '*', "-123456789", "987654321",
                 "-121932631112635269");
    check_bigint("Т0.14 bigint_mul: на нуль", '*', "-5", "0", "0");
    check_bigint("Т0.15 bigint_divmod: положительные", '/', "1000000000000000000007",
                 "1000000000", "q=1000000000000 r=7");
    check_bigint("Т0.16 bigint_divmod: отрицательное делимое", '/', "-7", "2",
                 "q=-3 r=-1");
    check_bigint("Т0.17 bigint_divmod: делитель больше делимого", '/', "5", "123456789012",
                 "q=0 r=5");
    check_bigint("Т0.18 bigint_divmod: деление на нуль", '/', "5", "0",
                 "RAT_ERR_DIV_BY_ZERO");
    power_of_ten_text(40, big_power);
    snprintf(expected, sizeof expected, "q=%s r=0", "1000000000000000000000");
    check_bigint("Т0.19 bigint_divmod: 10^40 / 10^19", '/', big_power, "10000000000000000000",
                 expected);
    check_bigint("Т0.20 bigint_gcd: 48 и 18", 'g', "48", "-18", "6");
    check_bigint("Т0.21 bigint_gcd: 0 и 25", 'g', "0", "25", "25");
    check_bigint("Т0.22 bigint_gcd: большие числа", 'g', "123456789012345678901234567890",
                 "987654321098765432109876543210", "9000000000900000000090");
    check_bigint("Т0.23 bigint_compare: разные знаки", 'c', "-10", "3", "-1");
    check_bigint("Т0.24 bigint_compare: многоразрядные", 'c', "1000000000000", "999999999999",
                 "1");
    check_bigint("Т0.25 bigint_compare: равные", 'c', "-42", "-42", "0");

    live_before = memtrack_live_bytes();
    memtrack_reset_peak();
    block = rat_malloc(100);
    snprintf(actual, sizeof actual, "занято +%lu, пик +%lu",
             (unsigned long)(memtrack_live_bytes() - live_before),
             (unsigned long)(memtrack_peak_bytes() - live_before));
    rat_free(block);
    rat_free(NULL);
    check("Т0.26 rat_malloc: учёт объёма и пика", "100 байт", "занято +100, пик +100",
          actual);
    snprintf(actual, sizeof actual, "занято +%lu",
             (unsigned long)(memtrack_live_bytes() - live_before));
    check("Т0.27 rat_free: возврат объёма, rat_free(NULL)", "освобождение",
          "занято +0", actual);
    memtrack_fail_after(1);
    block = rat_malloc(8);
    number = rat_malloc(8);
    memtrack_fail_after(-1);
    snprintf(actual, sizeof actual, "1-е %s, 2-е %s", block != NULL ? "выделено" : "NULL",
             number == NULL ? "NULL" : "выделено");
    rat_free(block);
    rat_free(number);
    number = NULL;
    check("Т0.28 memtrack_fail_after(1): отказ второго выделения", "два выделения",
          "1-е выделено, 2-е NULL", actual);
}

/* ---------- Т1. Операции, сравнение, корень, double ---------- */

static void check_double(const char *name, const char *fraction_text, const char *expected)
{
    RationalStatus status = RAT_OK;
    Rational *value = NULL;
    double result = 0.0;
    char actual[TEXT_SIZE];

    status = fraction(fraction_text, &value);
    if (status == RAT_OK) {
        status = rational_to_double(value, &result);
    }
    if (status == RAT_OK) {
        snprintf(actual, sizeof actual, "%.17g", result);
    } else {
        snprintf(actual, sizeof actual, "%s", status_name(status));
    }
    check(name, fraction_text, expected, actual);
    rational_destroy(&value);
}

/* Проверка гарантии 0 <= x - sqrt(r) < eps точной арифметикой:
 * x >= 0, x^2 >= r и (x - eps < 0 или (x - eps)^2 < r). */
static void check_sqrt_bound(const char *name, const char *radicand_text,
                             const char *epsilon_text)
{
    RationalStatus status = RAT_OK;
    Rational *radicand = NULL;
    Rational *epsilon = NULL;
    Rational *root = NULL;
    Rational *square = NULL;
    Rational *lower = NULL;
    Rational *lower_square = NULL;
    int order_upper = 0;
    int order_lower = -1;
    int is_valid = 0;
    char input[TEXT_SIZE];

    status = fraction(radicand_text, &radicand);
    if (status == RAT_OK) {
        status = fraction(epsilon_text, &epsilon);
    }
    if (status == RAT_OK) {
        status = rational_sqrt(radicand, epsilon, &root);
    }
    if (status == RAT_OK) {
        status = rational_mul(root, root, &square);
    }
    if (status == RAT_OK) {
        status = rational_compare(square, radicand, &order_upper);
    }
    if (status == RAT_OK) {
        status = rational_sub(root, epsilon, &lower);
    }
    if (status == RAT_OK && !bigint_is_negative(lower->numerator)) {
        status = rational_mul(lower, lower, &lower_square);
        if (status == RAT_OK) {
            status = rational_compare(lower_square, radicand, &order_lower);
        }
    }
    is_valid = status == RAT_OK && !bigint_is_negative(root->numerator)
               && order_upper >= 0 && order_lower < 0;
    snprintf(input, sizeof input, "r = %s, eps = %s", radicand_text, epsilon_text);
    check_true(name, input, "0 <= x - sqrt(r) < eps", is_valid,
               status == RAT_OK ? "граница нарушена" : status_name(status));
    rational_destroy(&radicand);
    rational_destroy(&epsilon);
    rational_destroy(&root);
    rational_destroy(&square);
    rational_destroy(&lower);
    rational_destroy(&lower_square);
}

static void group_rational(void)
{
    char big[TEXT_SIZE];
    char big_fraction[TEXT_SIZE];
    char expected[TEXT_SIZE];
    char power_310[TEXT_SIZE];

    printf("\n== Т1. Операции над дробями, сравнение, корень, double ==\n");
    check_operation("Т1.01 Нормализация 6/(-8)", OP_ADD, "6/-8", "0", "-3/4");
    check_operation("Т1.02 Нормализация (-12)/(-18)", OP_ADD, "-12/-18", "0", "2/3");
    check_operation("Т1.03 Нормализация 0/(-25)", OP_ADD, "0/-25", "0", "0/1");
    check_operation("Т1.04 Сложение", OP_ADD, "1/6", "1/4", "5/12");
    check_operation("Т1.05 Сложение: результат — целое", OP_ADD, "1/2", "1/2", "1/1");
    check_operation("Т1.06 Сложение: два отрицательных", OP_ADD, "-1/2", "-1/3", "-5/6");
    check_operation("Т1.07 Вычитание", OP_SUB, "3/4", "5/6", "-1/12");
    check_operation("Т1.08 Вычитание равных", OP_SUB, "1/2", "2/4", "0/1");
    check_operation("Т1.09 Умножение", OP_MUL, "-2/3", "9/10", "-3/5");
    check_operation("Т1.10 Умножение: два отрицательных", OP_MUL, "-4/9", "-3/2", "2/3");
    check_operation("Т1.11 Деление", OP_DIV, "2/5", "4/15", "3/2");
    check_operation("Т1.12 Деление на отрицательную дробь", OP_DIV, "1/2", "-1/4", "-2/1");
    power_of_ten_text(30, big);
    snprintf(big_fraction, sizeof big_fraction, "1/%s", big);
    snprintf(expected, sizeof expected, "%s/1", big);
    check_operation("Т1.13 Деление на очень малую дробь", OP_DIV, "1", big_fraction, expected);
    check_operation("Т1.14 Большие числитель и знаменатель", OP_MUL,
                    "123456789012345678901234567890/7",
                    "7/123456789012345678901234567890", "1/1");
    check_operation("Т1.15 Сравнение: -2/3 > -3/4", OP_CMP, "-2/3", "-3/4", "1");
    check_operation("Т1.16 Сравнение: 3/4 = 6/8", OP_CMP, "3/4", "6/8", "0");
    check_operation("Т1.17 Сравнение: 1/3 < 1/2", OP_CMP, "1/3", "1/2", "-1");
    check_operation("Т1.18 Корень из 0", OP_SQRT, "0", "1/10", "0/1");
    check_operation("Т1.19 Корень из 1", OP_SQRT, "1", "1/1000", "1/1");
    check_operation("Т1.20 Корень из 1/4, eps = 1/1000", OP_SQRT, "1/4", "1/1000",
                    "21523361/43046720");
    check_operation("Т1.21 Корень из 2, eps = 1/1000", OP_SQRT, "2", "1/1000",
                    "665857/470832");
    check_operation("Т1.22 Корень из 2, eps = 10^-30", OP_SQRT, "2",
                    "1/1000000000000000000000000000000",
                    "4946041176255201878775086487573351061418968498177/"
                    "3497379255757941172020851852070562919437964212608");
    check_sqrt_bound("Т1.23 Гарантия погрешности: корень из 2, eps = 10^-30", "2",
                     "1/1000000000000000000000000000000");
    power_of_ten_text(60, big);
    snprintf(big_fraction, sizeof big_fraction, "1/%s", big);
    check_sqrt_bound("Т1.24 Гарантия погрешности: очень малая eps = 10^-60", "2",
                     big_fraction);
    check_sqrt_bound("Т1.25 Гарантия погрешности: r = 100 (x0 = r далеко от корня)", "100",
                     "1/1000");
    check_sqrt_bound("Т1.26 Гарантия погрешности: r = 1/3, eps = 1/7", "1/3", "1/7");
    check_double("Т1.27 rational_to_double: 3/10", "3/10", "0.29999999999999999");
    check_double("Т1.28 rational_to_double: -1/8", "-1/8", "-0.125");
    check_double("Т1.29 rational_to_double: 1/3", "1/3", "0.33333333333333331");
    power_of_ten_text(310, power_310);
    check_double("Т1.30 rational_to_double: 10^310 (не представимо)", power_310,
                 "RAT_ERR_OVERFLOW");
    snprintf(big_fraction, sizeof big_fraction, "1/%s", power_310);
    check_double("Т1.31 rational_to_double: 10^-310 (денормализованное)", big_fraction,
                 "9.9999999999999694e-311");
}

/* ---------- Т2. Ошибочные входные данные ---------- */

static void group_errors(void)
{
    static const char *const bad_strings[] = {
        "", "-", "+", "12a", "1.5", " 1", "1 2", "0x10"
    };
    Rational *first = NULL;
    Rational *zero = NULL;
    Rational *result = NULL;
    Rational *sentinel = NULL;
    BigInt *number = NULL;
    BigInt *one = NULL;
    double value = 7.0;
    int order = 99;
    size_t index = 0;
    char name[TEXT_SIZE];
    char actual[TEXT_SIZE];

    printf("\n== Т2. Ошибочные входные данные ==\n");
    for (index = 0; index < sizeof bad_strings / sizeof bad_strings[0]; index++) {
        snprintf(name, sizeof name, "Т2.%02lu Неверная строка", (unsigned long)index + 1);
        check_parse(name, bad_strings[index], "RAT_ERR_INVALID_FORMAT");
    }
    check_operation("Т2.09 Нулевой знаменатель 1/0", OP_ADD, "1/0", "1", "RAT_ERR_ZERO_DENOM");
    check_operation("Т2.10 Нулевой знаменатель 0/0", OP_ADD, "0/0", "1", "RAT_ERR_ZERO_DENOM");
    check_operation("Т2.11 Нулевой знаменатель -5/0", OP_ADD, "-5/0", "1", "RAT_ERR_ZERO_DENOM");
    check_operation("Т2.12 Деление на ноль", OP_DIV, "1/2", "0/5", "RAT_ERR_DIV_BY_ZERO");
    check_operation("Т2.13 Корень из отрицательного", OP_SQRT, "-4", "1/1000",
                    "RAT_ERR_NEGATIVE_SQRT");
    check_operation("Т2.14 Точность eps = 0", OP_SQRT, "4", "0", "RAT_ERR_INVALID_EPS");
    check_operation("Т2.15 Точность eps < 0", OP_SQRT, "4", "-1/5", "RAT_ERR_INVALID_EPS");

    fraction("1/2", &first);
    fraction("0", &zero);
    sentinel = first;
    result = sentinel;
    snprintf(actual, sizeof actual, "%s %s %s %s %s %s",
             status_name(rational_add(NULL, first, &result)),
             status_name(rational_sub(first, NULL, &result)),
             status_name(rational_mul(first, first, NULL)),
             status_name(rational_compare(first, NULL, &order)),
             status_name(rational_to_double(NULL, &value)),
             status_name(rational_sqrt(first, NULL, &result)));
    check("Т2.16 Нулевые указатели в операциях", "NULL вместо операнда или результата",
          "RAT_ERR_NULL_PTR RAT_ERR_NULL_PTR RAT_ERR_NULL_PTR RAT_ERR_NULL_PTR "
          "RAT_ERR_NULL_PTR RAT_ERR_NULL_PTR", actual);
    snprintf(actual, sizeof actual, "%s %s %s",
             status_name(rational_create(NULL, NULL, &result)),
             status_name(bigint_from_string(NULL, &number)),
             status_name(rational_destroy(NULL)));
    check("Т2.17 Нулевые указатели при создании и уничтожении",
          "rational_create(NULL), bigint_from_string(NULL), rational_destroy(NULL)",
          "RAT_ERR_NULL_PTR RAT_ERR_NULL_PTR RAT_ERR_NULL_PTR", actual);
    rational_div(first, zero, &result);
    rational_compare(first, NULL, &order);
    rational_to_double(NULL, &value);
    snprintf(actual, sizeof actual, "%s, order=%d, value=%g",
             result == sentinel ? "не изменён" : "изменён", order, value);
    check("Т2.18 Выходные параметры при ошибке не меняются", "ошибочные вызовы",
          "не изменён, order=99, value=7", actual);
    bigint_from_long(1, &one);
    result = NULL;
    rational_destroy(&first);
    snprintf(actual, sizeof actual, "%s, %s", status_name(rational_destroy(&first)),
             first == NULL ? "NULL" : "не NULL");
    check("Т2.19 Повторное rational_destroy", "дважды для одной дроби", "RAT_OK, NULL",
          actual);
    rational_destroy(&zero);
    bigint_destroy(&one);
}

/* ---------- Т3. Отказы выделения памяти ---------- */

static void check_allocation_failures(const char *name, Operation operation,
                                      const char *first_text, const char *second_text,
                                      const char *expected)
{
    RationalStatus status = RAT_ERR_MEMORY_ALLOC;
    Rational *first = NULL;
    Rational *second = NULL;
    Rational *sentinel_value = NULL;
    Rational *result = NULL;
    int order = 99;
    long failure_index = 0;
    long failures = 0;
    int is_consistent = 1;
    size_t live_before = 0;
    char actual[TEXT_SIZE];
    char result_text[TEXT_SIZE];
    char input[TEXT_SIZE];

    fraction(first_text, &first);
    fraction(second_text, &second);
    fraction("12345/678", &sentinel_value);
    rational_text(sentinel_value, result_text);
    live_before = memtrack_live_bytes();
    while (status == RAT_ERR_MEMORY_ALLOC) {
        memtrack_fail_after(failure_index);
        result = sentinel_value;
        order = 99;
        status = apply(operation, first, second, &result, &order);
        memtrack_fail_after(-1);
        if (status == RAT_ERR_MEMORY_ALLOC) {
            failures++;
            if (result != sentinel_value || order != 99
                || memtrack_live_bytes() != live_before) {
                is_consistent = 0;
            }
        }
        failure_index++;
    }
    rational_text(sentinel_value, actual);
    if (strcmp(actual, result_text) != 0) {
        is_consistent = 0;
    }
    if (status != RAT_OK) {
        snprintf(result_text, sizeof result_text, "%s", status_name(status));
    } else if (operation == OP_CMP) {
        snprintf(result_text, sizeof result_text, "%d", order);
    } else {
        rational_text(result, result_text);
        rational_destroy(&result);
    }
    snprintf(actual, sizeof actual, "%s; после отказов %s; результат %s",
             failures > 0 ? "отказы были" : "отказов нет",
             is_consistent ? "выход не изменён, утечек нет" : "НАРУШЕНИЕ", result_text);
    snprintf(input, sizeof input, "%s, %s; имитировано отказов: %ld", first_text, second_text,
             failures);
    {
        char full_expected[TEXT_SIZE];
        snprintf(full_expected, sizeof full_expected,
                 "отказы были; после отказов выход не изменён, утечек нет; результат %s",
                 expected);
        check(name, input, full_expected, actual);
    }
    rational_destroy(&first);
    rational_destroy(&second);
    rational_destroy(&sentinel_value);
}

static void group_allocation_failures(void)
{
    printf("\n== Т3. Отказы выделения памяти ==\n");
    check_allocation_failures("Т3.01 add", OP_ADD, "1/6", "1/4", "5/12");
    check_allocation_failures("Т3.02 sub", OP_SUB, "3/4", "5/6", "-1/12");
    check_allocation_failures("Т3.03 mul", OP_MUL, "-2/3", "9/10", "-3/5");
    check_allocation_failures("Т3.04 div", OP_DIV, "2/5", "4/15", "3/2");
    check_allocation_failures("Т3.05 cmp", OP_CMP, "-2/3", "-3/4", "1");
    check_allocation_failures("Т3.06 sqrt", OP_SQRT, "2", "1/1000", "665857/470832");
}

/* ---------- Т4. Массовое создание и уничтожение ---------- */

static void group_mass(void)
{
    RationalStatus status = RAT_OK;
    Rational *value = NULL;
    Rational *other = NULL;
    Rational *sum = NULL;
    size_t live_before = memtrack_live_bytes();
    long index = 0;
    char actual[TEXT_SIZE];

    printf("\n== Т4. Массовое создание и уничтожение ==\n");
    memtrack_reset_peak();
    for (index = 0; status == RAT_OK && index < 100000; index++) {
        status = rational_from_long(index, &value);
        if (status == RAT_OK) {
            status = rational_from_long(-index, &other);
        }
        if (status == RAT_OK) {
            status = rational_add(value, other, &sum);
        }
        rational_destroy(&value);
        rational_destroy(&other);
        rational_destroy(&sum);
    }
    snprintf(actual, sizeof actual, "%s, циклов %ld, занято %lu байт, пик %lu байт",
             status_name(status), index,
             (unsigned long)(memtrack_live_bytes() - live_before),
             (unsigned long)(memtrack_peak_bytes() - live_before));
    check_true("Т4.01 100000 циклов создания, сложения и уничтожения", "i и -i, i < 100000",
               "RAT_OK, циклов 100000, занято 0 байт",
               status == RAT_OK && index == 100000
                   && memtrack_live_bytes() == live_before, actual);
    printf("       (фактически: %s)\n", actual);
}

int main(void)
{
    char actual[TEXT_SIZE];

    group_bigint();
    group_rational();
    group_errors();
    group_allocation_failures();
    group_mass();
    printf("\n== Итог ==\n");
    snprintf(actual, sizeof actual, "%lu", (unsigned long)memtrack_live_bytes());
    check("Утечки после всех проверок", "memtrack_live_bytes()", "0", actual);
    printf("Total: %d\nPassed: %d\nFailed: %d\n", total_checks, passed_checks,
           total_checks - passed_checks);
    printf("Проверок выполнено: %d, пройдено: %d\n", total_checks, passed_checks);
    return (passed_checks == total_checks) ? EXIT_SUCCESS : EXIT_FAILURE;
}
