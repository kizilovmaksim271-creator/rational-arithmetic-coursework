"""Обёртка ctypes над библиотекой рациональных чисел (rational.dll / librational.so).

Сигнатуры функций и структуры BigInt, Rational, RationalStatus взяты из
листинга 1.1 и спецификаций подпрограмм. Код библиотеки на Си не изменяется.
Каждый объект, созданный библиотекой, освобождается вызовом rational_destroy
или bigint_destroy на всех ветках выполнения, в том числе при ошибке.
"""

import ctypes
import enum
import os
import struct
from ctypes import POINTER, byref, c_char_p, c_double, c_int, c_size_t, c_uint32
from pathlib import Path


class RationalStatus(enum.IntEnum):
    """Коды состояния, значения совпадают с перечислением RationalStatus."""

    RAT_OK = 0
    RAT_ERR_NULL_PTR = 1
    RAT_ERR_ZERO_DENOM = 2
    RAT_ERR_DIV_BY_ZERO = 3
    RAT_ERR_NEGATIVE_SQRT = 4
    RAT_ERR_INVALID_EPS = 5
    RAT_ERR_MEMORY_ALLOC = 6
    RAT_ERR_OVERFLOW = 7
    RAT_ERR_INVALID_FORMAT = 8


# Разделение кодов такое же, как в report_status (листинг 2.7).
DATA_ERRORS = frozenset({
    RationalStatus.RAT_ERR_ZERO_DENOM,
    RationalStatus.RAT_ERR_DIV_BY_ZERO,
    RationalStatus.RAT_ERR_NEGATIVE_SQRT,
    RationalStatus.RAT_ERR_INVALID_EPS,
    RationalStatus.RAT_ERR_INVALID_FORMAT,
})
SYSTEM_ERRORS = frozenset({
    RationalStatus.RAT_ERR_NULL_PTR,
    RationalStatus.RAT_ERR_MEMORY_ALLOC,
    RationalStatus.RAT_ERR_OVERFLOW,
})

BIGINT_SIGN_NEGATIVE = 2
BIGINT_BASE = 1000000000
BIGINT_BASE_DIGITS = 9


class BigInt(ctypes.Structure):
    """Повторяет структуру BigInt из листинга 1.1 (поле sign — битовое, 2 бита)."""

    _fields_ = [
        ("sign", c_size_t, 2),
        ("length", c_size_t),
        ("capacity", c_size_t),
        ("digits", POINTER(c_uint32)),
    ]


class Rational(ctypes.Structure):
    """Повторяет структуру Rational из листинга 1.1."""

    _fields_ = [
        ("numerator", POINTER(BigInt)),
        ("denominator", POINTER(BigInt)),
    ]


BigIntPointer = POINTER(BigInt)
RationalPointer = POINTER(Rational)

# Имя функции: (типы параметров, тип результата).
FUNCTION_SIGNATURES = {
    "bigint_from_string": ([c_char_p, POINTER(BigIntPointer)], c_int),
    # Результат bigint_destroy не используется, поэтому restype = None
    # корректен и для void, и для RationalStatus.
    "bigint_destroy": ([POINTER(BigIntPointer)], None),
    "rational_create": ([BigIntPointer, BigIntPointer, POINTER(RationalPointer)], c_int),
    "rational_destroy": ([POINTER(RationalPointer)], c_int),
    "rational_add": ([RationalPointer, RationalPointer, POINTER(RationalPointer)], c_int),
    "rational_sub": ([RationalPointer, RationalPointer, POINTER(RationalPointer)], c_int),
    "rational_mul": ([RationalPointer, RationalPointer, POINTER(RationalPointer)], c_int),
    "rational_div": ([RationalPointer, RationalPointer, POINTER(RationalPointer)], c_int),
    "rational_compare": ([RationalPointer, RationalPointer, POINTER(c_int)], c_int),
    "rational_sqrt": ([RationalPointer, RationalPointer, POINTER(RationalPointer)], c_int),
    "rational_to_double": ([RationalPointer, POINTER(c_double)], c_int),
    "rational_status_message": ([c_int], c_char_p),
    "memtrack_live_bytes": ([], c_size_t),
}

