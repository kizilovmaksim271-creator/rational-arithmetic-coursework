/* main.c — консольное (отладочное) приложение библиотеки рациональных чисел.
 * Меню: 1–4 — арифметика, 5 — сравнение, 6 — корень, 7 — эксперименты, 0 — выход. */
#define __USE_MINGW_ANSI_STDIO 1
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
#endif

#include "experiment.h"
#include "rational.h"

#define LINE_SIZE 4096

enum {
    MENU_EXIT = 0,
    MENU_ADD = 1,
    MENU_SUB = 2,
    MENU_MUL = 3,
    MENU_DIV = 4,
    MENU_COMPARE = 5,
    MENU_SQRT = 6,
    MENU_EXPERIMENTS = 7,
    MENU_INVALID = -1,
    MENU_END_OF_INPUT = -2
};

/* ---------- ввод ---------- */

static char *trim(char *text)
{
    char *end = NULL;

    while (*text != '\0' && isspace((unsigned char)*text)) {
        text++;
    }
    end = text + strlen(text);
    while (end > text && isspace((unsigned char)end[-1])) {
        end--;
    }
    *end = '\0';
    return text;
}

static void discard_rest_of_line(void)
{
    int symbol = 0;

    do {
        symbol = getchar();
    } while (symbol != '\n' && symbol != EOF);
}

static RationalStatus split_fraction(char *line, char **numerator_text,
                                     char **denominator_text)
{
    static char one[] = "1";
    RationalStatus status = RAT_OK;
    char *content = trim(line);
    char *separator = strchr(content, '/');

    if (separator != NULL) {
        *separator = '\0';
        *numerator_text = trim(content);
        *denominator_text = trim(separator + 1);
    } else {
        separator = strpbrk(content, " \t");
        if (separator == NULL) {
            *numerator_text = content;
            *denominator_text = one;
        } else {
            *separator = '\0';
            *numerator_text = content;
            *denominator_text = trim(separator + 1);
            status = (strpbrk(*denominator_text, " \t") == NULL)
                         ? RAT_OK : RAT_ERR_INVALID_FORMAT;
        }
    }
    return status;
}

static RationalStatus read_fraction(const char *prompt, Rational **out_value)
{
    RationalStatus status = RAT_OK;
    char line[LINE_SIZE];
    char *numerator_text = NULL;
    char *denominator_text = NULL;
    BigInt *numerator = NULL;
    BigInt *denominator = NULL;

    printf("%s", prompt);
    if (fgets(line, sizeof line, stdin) == NULL) {
        status = RAT_ERR_INVALID_FORMAT;
    } else if (strchr(line, '\n') == NULL) {
        discard_rest_of_line();
    }
    if (status == RAT_OK) {
        status = split_fraction(line, &numerator_text, &denominator_text);
    }
    if (status == RAT_OK) {
        status = bigint_from_string(numerator_text, &numerator);
    }
    if (status == RAT_OK) {
        status = bigint_from_string(denominator_text, &denominator);
    }
    if (status == RAT_OK) {
        status = rational_create(numerator, denominator, out_value);
    }
    bigint_destroy(&numerator);
    bigint_destroy(&denominator);
    return status;
}

static int read_menu_item(void)
{
    int item = MENU_INVALID;
    char line[LINE_SIZE];
    char *content = NULL;

    if (fgets(line, sizeof line, stdin) == NULL) {
        item = MENU_END_OF_INPUT;
    } else {
        if (strchr(line, '\n') == NULL) {
            discard_rest_of_line();
        }
        content = trim(line);
        if (strlen(content) == 1 && content[0] >= '0' && content[0] <= '7') {
            item = content[0] - '0';
        }
    }
    return item;
}

/* ---------- вывод ---------- */

static void report_status(RationalStatus status)
{
    switch (status) {
        case RAT_OK:
            break;
        case RAT_ERR_ZERO_DENOM:
        case RAT_ERR_DIV_BY_ZERO:
        case RAT_ERR_NEGATIVE_SQRT:
        case RAT_ERR_INVALID_EPS:
        case RAT_ERR_INVALID_FORMAT:
            printf("Ошибка данных: %s.\n", rational_status_message(status));
            break;
        case RAT_ERR_NULL_PTR:
        case RAT_ERR_MEMORY_ALLOC:
        case RAT_ERR_OVERFLOW:
            printf("Системная ошибка: %s.\n", rational_status_message(status));
            break;
        default:
            printf("Неизвестный код состояния: %d.\n", (int)status);
            break;
    }
}

static RationalStatus print_result(const Rational *value)
{
    RationalStatus status = RAT_OK;
    char *numerator_text = NULL;
    char *denominator_text = NULL;

    status = bigint_to_string(value->numerator, &numerator_text);
    if (status == RAT_OK) {
        status = bigint_to_string(value->denominator, &denominator_text);
    }
    if (status == RAT_OK) {
        printf("Результат: %s/%s\n", numerator_text, denominator_text);
    }
    rat_free(numerator_text);
    rat_free(denominator_text);
    return status;
}

