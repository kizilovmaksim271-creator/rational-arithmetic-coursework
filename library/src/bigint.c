/* bigint.c — длинная целочисленная арифметика по основанию 10^9. */
#define __USE_MINGW_ANSI_STDIO 1  /* C99-совместимые printf/strtod в MinGW */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "bigint.h"
#include "memtrack.h"

/* ---------- вспомогательные подпрограммы ---------- */

static int digits_count_is_valid(size_t count)
{
    return count <= (SIZE_MAX - 1) / sizeof(uint32_t);
}

/* Сравнение модулей: -1, 0 или 1. */
static int bigint_compare_abs(const BigInt *left, const BigInt *right)
{
    int order = 0;
    size_t index = 0;

    if (left->length != right->length) {
        order = (left->length > right->length) ? 1 : -1;
    } else {
        index = left->length;
        while (order == 0 && index > 0) {
            index--;
            if (left->digits[index] != right->digits[index]) {
                order = (left->digits[index] > right->digits[index]) ? 1 : -1;
            }
        }
    }
    return order;
}

/* |left| + |right| -> новое неотрицательное число. */
static RationalStatus bigint_add_abs(const BigInt *left, const BigInt *right,
                                     BigInt **out_sum)
{
    RationalStatus status = RAT_OK;
    BigInt *sum = NULL;
    const BigInt *longer = (left->length >= right->length) ? left : right;
    const BigInt *shorter = (longer == left) ? right : left;
    size_t index = 0;
    uint32_t carry = 0;
    uint32_t current = 0;

    if (longer->length == SIZE_MAX) {
        status = RAT_ERR_OVERFLOW;
    }
    if (status == RAT_OK) {
        status = bigint_create(longer->length + 1, &sum);
    }
    if (status == RAT_OK) {
        for (index = 0; index < longer->length; index++) {
            current = longer->digits[index] + carry;
            if (index < shorter->length) {
                current += shorter->digits[index];
            }
            carry = (current >= BIGINT_BASE) ? 1u : 0u;
            sum->digits[index] = current - carry * BIGINT_BASE;
        }
        sum->digits[longer->length] = carry;
        sum->length = longer->length + 1;
        sum->sign = BIGINT_SIGN_POSITIVE;
        bigint_trim(sum);
        *out_sum = sum;
    }
    return status;
}

/* |larger| - |smaller| при |larger| >= |smaller| -> новое число. */
static RationalStatus bigint_sub_abs(const BigInt *larger, const BigInt *smaller,
                                     BigInt **out_difference)
{
    RationalStatus status = RAT_OK;
    BigInt *difference = NULL;
    size_t index = 0;
    int64_t current = 0;
    int64_t borrow = 0;

    status = bigint_create(larger->length, &difference);
    if (status == RAT_OK) {
        for (index = 0; index < larger->length; index++) {
            current = (int64_t)larger->digits[index] - borrow;
            if (index < smaller->length) {
                current -= smaller->digits[index];
            }
            borrow = (current < 0) ? 1 : 0;
            difference->digits[index] = (uint32_t)(current + borrow * BIGINT_BASE);
        }
        difference->length = larger->length;
        difference->sign = BIGINT_SIGN_POSITIVE;
        bigint_trim(difference);
        *out_difference = difference;
    }
    return status;
}

/* Сложение со знаками: left + (negate_right ? -right : right). */
static RationalStatus bigint_add_signed(const BigInt *left, const BigInt *right,
                                        int negate_right, BigInt **out_result)
{
    RationalStatus status = RAT_OK;
    BigInt *result = NULL;
    int left_negative = bigint_is_negative(left);
    int right_negative = bigint_is_negative(right) != negate_right;
    int abs_order = 0;

    if (bigint_is_zero(right)) {
        status = bigint_copy(left, &result);
    } else if (bigint_is_zero(left)) {
        status = bigint_copy(right, &result);
        if (status == RAT_OK && negate_right) {
            bigint_negate(result);
        }
    } else if (left_negative == right_negative) {
        status = bigint_add_abs(left, right, &result);
        if (status == RAT_OK && left_negative) {
            bigint_negate(result);
        }
    } else {
        abs_order = bigint_compare_abs(left, right);
        if (abs_order >= 0) {
            status = bigint_sub_abs(left, right, &result);
            if (status == RAT_OK && left_negative) {
                bigint_negate(result);
            }
        } else {
            status = bigint_sub_abs(right, left, &result);
            if (status == RAT_OK && right_negative) {
                bigint_negate(result);
            }
        }
    }
    if (status == RAT_OK) {
        *out_result = result;
    }
    return status;
}

