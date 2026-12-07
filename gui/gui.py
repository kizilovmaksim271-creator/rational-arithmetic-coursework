"""Графическая оболочка библиотеки рациональных чисел (tkinter + ctypes).

Запуск: python gui.py (рядом должна лежать rational.dll или librational.so).
"""

import math
import os
import queue
import subprocess
import sys
import threading
from contextlib import ExitStack
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import ttk
    from tkinter.scrolledtext import ScrolledText
except ImportError:  # без tkinter остаётся доступной логика вычислений (для тестов)
    tk = ttk = ScrolledText = None

import rational_lib
from rational_lib import DATA_ERRORS, SYSTEM_ERRORS, RationalError

# Подписи результатов. Сверьте их с print_result/handle_binary/handle_sqrt
# в main.c и при расхождении исправьте только эти строки.
RESULT_LABEL = "Результат: "
EQUIVALENT_LABEL = "Вещественный эквивалент: "
DOUBLE_LABEL = "В double: "
SQRT_LABEL = "sqrt: "
DIFFERENCE_LABEL = "Расхождение: "
UNAVAILABLE_TEMPLATE = "Вещественный эквивалент недоступен: {}."
COMPARE_MESSAGES = {
    1: "Первое число больше второго.",
    0: "Числа равны.",
    -1: "Первое число меньше второго.",
}
# Форматы чисел консольной версии: значения %.17g, расхождение %.3g.
VALUE_FORMAT = "%.17g"
DIFFERENCE_FORMAT = "%.3g"

OPERATIONS = [
    ("add", "Сложение"),
    ("sub", "Вычитание"),
    ("mul", "Умножение"),
    ("div", "Деление"),
    ("compare", "Сравнение"),
    ("sqrt", "Корень"),
]
BINARY_FUNCTIONS = {
    "add": lambda first, second: first + second,
    "sub": lambda first, second: first - second,
    "mul": lambda first, second: first * second,
}

EXPERIMENT_MENU_INPUT = b"7\n0\n"     # режим 7, затем выход
EXPERIMENT_TIMEOUT_SECONDS = 600
EXPERIMENT_OUTPUT_LIMIT = 1 << 20     # защита от бесконечного вывода
POLL_INTERVAL_MS = 50


def format_status(library, status):
    """Сообщение по коду состояния, как в report_status (листинг 2.7)."""
    if status in DATA_ERRORS:
        text = "Ошибка данных: %s." % library.status_message(status)
    elif status in SYSTEM_ERRORS:
        text = "Системная ошибка: %s." % library.status_message(status)
    else:
        text = "Неизвестный код состояния: %d." % int(status)
    return text


def ieee_divide(dividend, divisor):
    """Деление double по правилам IEEE 754, как в Си (без исключения при нуле)."""
    if divisor != 0.0:
        result = dividend / divisor
    elif dividend == 0.0 or math.isnan(dividend):
        result = math.nan
    else:
        result = math.copysign(math.inf, dividend) * math.copysign(1.0, divisor)
    return result


def double_operation(operation, first_value, second_value):
    """Та же операция над вещественными эквивалентами операндов."""
    if operation == "div":
        result = ieee_divide(first_value, second_value)
    else:
        result = BINARY_FUNCTIONS[operation](first_value, second_value)
    return result


def comparison_lines(exact_value, double_label, double_value):
    """Строки «вещественный эквивалент / double / расхождение»."""
    return [
        EQUIVALENT_LABEL + VALUE_FORMAT % exact_value,
        double_label + VALUE_FORMAT % double_value,
        DIFFERENCE_LABEL + DIFFERENCE_FORMAT % abs(exact_value - double_value),
    ]


def unavailable_line(library, error):
    """Строка о недоступности вещественного эквивалента."""
    return UNAVAILABLE_TEMPLATE.format(library.status_message(error.status))


