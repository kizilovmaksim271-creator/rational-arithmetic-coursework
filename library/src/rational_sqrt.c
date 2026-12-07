/* rational_sqrt.c — квадратный корень методом Ньютона в рациональной
 * арифметике: x(k+1) = (x(k) + r / x(k)) / 2, x0 = max(r, 1),
 * остановка при |x(k+1) - x(k)| < eps; гарантируется 0 <= x(k+1) - sqrt(r) < eps. */
#include "rational.h"

/* Следующее приближение по формуле (1.9). */
static RationalStatus rational_newton_step(const Rational *radicand,
                                           const Rational *current_approx,
                                           Rational **out_next)
{
    RationalStatus status = RAT_OK;
    Rational *quotient = NULL;
    Rational *sum = NULL;
    Rational *two = NULL;

    status = rational_div(radicand, current_approx, &quotient);
    if (status == RAT_OK) {
        status = rational_add(current_approx, quotient, &sum);
    }
    if (status == RAT_OK) {
        status = rational_from_long(2, &two);
    }
    if (status == RAT_OK) {
        status = rational_div(sum, two, out_next);
    }
    rational_destroy(&quotient);
    rational_destroy(&sum);
    rational_destroy(&two);
    return status;
}

/* Модуль разности двух дробей. */
static RationalStatus rational_abs_diff(const Rational *first, const Rational *second,
                                        Rational **out_difference)
{
    RationalStatus status = RAT_OK;
    Rational *difference = NULL;

    status = rational_sub(first, second, &difference);
    if (status == RAT_OK) {
        if (bigint_is_negative(difference->numerator)) {
            bigint_negate(difference->numerator);
        }
        *out_difference = difference;
    }
    return status;
}

static RationalStatus rational_sqrt_newton(const Rational *radicand,
                                           const Rational *epsilon,
                                           Rational **out_root)
{
    RationalStatus status = RAT_OK;
    Rational *current_approx = NULL;
    Rational *next_approx = NULL;
    Rational *difference = NULL;
    int order = 0;
    int is_finished = 0;

    if (bigint_compare(radicand->numerator, radicand->denominator) > 0) {
        status = rational_copy(radicand, &current_approx);
    } else {
        status = rational_from_long(1, &current_approx);
    }
    while (status == RAT_OK && is_finished == 0) {
        status = rational_newton_step(radicand, current_approx, &next_approx);
        if (status == RAT_OK) {
            status = rational_abs_diff(next_approx, current_approx, &difference);
        }
        if (status == RAT_OK) {
            status = rational_compare(difference, epsilon, &order);
        }
        rational_destroy(&difference);
        if (status == RAT_OK) {
            if (order < 0) {
                is_finished = 1;
            } else {
                rational_destroy(&current_approx);
                current_approx = next_approx;
                next_approx = NULL;
            }
        }
    }
    rational_destroy(&current_approx);
    if (status == RAT_OK) {
        *out_root = next_approx;
    } else {
        rational_destroy(&next_approx);
    }
    return status;
}

RationalStatus rational_sqrt(const Rational *radicand, const Rational *epsilon,
                             Rational **out_root)
{
    RationalStatus status = RAT_OK;

    if (!rational_is_defined(radicand) || !rational_is_defined(epsilon)
        || out_root == NULL) {
        status = RAT_ERR_NULL_PTR;
    }
    if (status == RAT_OK && rational_has_zero_denominator(radicand, epsilon)) {
        status = RAT_ERR_ZERO_DENOM;
    }
    if (status == RAT_OK && bigint_is_negative(radicand->numerator)) {
        status = RAT_ERR_NEGATIVE_SQRT;
    }
    if (status == RAT_OK && (bigint_is_zero(epsilon->numerator)
                             || bigint_is_negative(epsilon->numerator)
                                != bigint_is_negative(epsilon->denominator))) {
        status = RAT_ERR_INVALID_EPS;
    }
    if (status == RAT_OK) {
        if (bigint_is_zero(radicand->numerator)) {
            status = rational_from_long(0, out_root);
        } else {
            status = rational_sqrt_newton(radicand, epsilon, out_root);
        }
    }
    return status;
}
