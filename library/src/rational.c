/* rational.c — память дробей, нормализация, операции, сравнение,
 * преобразование в double. */
#define __USE_MINGW_ANSI_STDIO 1  /* C99-совместимые printf/strtod в MinGW */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "rational.h"

/* ---------- проверки ---------- */

int rational_is_defined(const Rational *value)
{
    return value != NULL && value->numerator != NULL && value->denominator != NULL;
}

int rational_has_zero_denominator(const Rational *first, const Rational *second)
{
    return bigint_is_zero(first->denominator) || bigint_is_zero(second->denominator);
}

/* ---------- создание и уничтожение ---------- */

RationalStatus rational_assemble(BigInt **numerator_ref, BigInt **denominator_ref,
                                 Rational **out_rational)
{
    RationalStatus status = RAT_OK;
    Rational *value = NULL;

    if (numerator_ref == NULL || denominator_ref == NULL || out_rational == NULL
        || *numerator_ref == NULL || *denominator_ref == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK) {
        value = rat_malloc(sizeof *value);
        status = (value == NULL) ? RAT_ERR_MEMORY_ALLOC : RAT_OK;
    }
    if (status == RAT_OK) {
        value->numerator = *numerator_ref;
        value->denominator = *denominator_ref;
        *numerator_ref = NULL;
        *denominator_ref = NULL;
        status = rational_normalize(value);
        if (status != RAT_OK) {
            rational_destroy(&value);
        }
    }
    if (status == RAT_OK) {
        *out_rational = value;
    }
    return status;
}

RationalStatus rational_create(const BigInt *numerator, const BigInt *denominator,
                               Rational **out_rational)
{
    RationalStatus status = RAT_OK;
    BigInt *numerator_copy = NULL;
    BigInt *denominator_copy = NULL;

    if (numerator == NULL || denominator == NULL || out_rational == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && bigint_is_zero(denominator)) {
        status = RAT_ERR_ZERO_DENOM;
    }
    if (status == RAT_OK) {
        status = bigint_copy(numerator, &numerator_copy);
    }
    if (status == RAT_OK) {
        status = bigint_copy(denominator, &denominator_copy);
    }
    if (status == RAT_OK) {
        status = rational_assemble(&numerator_copy, &denominator_copy, out_rational);
    }
    bigint_destroy(&numerator_copy);
    bigint_destroy(&denominator_copy);
    return status;
}

RationalStatus rational_destroy(Rational **rational_ref)
{
    RationalStatus status = RAT_OK;

    if (rational_ref == NULL) {
        status = RAT_ERR_NULL_PTR;
    } else if (*rational_ref != NULL) {
        bigint_destroy(&(*rational_ref)->numerator);
        bigint_destroy(&(*rational_ref)->denominator);
        rat_free(*rational_ref);
        *rational_ref = NULL;
    }
    return status;
}

RationalStatus rational_copy(const Rational *source, Rational **out_copy)
{
    RationalStatus status = RAT_OK;
    BigInt *numerator = NULL;
    BigInt *denominator = NULL;

    if (!rational_is_defined(source) || out_copy == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK) {
        status = bigint_copy(source->numerator, &numerator);
    }
    if (status == RAT_OK) {
        status = bigint_copy(source->denominator, &denominator);
    }
    if (status == RAT_OK) {
        status = rational_assemble(&numerator, &denominator, out_copy);
    }
    bigint_destroy(&numerator);
    bigint_destroy(&denominator);
    return status;
}

RationalStatus rational_from_long(long value, Rational **out_rational)
{
    RationalStatus status = RAT_OK;
    BigInt *numerator = NULL;
    BigInt *denominator = NULL;

    if (out_rational == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK) {
        status = bigint_from_long(value, &numerator);
    }
    if (status == RAT_OK) {
        status = bigint_from_long(1, &denominator);
    }
    if (status == RAT_OK) {
        status = rational_assemble(&numerator, &denominator, out_rational);
    }
    bigint_destroy(&numerator);
    bigint_destroy(&denominator);
    return status;
}

/* ---------- нормализация ---------- */

/* Делит числитель и знаменатель на divisor; при ошибке дробь не меняется. */
static RationalStatus rational_reduce_by(Rational *value, const BigInt *divisor)
{
    RationalStatus status = RAT_OK;
    BigInt *new_numerator = NULL;
    BigInt *new_denominator = NULL;

    status = bigint_divmod(value->numerator, divisor, &new_numerator, NULL);
    if (status == RAT_OK) {
        status = bigint_divmod(value->denominator, divisor, &new_denominator, NULL);
    }
    if (status == RAT_OK) {
        bigint_destroy(&value->numerator);
        bigint_destroy(&value->denominator);
        value->numerator = new_numerator;
        value->denominator = new_denominator;
        new_numerator = NULL;
        new_denominator = NULL;
    }
    bigint_destroy(&new_numerator);
    bigint_destroy(&new_denominator);
    return status;
}