/* remainder = remainder * BASE + digit (ёмкости должно хватать). */
static void bigint_shift_in_digit(BigInt *remainder, uint32_t digit)
{
    if (remainder->length > 0) {
        memmove(remainder->digits + 1, remainder->digits,
                remainder->length * sizeof(uint32_t));
        remainder->digits[0] = digit;
        remainder->length++;
    } else if (digit != 0) {
        remainder->digits[0] = digit;
        remainder->length = 1;
    }
    remainder->sign = (remainder->length > 0) ? BIGINT_SIGN_POSITIVE : BIGINT_SIGN_ZERO;
}

/* target = |source| * factor, factor < BASE (ёмкости должно хватать). */
static void bigint_mul_small_into(const BigInt *source, uint32_t factor, BigInt *target)
{
    size_t index = 0;
    uint64_t carry = 0;
    uint64_t current = 0;

    for (index = 0; index < source->length; index++) {
        current = (uint64_t)source->digits[index] * factor + carry;
        target->digits[index] = (uint32_t)(current % BIGINT_BASE);
        carry = current / BIGINT_BASE;
    }
    target->digits[source->length] = (uint32_t)carry;
    target->length = source->length + 1;
    target->sign = BIGINT_SIGN_POSITIVE;
    bigint_trim(target);
}

/* target = target - subtrahend для модулей, |target| >= |subtrahend|. */
static void bigint_sub_abs_in_place(BigInt *target, const BigInt *subtrahend)
{
    size_t index = 0;
    int64_t current = 0;
    int64_t borrow = 0;

    for (index = 0; index < target->length; index++) {
        current = (int64_t)target->digits[index] - borrow;
        if (index < subtrahend->length) {
            current -= subtrahend->digits[index];
        }
        borrow = (current < 0) ? 1 : 0;
        target->digits[index] = (uint32_t)(current + borrow * BIGINT_BASE);
    }
    bigint_trim(target);
}

/* ---------- создание, копирование, уничтожение ---------- */

RationalStatus bigint_create(size_t capacity, BigInt **out_number)
{
    RationalStatus status = RAT_OK;
    BigInt *number = NULL;
    size_t real_capacity = (capacity == 0) ? 1 : capacity;

    if (out_number == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && !digits_count_is_valid(real_capacity)) {
        status = RAT_ERR_OVERFLOW;
    }
    if (status == RAT_OK) {
        number = rat_malloc(sizeof *number);
        status = (number == NULL) ? RAT_ERR_MEMORY_ALLOC : RAT_OK;
    }
    if (status == RAT_OK) {
        number->digits = rat_malloc(real_capacity * sizeof(uint32_t));
        if (number->digits == NULL) {
            rat_free(number);
            number = NULL;
            status = RAT_ERR_MEMORY_ALLOC;
        }
    }
    if (status == RAT_OK) {
        memset(number->digits, 0, real_capacity * sizeof(uint32_t));
        number->sign = BIGINT_SIGN_ZERO;
        number->length = 0;
        number->capacity = real_capacity;
        *out_number = number;
    }
    return status;
}

RationalStatus bigint_copy(const BigInt *source, BigInt **out_copy)
{
    RationalStatus status = RAT_OK;
    BigInt *copy = NULL;

    if (source == NULL || out_copy == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK) {
        status = bigint_create(source->length, &copy);
    }
    if (status == RAT_OK) {
        if (source->length > 0) {
            memcpy(copy->digits, source->digits, source->length * sizeof(uint32_t));
        }
        copy->length = source->length;
        copy->sign = source->sign;
        *out_copy = copy;
    }
    return status;
}