def arithmetic_lines(library, operation, first, second, result):
    """Вывод для операций 1–4: дробь и сопоставление с double."""
    lines = [RESULT_LABEL + library.to_text(result)]
    try:
        exact_value = library.to_double(result)
        double_value = double_operation(operation, library.to_double(first),
                                        library.to_double(second))
        lines += comparison_lines(exact_value, DOUBLE_LABEL, double_value)
    except RationalError as error:
        lines.append(unavailable_line(library, error))
    return lines


def sqrt_lines(library, radicand, root):
    """Вывод для корня: дробь и сопоставление со стандартным sqrt."""
    lines = [RESULT_LABEL + library.to_text(root)]
    try:
        exact_value = library.to_double(root)
        lines += comparison_lines(exact_value, SQRT_LABEL,
                                  math.sqrt(library.to_double(radicand)))
    except RationalError as error:
        lines.append(unavailable_line(library, error))
    return lines


def calculate(library, operation, first_text, second_text):
    """Выполняет операцию; созданные дроби освобождает ExitStack."""
    with ExitStack() as owned:
        first = owned.enter_context(library.parse_fraction(first_text))
        second = owned.enter_context(library.parse_fraction(second_text))
        if operation == "compare":
            lines = [COMPARE_MESSAGES[library.compare(first, second)]]
        elif operation == "sqrt":
            root = owned.enter_context(library.sqrt(first, second))
            lines = sqrt_lines(library, first, root)
        else:
            result = owned.enter_context(
                getattr(library, operation)(first, second))
            lines = arithmetic_lines(library, operation, first, second,
                                     result)
    return lines


PROJECT_DIR = Path(__file__).resolve().parent.parent
REFERENCE_SCRIPT = PROJECT_DIR / "experiments" / "fractions_reference.py"
EXPERIMENTS_HEADER = "Эксперименты:"
MENU_HEADER = "Меню:"


def default_console_app_path():
    """Исполняемый файл консольного приложения: build.bat кладёт app.exe в корень,
    Makefile — build/app."""
    candidates = [PROJECT_DIR / "app.exe", PROJECT_DIR / "build" / "app.exe",
                  PROJECT_DIR / "build" / "app"]
    existing = [path for path in candidates if path.is_file()]
    fallback = candidates[0] if os.name == "nt" else candidates[2]
    return existing[0] if existing else fallback


def decode_console_output(raw_output):
    """Вывод консольного приложения: UTF-8, при неудаче cp1251."""
    return rational_lib.decode_text(raw_output)


def experiments_section(output_text):
    """Часть вывода приложения от заголовка экспериментов до следующего меню."""
    start = output_text.find(EXPERIMENTS_HEADER)
    section = output_text
    if start >= 0:
        end = output_text.find(MENU_HEADER, start)
        section = output_text[start:end if end >= 0 else len(output_text)]
    return section.strip()


def run_fractions_reference():
    """Эталонные замеры fractions.Fraction (листинг А.4) в отдельном процессе."""
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    completed = subprocess.run([sys.executable, str(REFERENCE_SCRIPT)],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=EXPERIMENT_TIMEOUT_SECONDS, creationflags=flags)
    return decode_console_output(completed.stdout).strip()


def run_all_experiments(app_path):
    """Режим 7 консольного приложения и эталон fractions; возвращает (текст, статус)."""
    console_text, status_text = run_console_experiments(app_path)
    parts = ["=== Библиотека на Си и double (режим 7 консольного приложения) ===",
             experiments_section(console_text)]
    if REFERENCE_SCRIPT.is_file():
        parts += ["", "=== fractions.Fraction, Python (листинг А.4), мкс на задачу ===",
                  run_fractions_reference()]
    return "\n".join(parts), status_text