WHITESPACE = " \t\r\n\v\f"
SEPARATORS = " \t"


class RationalError(Exception):
    """Ошибка библиотеки; поле status хранит код RationalStatus (или неизвестный int)."""

    def __init__(self, status):
        super().__init__(int(status))
        self.status = status


def to_status(code):
    """Преобразует целый код в RationalStatus; неизвестный код остаётся числом."""
    result = int(code)
    if result in RationalStatus._value2member_map_:
        result = RationalStatus(result)
    return result


def raise_on_error(status):
    """Возбуждает RationalError, если код отличен от RAT_OK."""
    if status != RationalStatus.RAT_OK:
        raise RationalError(status)


def decode_text(raw_bytes):
    """Декодирует строку из Си: сначала UTF-8, при неудаче cp1251."""
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = raw_bytes.decode("cp1251", errors="replace")
    return text


def split_fraction(line):
    """Делит строку на тексты числителя и знаменателя.

    Повторяет split_fraction из main.c (листинг 2.6): разделитель «/»,
    при его отсутствии — первый пробел или табуляция; одно число означает
    знаменатель 1. Проверку символов выполняет bigint_from_string.
    Возвращает (status, numerator_text, denominator_text).
    """
    status = RationalStatus.RAT_OK
    content = line.strip(WHITESPACE)
    if "/" in content:
        numerator_text, _, denominator_text = content.partition("/")
        numerator_text = numerator_text.strip(WHITESPACE)
        denominator_text = denominator_text.strip(WHITESPACE)
    else:
        positions = [content.find(symbol) for symbol in SEPARATORS if symbol in content]
        if not positions:
            numerator_text, denominator_text = content, "1"
        else:
            separator_index = min(positions)
            numerator_text = content[:separator_index]
            denominator_text = content[separator_index + 1:].strip(WHITESPACE)
            if any(symbol in denominator_text for symbol in SEPARATORS):
                status = RationalStatus.RAT_ERR_INVALID_FORMAT
    return status, numerator_text, denominator_text


def bigint_to_text(bigint_pointer):
    """Строит десятичную запись числа BigInt по его разрядам (основание 10^9)."""
    number = bigint_pointer.contents
    if number.length > number.capacity or not number.digits:
        raise RuntimeError("Структура BigInt не совпадает с bigint.h")
    digits = number.digits[:number.length]
    if any(digit >= BIGINT_BASE for digit in digits):
        raise RuntimeError("Структура BigInt не совпадает с bigint.h")
    text = "0"
    if digits:
        older_parts = [str(digit).zfill(BIGINT_BASE_DIGITS) for digit in reversed(digits[:-1])]
        text = str(digits[-1]) + "".join(older_parts)
        if number.sign == BIGINT_SIGN_NEGATIVE:
            text = "-" + text
    return text


def default_library_path():
    """Путь к динамической библиотеке рядом с этим файлом (или из RATIONAL_LIBRARY)."""
    file_name = "rational.dll" if os.name == "nt" else "librational.so"
    default_path = Path(__file__).resolve().parent / file_name
    return Path(os.environ.get("RATIONAL_LIBRARY", default_path))


def python_bits():
    """Разрядность интерпретатора Python (32 или 64)."""
    return struct.calcsize("P") * 8


class RationalHandle:
    """Владелец одной дроби Rational; освобождается методом close или через with."""

    def __init__(self, library, pointer):
        self._library = library
        self.pointer = pointer

    def close(self):
        """Освобождает дробь; повторный вызов безопасен (указатель уже NULL)."""
        self._library.destroy_rational(self.pointer)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False