RationalStatus bigint_from_long(long value, BigInt **out_number)
{
    RationalStatus status = RAT_OK;
    BigInt *number = NULL;
    unsigned long magnitude = (value < 0) ? 0ul - (unsigned long)value
                                          : (unsigned long)value;

    status = bigint_create(3, &number);
    if (status == RAT_OK) {
        while (magnitude > 0) {
            number->digits[number->length] = (uint32_t)(magnitude % BIGINT_BASE);
            number->length++;
            magnitude /= BIGINT_BASE;
        }
        number->sign = (number->length == 0) ? BIGINT_SIGN_ZERO
                       : (value < 0) ? BIGINT_SIGN_NEGATIVE : BIGINT_SIGN_POSITIVE;
        *out_number = number;
    }
    return status;
}

RationalStatus bigint_from_string(const char *text, BigInt **out_number)
{
    RationalStatus status = RAT_OK;
    BigInt *number = NULL;
    const char *digits_start = NULL;
    size_t digit_count = 0;
    size_t index = 0;
    size_t chunk_end = 0;
    size_t chunk_start = 0;
    uint32_t chunk_value = 0;
    int is_negative = 0;

    if (text == NULL || out_number == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK) {
        digits_start = text;
        if (*digits_start == '+' || *digits_start == '-') {
            is_negative = (*digits_start == '-');
            digits_start++;
        }
        digit_count = strlen(digits_start);
        status = (digit_count == 0) ? RAT_ERR_INVALID_FORMAT : RAT_OK;
        for (index = 0; status == RAT_OK && index < digit_count; index++) {
            if (digits_start[index] < '0' || digits_start[index] > '9') {
                status = RAT_ERR_INVALID_FORMAT;
            }
        }
    }
    if (status == RAT_OK) {
        status = bigint_create(digit_count / BIGINT_BASE_DIGITS + 1, &number);
    }
    if (status == RAT_OK) {
        /* Разряды набираются с конца строки по 9 цифр. */
        chunk_end = digit_count;
        while (chunk_end > 0) {
            chunk_start = (chunk_end > BIGINT_BASE_DIGITS) ? chunk_end - BIGINT_BASE_DIGITS : 0;
            chunk_value = 0;
            for (index = chunk_start; index < chunk_end; index++) {
                chunk_value = chunk_value * 10u + (uint32_t)(digits_start[index] - '0');
            }
            number->digits[number->length] = chunk_value;
            number->length++;
            chunk_end = chunk_start;
        }
        number->sign = is_negative ? BIGINT_SIGN_NEGATIVE : BIGINT_SIGN_POSITIVE;
        bigint_trim(number);
        *out_number = number;
    }
    return status;
}

void bigint_destroy(BigInt **number_ref)
{
    if (number_ref != NULL && *number_ref != NULL) {
        rat_free((*number_ref)->digits);
        rat_free(*number_ref);
        *number_ref = NULL;
    }
}

/* ---------- преобразование в строку ---------- */

size_t bigint_decimal_digits(const BigInt *number)
{
    size_t count = 1;
    uint32_t top = 0;

    if (number != NULL && number->length > 0) {
        top = number->digits[number->length - 1];
        count = (number->length - 1) * BIGINT_BASE_DIGITS;
        while (top > 0) {
            count++;
            top /= 10u;
        }
    }
    return count;
}