def run_console_experiments(app_path):
    """Запускает режим 7 консольного приложения и возвращает (текст, статус)."""
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    process = subprocess.Popen([str(app_path)], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               cwd=str(app_path.parent), creationflags=flags)
    watchdog = threading.Timer(EXPERIMENT_TIMEOUT_SECONDS, process.kill)
    watchdog.start()
    chunks = []
    total_size = 0
    try:
        process.stdin.write(EXPERIMENT_MENU_INPUT)
        process.stdin.close()
        chunk = process.stdout.read1(65536)
        while chunk and total_size <= EXPERIMENT_OUTPUT_LIMIT:
            chunks.append(chunk)
            total_size += len(chunk)
            chunk = process.stdout.read1(65536)
    finally:
        watchdog.cancel()
        if total_size > EXPERIMENT_OUTPUT_LIMIT:
            process.kill()
        process.stdout.close()
    exit_code = process.wait()
    if total_size > EXPERIMENT_OUTPUT_LIMIT:
        status_text = "Вывод превысил 1 МБ, приложение остановлено."
    elif exit_code != 0:
        status_text = "Приложение завершилось с кодом %d (возможно, по тайм-ауту)." % exit_code
    else:
        status_text = "Эксперименты выполнены."
    return decode_console_output(b"".join(chunks)), status_text


class TaskRunner:
    """Выполняет одну задачу в фоновом потоке и передаёт результат в поток окна."""

    def __init__(self, root):
        self._root = root
        self._results = queue.Queue()
        self.busy = False

    def start(self, task, on_done):
        """Запускает task() в потоке; on_done(result, error) вызывается в потоке окна."""
        self.busy = True
        threading.Thread(target=self._work, args=(task, on_done), daemon=True).start()
        self._root.after(POLL_INTERVAL_MS, self._poll)

    def _work(self, task, on_done):
        result, error = None, None
        try:
            result = task()
        except Exception as exception:  # окно не должно падать ни при каком вводе
            error = exception
        self._results.put((on_done, result, error))

    def _poll(self):
        try:
            on_done, result, error = self._results.get_nowait()
            self.busy = False
            on_done(result, error)
        except queue.Empty:
            self._root.after(POLL_INTERVAL_MS, self._poll)