static void print_comparison(double exact_value, const char *double_label,
                             double double_value)
{
    printf("Вещественный эквивалент: %.17g\n", exact_value);
    printf("%s%.17g\n", double_label, double_value);
    printf("Расхождение: %.3g\n", fabs(exact_value - double_value));
}

static void print_unavailable(RationalStatus status)
{
    printf("Вещественный эквивалент недоступен: %s.\n", rational_status_message(status));
}

/* ---------- сценарии меню ---------- */

static double double_operation(int item, double first, double second)
{
    double result = 0.0;

    switch (item) {
        case MENU_ADD:
            result = first + second;
            break;
        case MENU_SUB:
            result = first - second;
            break;
        case MENU_MUL:
            result = first * second;
            break;
        default:
            result = first / second;
            break;
    }
    return result;
}

static RationalStatus print_arithmetic(int item, const Rational *first,
                                       const Rational *second, const Rational *result)
{
    RationalStatus status = print_result(result);
    RationalStatus conversion = RAT_OK;
    double exact_value = 0.0;
    double first_value = 0.0;
    double second_value = 0.0;

    if (status == RAT_OK) {
        conversion = rational_to_double(result, &exact_value);
        if (conversion == RAT_OK) {
            conversion = rational_to_double(first, &first_value);
        }
        if (conversion == RAT_OK) {
            conversion = rational_to_double(second, &second_value);
        }
        if (conversion == RAT_OK) {
            print_comparison(exact_value, "В double: ",
                             double_operation(item, first_value, second_value));
        } else {
            print_unavailable(conversion);
        }
    }
    return status;
}

static RationalStatus handle_binary(int item)
{
    static const char *const compare_messages[] = {
        "Первое число меньше второго.", "Числа равны.", "Первое число больше второго."
    };
    RationalStatus status = RAT_OK;
    Rational *first = NULL;
    Rational *second = NULL;
    Rational *result = NULL;
    int order = 0;

    status = read_fraction("Первая дробь: ", &first);
    if (status == RAT_OK) {
        status = read_fraction("Вторая дробь: ", &second);
    }
    if (status == RAT_OK) {
        switch (item) {
            case MENU_ADD:
                status = rational_add(first, second, &result);
                break;
            case MENU_SUB:
                status = rational_sub(first, second, &result);
                break;
            case MENU_MUL:
                status = rational_mul(first, second, &result);
                break;
            case MENU_DIV:
                status = rational_div(first, second, &result);
                break;
            default:
                status = rational_compare(first, second, &order);
                break;
        }
    }
    if (status == RAT_OK) {
        if (item == MENU_COMPARE) {
            printf("%s\n", compare_messages[order + 1]);
        } else {
            status = print_arithmetic(item, first, second, result);
        }
    }
    rational_destroy(&first);
    rational_destroy(&second);
    rational_destroy(&result);
    return status;
}

static RationalStatus handle_sqrt(void)
{
    RationalStatus status = RAT_OK;
    RationalStatus conversion = RAT_OK;
    Rational *radicand = NULL;
    Rational *epsilon = NULL;
    Rational *root = NULL;
    double exact_value = 0.0;
    double radicand_value = 0.0;

    status = read_fraction("Подкоренное число: ", &radicand);
    if (status == RAT_OK) {
        status = read_fraction("Точность eps: ", &epsilon);
    }
    if (status == RAT_OK) {
        status = rational_sqrt(radicand, epsilon, &root);
    }
    if (status == RAT_OK) {
        status = print_result(root);
    }
    if (status == RAT_OK) {
        conversion = rational_to_double(root, &exact_value);
        if (conversion == RAT_OK) {
            conversion = rational_to_double(radicand, &radicand_value);
        }
        if (conversion == RAT_OK) {
            print_comparison(exact_value, "sqrt: ", sqrt(radicand_value));
        } else {
            print_unavailable(conversion);
        }
    }
    rational_destroy(&radicand);
    rational_destroy(&epsilon);
    rational_destroy(&root);
    return status;
}

static void print_menu(void)
{
    printf("\nМеню:\n"
           "1 — сложение\n"
           "2 — вычитание\n"
           "3 — умножение\n"
           "4 — деление\n"
           "5 — сравнение\n"
           "6 — квадратный корень\n"
           "7 — эксперименты со сравнением с double\n"
           "0 — выход\n"
           "Выберите пункт: ");
}

int main(void)
{
    RationalStatus status = RAT_OK;
    int item = MENU_INVALID;
    int is_running = 1;

#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCP(CP_UTF8);
#endif
    while (is_running) {
        print_menu();
        item = read_menu_item();
        status = RAT_OK;
        switch (item) {
            case MENU_EXIT:
            case MENU_END_OF_INPUT:
                is_running = 0;
                break;
            case MENU_ADD:
            case MENU_SUB:
            case MENU_MUL:
            case MENU_DIV:
            case MENU_COMPARE:
                status = handle_binary(item);
                break;
            case MENU_SQRT:
                status = handle_sqrt();
                break;
            case MENU_EXPERIMENTS:
                status = run_experiments();
                break;
            default:
                printf("Нет такого пункта меню.\n");
                break;
        }
        report_status(status);
    }
    printf("\n");
    return 0;
}
