/* status.h — коды состояния подпрограмм библиотеки рациональных чисел. */
#ifndef RATIONAL_STATUS_H
#define RATIONAL_STATUS_H

typedef enum {
    RAT_OK = 0,             /* успешное завершение                        */
    RAT_ERR_NULL_PTR,       /* нулевой указатель                          */
    RAT_ERR_ZERO_DENOM,     /* нулевой знаменатель                        */
    RAT_ERR_DIV_BY_ZERO,    /* деление на ноль                            */
    RAT_ERR_NEGATIVE_SQRT,  /* корень из отрицательного числа             */
    RAT_ERR_INVALID_EPS,    /* точность eps <= 0                          */
    RAT_ERR_MEMORY_ALLOC,   /* ошибка выделения динамической памяти       */
    RAT_ERR_OVERFLOW,       /* превышение размера числа или диапазона     */
    RAT_ERR_INVALID_FORMAT  /* недопустимый формат входной строки         */
} RationalStatus;

/* Текстовое описание кода состояния (строка в кодировке UTF-8). */
const char *rational_status_message(RationalStatus status);

#endif