class RationalApp:
    """Главное окно: вкладки «Операции» и «Эксперименты», общая строка статуса."""

    def __init__(self, root):
        self.root = root
        self.runner = TaskRunner(root)
        self.library = None
        self.buttons = []
        self.status_text = tk.StringVar()
        root.title("Библиотека рациональных чисел")
        root.minsize(640, 440)
        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)
        notebook.add(self._build_operations_tab(notebook), text="Операции")
        notebook.add(self._build_experiments_tab(notebook), text="Эксперименты")
        ttk.Label(root, textvariable=self.status_text, anchor="w",
                  relief="sunken", padding=4).pack(fill="x", side="bottom")
        self._load_library()

    def _build_operations_tab(self, parent):
        frame = ttk.Frame(parent, padding=8)
        self.operation = tk.StringVar(value="add")
        self.first_label = ttk.Label(frame)
        self.second_label = ttk.Label(frame)
        self.first_entry = ttk.Entry(frame, width=60)
        self.second_entry = ttk.Entry(frame, width=60)
        self.first_label.grid(row=0, column=0, sticky="w")
        self.first_entry.grid(row=0, column=1, sticky="we", pady=2)
        self.second_label.grid(row=1, column=0, sticky="w")
        self.second_entry.grid(row=1, column=1, sticky="we", pady=2)
        operations_frame = ttk.LabelFrame(frame, text="Операция", padding=4)
        operations_frame.grid(row=2, column=0, columnspan=2, sticky="we", pady=6)
        for key, title in OPERATIONS:
            ttk.Radiobutton(operations_frame, text=title, value=key, variable=self.operation,
                            command=self._update_labels).pack(side="left", padx=4)
        calculate_button = ttk.Button(frame, text="Вычислить", command=self._on_calculate)
        calculate_button.grid(row=3, column=1, sticky="e")
        self.buttons.append(calculate_button)
        self.result_box = ScrolledText(frame, height=10, wrap="char",
                                       font=("Courier New", 10), state="disabled")
        self.result_box.grid(row=4, column=0, columnspan=2, sticky="nsew", pady=6)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(4, weight=1)
        for entry in (self.first_entry, self.second_entry):
            entry.bind("<Return>", lambda event: self._on_calculate())
        self._update_labels()
        return frame

    def _build_experiments_tab(self, parent):
        frame = ttk.Frame(parent, padding=8)
        self.app_path = tk.StringVar(value=str(default_console_app_path()))
        ttk.Label(frame, text="Консольное приложение:").grid(row=0, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.app_path).grid(row=0, column=1, sticky="we")
        run_button = ttk.Button(frame, text="Запустить эксперименты",
                                command=self._on_experiments)
        run_button.grid(row=1, column=1, sticky="e", pady=6)
        self.buttons.append(run_button)
        self.experiment_box = ScrolledText(frame, height=14, wrap="none",
                                           font=("Courier New", 10), state="disabled")
        self.experiment_box.grid(row=2, column=0, columnspan=2, sticky="nsew")
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(2, weight=1)
        return frame

    def _load_library(self):
        """Загружает библиотеку; при ошибке окно работает, но операции недоступны."""
        try:
            self.library = rational_lib.RationalLibrary()
            self.status_text.set("Библиотека загружена: %s" % self.library.path)
        except (OSError, AttributeError) as error:
            self.status_text.set(
                "Не удалось загрузить библиотеку (%s). Проверьте, что файл собран и его "
                "разрядность совпадает с Python (%d бит)." % (error, rational_lib.python_bits()))

    def _update_labels(self):
        """Подписи полей как приглашения консольной версии."""
        if self.operation.get() == "sqrt":
            self.first_label.configure(text="Подкоренное число")
            self.second_label.configure(text="Точность eps")
        else:
            self.first_label.configure(text="Первая дробь")
            self.second_label.configure(text="Вторая дробь")

    def _set_busy(self, is_busy):
        for button in self.buttons:
            button.configure(state="disabled" if is_busy else "normal")
        if is_busy:
            self.status_text.set("Вычисление…")

    @staticmethod
    def _show_text(text_box, text):
        text_box.configure(state="normal")
        text_box.delete("1.0", "end")
        text_box.insert("1.0", text)
        text_box.configure(state="disabled")

    def _on_calculate(self):
        if self.library is None:
            self.status_text.set("Библиотека не загружена, операции недоступны.")
        elif not self.runner.busy:
            library = self.library
            operation = self.operation.get()
            first_text = self.first_entry.get()
            second_text = self.second_entry.get()
            self._show_text(self.result_box, "")
            self._set_busy(True)
            self.runner.start(
                lambda: calculate(library, operation, first_text, second_text),
                self._on_calculate_done)

    def _on_calculate_done(self, lines, error):
        self._set_busy(False)
        if error is None:
            self._show_text(self.result_box, "\n".join(lines))
            self.status_text.set("Готово.")
        elif isinstance(error, RationalError):
            self.status_text.set(format_status(self.library, error.status))
        else:
            self.status_text.set("Внутренняя ошибка оболочки: %s" % error)

    def _on_experiments(self):
        app_path = Path(self.app_path.get().strip())
        if not app_path.is_file():
            self.status_text.set("Не найден исполняемый файл: %s" % app_path)
        elif not self.runner.busy:
            self._show_text(self.experiment_box, "")
            self._set_busy(True)
            self.runner.start(lambda: run_all_experiments(app_path),
                              self._on_experiments_done)

    def _on_experiments_done(self, result, error):
        self._set_busy(False)
        if error is None:
            output_text, status_text = result
            self._show_text(self.experiment_box, output_text)
            self.status_text.set(status_text)
        else:
            self.status_text.set("Не удалось запустить приложение: %s" % error)


def main():
    if tk is None:
        print("Модуль tkinter не установлен: установите Python с компонентом Tcl/Tk.")
    else:
        root = tk.Tk()
        RationalApp(root)
        root.mainloop()


if __name__ == "__main__":
    main()