RationalStatus rational_normalize(Rational *value)
{
    RationalStatus status = RAT_OK;
    BigInt *gcd_value = NULL;

    if (!rational_is_defined(value)) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && bigint_is_zero(value->denominator)) {
        status = RAT_ERR_ZERO_DENOM;
    }
    if (status == RAT_OK) {
        if (bigint_is_zero(value->numerator)) {
            bigint_set_one(value->denominator);
        } else {
            if (bigint_is_negative(value->denominator)) {
                bigint_negate(value->numerator);
                bigint_negate(value->denominator);
            }
            status = bigint_gcd(value->numerator, value->denominator, &gcd_value);
            if (status == RAT_OK && !bigint_is_one(gcd_value)) {
                status = rational_reduce_by(value, gcd_value);
            }
            bigint_destroy(&gcd_value);
        }
    }
    return status;
}

/* ---------- операции ---------- */

/* Перекрёстные произведения a·d и c·b для дробей a/b и c/d. */
static RationalStatus rational_cross_products(const Rational *first, const Rational *second,
                                              BigInt **out_left, BigInt **out_right)
{
    RationalStatus status = RAT_OK;
    BigInt *left_product = NULL;
    BigInt *right_product = NULL;

    status = bigint_mul(first->numerator, second->denominator, &left_product);
    if (status == RAT_OK) {
        status = bigint_mul(second->numerator, first->denominator, &right_product);
    }
    if (status == RAT_OK) {
        *out_left = left_product;
        *out_right = right_product;
        left_product = NULL;
        right_product = NULL;
    }
    bigint_destroy(&left_product);
    bigint_destroy(&right_product);
    return status;
}

RationalStatus rational_add(const Rational *first, const Rational *second,
                            Rational **out_sum)
{
    RationalStatus status = RAT_OK;
    BigInt *left_product = NULL;
    BigInt *right_product = NULL;
    BigInt *sum_numerator = NULL;
    BigInt *sum_denominator = NULL;
    Rational *sum_value = NULL;

    if (!rational_is_defined(first) || !rational_is_defined(second)
        || out_sum == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && rational_has_zero_denominator(first, second)) {
        status = RAT_ERR_ZERO_DENOM;
    }
    if (status == RAT_OK) {
        status = rational_cross_products(first, second,
                                         &left_product, &right_product);
    }
    if (status == RAT_OK) {
        status = bigint_add(left_product, right_product, &sum_numerator);
    }
    if (status == RAT_OK) {
        status = bigint_mul(first->denominator, second->denominator,
                            &sum_denominator);
    }
    if (status == RAT_OK) {
        status = rational_assemble(&sum_numerator, &sum_denominator, &sum_value);
    }
    bigint_destroy(&left_product);
    bigint_destroy(&right_product);
    bigint_destroy(&sum_numerator);
    bigint_destroy(&sum_denominator);
    if (status == RAT_OK) {
        *out_sum = sum_value;
    }
    return status;
}

RationalStatus rational_sub(const Rational *minuend, const Rational *subtrahend,
                            Rational **out_difference)
{
    RationalStatus status = RAT_OK;
    BigInt *left_product = NULL;
    BigInt *right_product = NULL;
    BigInt *difference_numerator = NULL;
    BigInt *difference_denominator = NULL;
    Rational *difference_value = NULL;

    if (!rational_is_defined(minuend) || !rational_is_defined(subtrahend)
        || out_difference == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && rational_has_zero_denominator(minuend, subtrahend)) {
        status = RAT_ERR_ZERO_DENOM;
    }
    if (status == RAT_OK) {
        status = rational_cross_products(minuend, subtrahend,
                                         &left_product, &right_product);
    }
    if (status == RAT_OK) {
        status = bigint_sub(left_product, right_product, &difference_numerator);
    }
    if (status == RAT_OK) {
        status = bigint_mul(minuend->denominator, subtrahend->denominator,
                            &difference_denominator);
    }
    if (status == RAT_OK) {
        status = rational_assemble(&difference_numerator, &difference_denominator,
                                   &difference_value);
    }
    bigint_destroy(&left_product);
    bigint_destroy(&right_product);
    bigint_destroy(&difference_numerator);
    bigint_destroy(&difference_denominator);
    if (status == RAT_OK) {
        *out_difference = difference_value;
    }
    return status;
}

RationalStatus rational_mul(const Rational *first_factor, const Rational *second_factor,
                            Rational **out_product)
{
    RationalStatus status = RAT_OK;
    BigInt *product_numerator = NULL;
    BigInt *product_denominator = NULL;
    Rational *product_value = NULL;

    if (!rational_is_defined(first_factor) || !rational_is_defined(second_factor)
        || out_product == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && rational_has_zero_denominator(first_factor, second_factor)) {
        status = RAT_ERR_ZERO_DENOM;
    }
    if (status == RAT_OK) {
        status = bigint_mul(first_factor->numerator, second_factor->numerator,
                            &product_numerator);
    }
    if (status == RAT_OK) {
        status = bigint_mul(first_factor->denominator, second_factor->denominator,
                            &product_denominator);
    }
    if (status == RAT_OK) {
        status = rational_assemble(&product_numerator, &product_denominator,
                                   &product_value);
    }
    bigint_destroy(&product_numerator);
    bigint_destroy(&product_denominator);
    if (status == RAT_OK) {
        *out_product = product_value;
    }
    return status;
}