RationalStatus bigint_to_string(const BigInt *number, char **out_text)
{
    RationalStatus status = RAT_OK;
    char *text = NULL;
    char *position = NULL;
    size_t digit_count = 0;
    size_t index = 0;
    size_t size = 0;
    int written = 0;

    if (number == NULL || out_text == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK) {
        digit_count = bigint_decimal_digits(number);
        status = (digit_count > SIZE_MAX - 2) ? RAT_ERR_OVERFLOW : RAT_OK;
    }
    if (status == RAT_OK) {
        size = digit_count + 2 + BIGINT_BASE_DIGITS;
        text = rat_malloc(size);
        status = (text == NULL) ? RAT_ERR_MEMORY_ALLOC : RAT_OK;
    }
    if (status == RAT_OK) {
        position = text;
        if (number->length == 0) {
            strcpy(position, "0");
        } else {
            if (number->sign == BIGINT_SIGN_NEGATIVE) {
                *position++ = '-';
            }
            index = number->length - 1;
            written = sprintf(position, "%lu", (unsigned long)number->digits[index]);
            position += written;
            while (index > 0) {
                index--;
                written = sprintf(position, "%09lu", (unsigned long)number->digits[index]);
                position += written;
            }
        }
        *out_text = text;
    }
    return status;
}

/* ---------- сравнение ---------- */

int bigint_compare(const BigInt *left, const BigInt *right)
{
    int order = 0;
    int left_sign = bigint_is_negative(left) ? -1 : (bigint_is_zero(left) ? 0 : 1);
    int right_sign = bigint_is_negative(right) ? -1 : (bigint_is_zero(right) ? 0 : 1);

    if (left_sign != right_sign) {
        order = (left_sign > right_sign) ? 1 : -1;
    } else if (left_sign != 0) {
        order = bigint_compare_abs(left, right) * left_sign;
    }
    return order;
}

/* ---------- арифметика ---------- */

RationalStatus bigint_add(const BigInt *left, const BigInt *right, BigInt **out_sum)
{
    RationalStatus status = RAT_OK;

    if (left == NULL || right == NULL || out_sum == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK) {
        status = bigint_add_signed(left, right, 0, out_sum);
    }
    return status;
}

RationalStatus bigint_sub(const BigInt *left, const BigInt *right,
                          BigInt **out_difference)
{
    RationalStatus status = RAT_OK;

    if (left == NULL || right == NULL || out_difference == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK) {
        status = bigint_add_signed(left, right, 1, out_difference);
    }
    return status;
}

RationalStatus bigint_mul(const BigInt *left, const BigInt *right,
                          BigInt **out_product)
{
    RationalStatus status = RAT_OK;
    BigInt *product = NULL;
    size_t row = 0, column = 0;
    uint64_t carry = 0;
    uint64_t current = 0;

    if (left == NULL || right == NULL || out_product == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && left->length > SIZE_MAX - right->length) {
        status = RAT_ERR_OVERFLOW;
    }
    if (status == RAT_OK) {
        status = bigint_create(left->length + right->length, &product);
    }
    if (status == RAT_OK) {
        for (row = 0; row < left->length; row++) {
            carry = 0;
            for (column = 0; column < right->length; column++) {
                current = (uint64_t)product->digits[row + column]
                        + (uint64_t)left->digits[row] * right->digits[column] + carry;
                product->digits[row + column] = (uint32_t)(current % BIGINT_BASE);
                carry = current / BIGINT_BASE;
            }
            product->digits[row + right->length] = (uint32_t)carry;
        }
        product->length = left->length + right->length;
        product->sign = (left->sign == right->sign)
                            ? BIGINT_SIGN_POSITIVE : BIGINT_SIGN_NEGATIVE;
        bigint_trim(product);
        *out_product = product;
    }
    return status;
}

