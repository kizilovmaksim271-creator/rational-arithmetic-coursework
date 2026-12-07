/* rational.h — обыкновенные дроби с числителем и знаменателем типа BigInt.
 *
 * Нормализованная дробь: знаменатель положителен, НОД модулей числителя
 * и знаменателя равен 1, нуль хранится как 0/1, знак — в числителе.
 * Результат операции — новый объект, который освобождает вызывающий код
 * подпрограммой rational_destroy. При коде, отличном от RAT_OK, выходной
 * параметр не изменяется, а временные объекты освобождены. */
#ifndef RATIONAL_RATIONAL_H
#define RATIONAL_RATIONAL_H

#include "bigint.h"
#include "memtrack.h"
#include "status.h"

typedef struct {
    BigInt *numerator;    /* числитель, несёт знак дроби         */
    BigInt *denominator;  /* знаменатель, положителен у нормализованной дроби */
} Rational;

/* Создание и уничтожение. */
RationalStatus rational_create(const BigInt *numerator, const BigInt *denominator,
                               Rational **out_rational);
RationalStatus rational_destroy(Rational **rational_ref);
RationalStatus rational_copy(const Rational *source, Rational **out_copy);
RationalStatus rational_from_long(long value, Rational **out_rational);
/* Забирает владение числителем и знаменателем (обнуляет указатели при
 * успехе), создаёт дробь и нормализует её. */
RationalStatus rational_assemble(BigInt **numerator_ref, BigInt **denominator_ref,
                                 Rational **out_rational);
RationalStatus rational_normalize(Rational *value);

/* Операции и сравнение. */
RationalStatus rational_add(const Rational *first, const Rational *second,
                            Rational **out_sum);
RationalStatus rational_sub(const Rational *minuend, const Rational *subtrahend,
                            Rational **out_difference);
RationalStatus rational_mul(const Rational *first_factor, const Rational *second_factor,
                            Rational **out_product);
RationalStatus rational_div(const Rational *dividend, const Rational *divisor,
                            Rational **out_quotient);
RationalStatus rational_compare(const Rational *left, const Rational *right,
                                int *out_order);
RationalStatus rational_sqrt(const Rational *radicand, const Rational *epsilon,
                             Rational **out_root);
RationalStatus rational_to_double(const Rational *value, double *out_double);

/* Проверки корректности объекта. */
int rational_is_defined(const Rational *value);
int rational_has_zero_denominator(const Rational *first, const Rational *second);

#endif