RationalStatus rational_div(const Rational *dividend, const Rational *divisor,
                            Rational **out_quotient)
{
    RationalStatus status = RAT_OK;
    BigInt *quotient_numerator = NULL;
    BigInt *quotient_denominator = NULL;
    Rational *quotient_value = NULL;

    if (!rational_is_defined(dividend) || !rational_is_defined(divisor)
        || out_quotient == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && rational_has_zero_denominator(dividend, divisor)) {
        status = RAT_ERR_ZERO_DENOM;
    }
    if (status == RAT_OK && bigint_is_zero(divisor->numerator)) {
        status = RAT_ERR_DIV_BY_ZERO;
    }
    if (status == RAT_OK) {
        status = bigint_mul(dividend->numerator, divisor->denominator,
                            &quotient_numerator);
    }
    if (status == RAT_OK) {
        status = bigint_mul(dividend->denominator, divisor->numerator,
                            &quotient_denominator);
    }
    if (status == RAT_OK) {
        status = rational_assemble(&quotient_numerator, &quotient_denominator,
                                   &quotient_value);
    }
    bigint_destroy(&quotient_numerator);
    bigint_destroy(&quotient_denominator);
    if (status == RAT_OK) {
        *out_quotient = quotient_value;
    }
    return status;
}

RationalStatus rational_compare(const Rational *left, const Rational *right,
                                int *out_order)
{
    RationalStatus status = RAT_OK;
    BigInt *left_product = NULL;
    BigInt *right_product = NULL;

    if (!rational_is_defined(left) || !rational_is_defined(right) || out_order == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && rational_has_zero_denominator(left, right)) {
        status = RAT_ERR_ZERO_DENOM;
    }
    if (status == RAT_OK) {
        status = rational_cross_products(left, right, &left_product, &right_product);
    }
    if (status == RAT_OK) {
        *out_order = bigint_compare(left_product, right_product);
    }
    bigint_destroy(&left_product);
    bigint_destroy(&right_product);
    return status;
}

/* ---------- преобразование в double ---------- */

/* Текст целого числа q = trunc(|a| * 10^shift / b) со знаком дроби. */
static RationalStatus rational_scaled_text(const Rational *value, size_t shift,
                                           char **out_text)
{
    RationalStatus status = RAT_OK;
    BigInt *power = NULL;
    BigInt *scaled = NULL;
    BigInt *quotient = NULL;
    size_t zero_digits = shift / BIGINT_BASE_DIGITS;
    size_t index = 0;
    uint32_t top_digit = 1;

    for (index = 0; index < shift % BIGINT_BASE_DIGITS; index++) {
        top_digit *= 10u;
    }
    if (zero_digits == SIZE_MAX) {
        status = RAT_ERR_OVERFLOW;
    }
    if (status == RAT_OK) {
        status = bigint_create(zero_digits + 1, &power);
    }
    if (status == RAT_OK) {
        power->digits[zero_digits] = top_digit;
        power->length = zero_digits + 1;
        power->sign = BIGINT_SIGN_POSITIVE;
        status = bigint_mul(value->numerator, power, &scaled);
    }
    if (status == RAT_OK) {
        status = bigint_divmod(scaled, value->denominator, &quotient, NULL);
    }
    if (status == RAT_OK) {
        status = bigint_to_string(quotient, out_text);
    }
    bigint_destroy(&power);
    bigint_destroy(&scaled);
    bigint_destroy(&quotient);
    return status;
}

RationalStatus rational_to_double(const Rational *value, double *out_double)
{
    RationalStatus status = RAT_OK;
    char *quotient_text = NULL;
    char *number_text = NULL;
    size_t shift = 0;
    size_t numerator_digits = 0;
    size_t denominator_digits = 0;
    double result = 0.0;

    if (!rational_is_defined(value) || out_double == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && bigint_is_zero(value->denominator)) {
        status = RAT_ERR_ZERO_DENOM;
    }
    if (status == RAT_OK && !bigint_is_zero(value->numerator)) {
        numerator_digits = bigint_decimal_digits(value->numerator);
        denominator_digits = bigint_decimal_digits(value->denominator);
        shift = (40 + denominator_digits > numerator_digits)
                    ? 40 + denominator_digits - numerator_digits : 0;
        status = rational_scaled_text(value, shift, &quotient_text);
        if (status == RAT_OK) {
            number_text = rat_malloc(strlen(quotient_text) + 32);
            status = (number_text == NULL) ? RAT_ERR_MEMORY_ALLOC : RAT_OK;
        }
        if (status == RAT_OK) {
            sprintf(number_text, "%se-%lu", quotient_text, (unsigned long)shift);
            result = strtod(number_text, NULL);
            status = isinf(result) ? RAT_ERR_OVERFLOW : RAT_OK;
        }
    }
    rat_free(quotient_text);
    rat_free(number_text);
    if (status == RAT_OK) {
        *out_double = result;
    }
    return status;
}