RationalStatus bigint_divmod(const BigInt *dividend, const BigInt *divisor,
                             BigInt **out_quotient, BigInt **out_remainder)
{
    RationalStatus status = RAT_OK;
    BigInt *quotient = NULL;
    BigInt *remainder = NULL;
    BigInt *trial = NULL;
    size_t index = 0;
    uint32_t low = 0, high = 0, middle = 0;

    if (dividend == NULL || divisor == NULL
        || (out_quotient == NULL && out_remainder == NULL)) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && bigint_is_zero(divisor)) {
        status = RAT_ERR_DIV_BY_ZERO;
    }
    if (status == RAT_OK && divisor->length == SIZE_MAX) {
        status = RAT_ERR_OVERFLOW;
    }
    /* Буферы выделяются до цикла. */
    if (status == RAT_OK) {
        status = bigint_create(dividend->length, &quotient);
    }
    if (status == RAT_OK) {
        status = bigint_create(divisor->length + 1, &remainder);
    }
    if (status == RAT_OK) {
        status = bigint_create(divisor->length + 1, &trial);
    }
    if (status == RAT_OK) {
        index = dividend->length;
        while (index > 0) {
            index--;
            bigint_shift_in_digit(remainder, dividend->digits[index]);
            /* Наибольшая цифра q, при которой |divisor| * q <= remainder. */
            low = 0;
            high = BIGINT_BASE - 1;
            while (low < high) {
                middle = low + (high - low + 1) / 2;
                bigint_mul_small_into(divisor, middle, trial);
                if (bigint_compare_abs(trial, remainder) <= 0) {
                    low = middle;
                } else {
                    high = middle - 1;
                }
            }
            if (low > 0) {
                bigint_mul_small_into(divisor, low, trial);
                bigint_sub_abs_in_place(remainder, trial);
            }
            quotient->digits[index] = low;
        }
        quotient->length = dividend->length;
        quotient->sign = (dividend->sign == divisor->sign)
                             ? BIGINT_SIGN_POSITIVE : BIGINT_SIGN_NEGATIVE;
        bigint_trim(quotient);
        if (!bigint_is_zero(remainder) && bigint_is_negative(dividend)) {
            bigint_negate(remainder);
        }
        if (out_quotient != NULL) {
            *out_quotient = quotient;
            quotient = NULL;
        }
        if (out_remainder != NULL) {
            *out_remainder = remainder;
            remainder = NULL;
        }
    }
    bigint_destroy(&quotient);
    bigint_destroy(&remainder);
    bigint_destroy(&trial);
    return status;
}

RationalStatus bigint_gcd(const BigInt *left, const BigInt *right, BigInt **out_gcd)
{
    RationalStatus status = RAT_OK;
    BigInt *first = NULL;
    BigInt *second = NULL;
    BigInt *remainder = NULL;

    if (left == NULL || right == NULL || out_gcd == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK) {
        status = bigint_copy(left, &first);
    }
    if (status == RAT_OK) {
        status = bigint_copy(right, &second);
    }
    if (status == RAT_OK) {
        if (bigint_is_negative(first)) {
            bigint_negate(first);
        }
        if (bigint_is_negative(second)) {
            bigint_negate(second);
        }
        /* (a, b) -> (b, a mod b), пока b != 0. */
        while (status == RAT_OK && !bigint_is_zero(second)) {
            status = bigint_divmod(first, second, NULL, &remainder);
            if (status == RAT_OK) {
                bigint_destroy(&first);
                first = second;
                second = remainder;
                remainder = NULL;
            }
        }
    }
    if (status == RAT_OK) {
        *out_gcd = first;
        first = NULL;
    }
    bigint_destroy(&first);
    bigint_destroy(&second);
    return status;
}

/* ---------- проверки и изменения на месте ---------- */

int bigint_is_zero(const BigInt *number)
{
    return number->length == 0;
}

int bigint_is_one(const BigInt *number)
{
    return number->length == 1 && number->digits[0] == 1u
           && number->sign == BIGINT_SIGN_POSITIVE;
}

int bigint_is_negative(const BigInt *number)
{
    return number->sign == BIGINT_SIGN_NEGATIVE;
}

void bigint_negate(BigInt *number)
{
    if (number->sign == BIGINT_SIGN_POSITIVE) {
        number->sign = BIGINT_SIGN_NEGATIVE;
    } else if (number->sign == BIGINT_SIGN_NEGATIVE) {
        number->sign = BIGINT_SIGN_POSITIVE;
    }
}

void bigint_set_one(BigInt *number)
{
    number->digits[0] = 1u;
    number->length = 1;
    number->sign = BIGINT_SIGN_POSITIVE;
}

void bigint_trim(BigInt *number)
{
    while (number->length > 0 && number->digits[number->length - 1] == 0) {
        number->length--;
    }
    if (number->length == 0) {
        number->sign = BIGINT_SIGN_ZERO;
    }
}
