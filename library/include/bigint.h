/* bigint.h — длинные целые числа в системе счисления с основанием 10^9.
 *
 * Инварианты числа BigInt:
 *   1) старший разряд ненулевой: digits[length - 1] != 0 при length > 0;
 *   2) нуль представляется как length = 0 и sign = BIGINT_SIGN_ZERO;
 *   3) length <= capacity, digits != NULL у любого созданного числа.
 * Все подпрограммы, способные завершиться ошибкой, возвращают RationalStatus
 * и записывают результат в выходной параметр только при RAT_OK. */
#ifndef RATIONAL_BIGINT_H
#define RATIONAL_BIGINT_H

#include <stddef.h>
#include <stdint.h>

#include "status.h"

#define BIGINT_BASE 1000000000u
#define BIGINT_BASE_DIGITS 9

typedef enum {
    BIGINT_SIGN_ZERO     = 0,
    BIGINT_SIGN_POSITIVE = 1,
    BIGINT_SIGN_NEGATIVE = 2
} BigIntSign;

typedef struct {
    size_t   sign : 2;   /* значение BigIntSign                    */
    size_t   length;     /* число значащих разрядов                */
    size_t   capacity;   /* ёмкость массива разрядов               */
    uint32_t *digits;    /* разряды от младшего к старшему         */
} BigInt;

/* Создание, копирование и уничтожение. */
RationalStatus bigint_create(size_t capacity, BigInt **out_number);
RationalStatus bigint_copy(const BigInt *source, BigInt **out_copy);
RationalStatus bigint_from_long(long value, BigInt **out_number);
RationalStatus bigint_from_string(const char *text, BigInt **out_number);
void bigint_destroy(BigInt **number_ref);

/* Преобразование в десятичную строку; строка освобождается rat_free. */
RationalStatus bigint_to_string(const BigInt *number, char **out_text);
size_t bigint_decimal_digits(const BigInt *number);

/* Сравнение: -1, 0 или 1 (left < right, равны, left > right). */
int bigint_compare(const BigInt *left, const BigInt *right);

/* Арифметика: результат — новое число. */
RationalStatus bigint_add(const BigInt *left, const BigInt *right, BigInt **out_sum);
RationalStatus bigint_sub(const BigInt *left, const BigInt *right,
                          BigInt **out_difference);
RationalStatus bigint_mul(const BigInt *left, const BigInt *right,
                          BigInt **out_product);
/* Деление с отбрасыванием дробной части: частное округляется к нулю,
 * остаток имеет знак делимого. Любой из выходов может быть NULL. */
RationalStatus bigint_divmod(const BigInt *dividend, const BigInt *divisor,
                             BigInt **out_quotient, BigInt **out_remainder);
/* НОД модулей (алгоритм Евклида); НОД(0, 0) = 0. */
RationalStatus bigint_gcd(const BigInt *left, const BigInt *right, BigInt **out_gcd);

/* Проверки и изменения на месте. */
int bigint_is_zero(const BigInt *number);
int bigint_is_one(const BigInt *number);
int bigint_is_negative(const BigInt *number);
void bigint_negate(BigInt *number);
void bigint_set_one(BigInt *number);
void bigint_trim(BigInt *number);

#endif