class RationalLibrary:
    """Загруженная библиотека и вызовы её подпрограмм с явными argtypes/restype."""

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else default_library_path()
        self._library = ctypes.CDLL(str(self.path))
        for function_name, (argument_types, result_type) in FUNCTION_SIGNATURES.items():
            function = getattr(self._library, function_name)
            function.argtypes = argument_types
            function.restype = result_type

    def status_message(self, status):
        """Текст из rational_status_message для известного кода."""
        raw_message = self._library.rational_status_message(int(status))
        return decode_text(raw_message) if raw_message is not None else ""

    def live_bytes(self):
        """Объём данных библиотеки, занятых в данный момент (memtrack_live_bytes)."""
        return self._library.memtrack_live_bytes()

    def destroy_rational(self, pointer):
        """Вызывает rational_destroy; после вызова указатель равен NULL."""
        self._library.rational_destroy(byref(pointer))

    def parse_fraction(self, line):
        """Создаёт дробь из строки форматов p/q, «p q», p (как read_fraction, листинг А.3)."""
        numerator = BigIntPointer()
        denominator = BigIntPointer()
        result = RationalPointer()
        status, numerator_text, denominator_text = split_fraction(line)
        try:
            if status == RationalStatus.RAT_OK:
                status = self._bigint_from_string(numerator_text, numerator)
            if status == RationalStatus.RAT_OK:
                status = self._bigint_from_string(denominator_text, denominator)
            if status == RationalStatus.RAT_OK:
                status = to_status(self._library.rational_create(
                    numerator, denominator, byref(result)))
        finally:
            self._library.bigint_destroy(byref(numerator))
            self._library.bigint_destroy(byref(denominator))
        raise_on_error(status)
        return RationalHandle(self, result)

    def _bigint_from_string(self, text, out_bigint):
        """Вызывает bigint_from_string; символ NUL обрезал бы строку, поэтому он запрещён."""
        status = RationalStatus.RAT_ERR_INVALID_FORMAT
        if "\x00" not in text:
            encoded_text = text.encode("utf-8", errors="replace")
            status = to_status(self._library.bigint_from_string(encoded_text, byref(out_bigint)))
        return status

    def _binary_operation(self, function, first, second):
        """Общий вызов rational_add/sub/mul/div; результат — новая дробь."""
        result = RationalPointer()
        status = to_status(function(first.pointer, second.pointer, byref(result)))
        raise_on_error(status)
        return RationalHandle(self, result)

    def add(self, first, second):
        """Сумма двух дробей (rational_add)."""
        return self._binary_operation(self._library.rational_add, first, second)

    def sub(self, first, second):
        """Разность двух дробей (rational_sub)."""
        return self._binary_operation(self._library.rational_sub, first, second)

    def mul(self, first, second):
        """Произведение двух дробей (rational_mul)."""
        return self._binary_operation(self._library.rational_mul, first, second)

    def div(self, first, second):
        """Частное двух дробей (rational_div)."""
        return self._binary_operation(self._library.rational_div, first, second)

    def compare(self, left, right):
        """Порядок двух дробей: −1, 0 или 1 (rational_compare)."""
        order = c_int(0)
        status = to_status(self._library.rational_compare(
            left.pointer, right.pointer, byref(order)))
        raise_on_error(status)
        return order.value

    def sqrt(self, radicand, epsilon):
        """Квадратный корень методом Ньютона с погрешностью epsilon (rational_sqrt)."""
        result = RationalPointer()
        status = to_status(self._library.rational_sqrt(
            radicand.pointer, epsilon.pointer, byref(result)))
        raise_on_error(status)
        return RationalHandle(self, result)

    def to_double(self, value):
        """Вещественный эквивалент дроби (rational_to_double)."""
        result = c_double(0.0)
        status = to_status(self._library.rational_to_double(value.pointer, byref(result)))
        raise_on_error(status)
        return result.value

    def to_text(self, value):
        """Запись нормализованной дроби в виде «p/q»."""
        fraction = value.pointer.contents
        return bigint_to_text(fraction.numerator) + "/" + bigint_to_text(fraction.denominator)
