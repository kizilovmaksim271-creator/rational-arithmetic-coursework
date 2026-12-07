/* memtrack.c — учёт динамической памяти библиотеки.
 * Перед блоком пользователя размещается заголовок из двух значений size_t
 * (первое хранит размер блока, второе выравнивает данные). */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "memtrack.h"

#define HEADER_SIZE (2 * sizeof(size_t))

static size_t live_bytes = 0;
static size_t peak_bytes = 0;
static long fail_countdown = -1;

void *rat_malloc(size_t size)
{
    unsigned char *raw = NULL;
    void *block = NULL;
    int allowed = 1;

    if (fail_countdown == 0) {
        allowed = 0;
    } else if (fail_countdown > 0) {
        fail_countdown--;
    }
    if (allowed && size <= SIZE_MAX - HEADER_SIZE) {
        raw = malloc(size + HEADER_SIZE);
    }
    if (raw != NULL) {
        memcpy(raw, &size, sizeof size);
        live_bytes += size;
        if (live_bytes > peak_bytes) {
            peak_bytes = live_bytes;
        }
        block = raw + HEADER_SIZE;
    }
    return block;
}

void rat_free(void *block)
{
    unsigned char *raw = NULL;
    size_t size = 0;

    if (block != NULL) {
        raw = (unsigned char *)block - HEADER_SIZE;
        memcpy(&size, raw, sizeof size);
        live_bytes -= size;
        free(raw);
    }
}

size_t memtrack_live_bytes(void)
{
    return live_bytes;
}

size_t memtrack_peak_bytes(void)
{
    return peak_bytes;
}

void memtrack_reset_peak(void)
{
    peak_bytes = live_bytes;
}

void memtrack_fail_after(long count)
{
    fail_countdown = (count < 0) ? -1 : count;
}
