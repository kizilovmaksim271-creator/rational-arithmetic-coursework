/* memtrack.h — выделение памяти с учётом объёма и имитацией отказов. */
#ifndef RATIONAL_MEMTRACK_H
#define RATIONAL_MEMTRACK_H

#include <stddef.h>

/* Выделяет блок size байт; NULL при отказе (реальном или имитированном). */
void *rat_malloc(size_t size);

/* Освобождает блок, выделенный rat_malloc; rat_free(NULL) допустим. */
void rat_free(void *block);

/* Текущий объём занятых пользовательских данных, байт. */
size_t memtrack_live_bytes(void);

/* Наибольший объём занятых данных с момента последнего сброса, байт. */
size_t memtrack_peak_bytes(void);

/* Сбрасывает пиковое значение до текущего объёма. */
void memtrack_reset_peak(void);

/* Выделения с номера count + 1 и далее возвращают NULL; -1 отключает. */
void memtrack_fail_after(long count);

#endif
