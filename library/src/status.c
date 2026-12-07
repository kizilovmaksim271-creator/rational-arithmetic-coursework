/* status.c — преобразование кодов состояния в сообщения. */
#include "status.h"

const char *rational_status_message(RationalStatus status)
{
    const char *message = "неизвестный код состояния";

    switch (status) {
        case RAT_OK:
            message = "успешное завершение";
            break;
        case RAT_ERR_NULL_PTR:
            message = "нулевой указатель";
            break;
        case RAT_ERR_ZERO_DENOM:
            message = "нулевой знаменатель";
            break;
        case RAT_ERR_DIV_BY_ZERO:
            message = "деление на ноль";
            break;
        case RAT_ERR_NEGATIVE_SQRT:
            message = "корень из отрицательного числа";
            break;
        case RAT_ERR_INVALID_EPS:
            message = "точность должна быть положительной";
            break;
        case RAT_ERR_MEMORY_ALLOC:
            message = "недостаточно динамической памяти";
            break;
        case RAT_ERR_OVERFLOW:
            message = "превышен допустимый размер или диапазон";
            break;
        case RAT_ERR_INVALID_FORMAT:
            message = "неверный формат числа";
            break;
        default:
            break;
    }
    return message;
}
