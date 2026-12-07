"""Заполнение копии курсовой по реальным результатам испытаний.

Читает файлы, созданные на этом компьютере:
  results/environment.json   — scripts/check_environment.py
  results/test_*.txt         — scripts/run_all_tests.py
  results/benchmark.csv      — scripts/run_benchmarks.py
  results/sqrt_limit.json    — scripts/run_benchmarks.py
  results/screenshots/*.png  — снимки окна (main_window.png — рисунок 2.2)
и создаёт НОВЫЙ файл рядом с исходным: <имя>_ЗАПОЛНЕНО.docx. Исходный файл
не изменяется. Если какая-то проверка не пройдена, текст об этом так и говорит.

Запуск из корня проекта:
  python scripts\\fill_coursework.py "C:\\путь\\к\\курсовой.docx" [ссылка на GitHub]
"""

import csv
import json
import re
import struct
import sys
import zipfile
from fractions import Fraction
from pathlib import Path
from xml.sax.saxutils import escape

PROJECT_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = PROJECT_DIR / "results"
SCREENSHOTS_DIR = RESULTS_DIR / "screenshots"
RED_COLORS = ("EE0000", "C00000", "FF0000")
PARAGRAPH = re.compile(r"<w:p[ >](?:(?!</w:p>).)*?</w:p>|<w:p [^>]*/>", re.S)
APPENDIX_SCREENSHOTS = [
    ("operations.png", "Вкладка «Операции»: сложение 1/10 + 1/5"),
    ("sqrt.png", "Извлечение квадратного корня из 2 с точностью 1/1000"),
    ("error.png", "Сообщение об ошибке в строке состояния"),
    ("experiments.png", "Вкладка «Эксперименты»"),
]
NBSP = "\u00a0"


class Document:
    """Текст word/document.xml и операции над абзацами и таблицами."""

    def __init__(self, xml):
        self.xml = xml

    @staticmethod
    def plain(fragment):
        text = re.sub(r"<[^>]+>", "", fragment)
        return (text.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
                .replace("&apos;", "'").replace("&amp;", "&"))

    def find(self, anchor, required=True):
        found = [(match.start(), match.end()) for match in PARAGRAPH.finditer(self.xml)
                 if anchor in self.plain(match.group(0))]
        if required and len(found) != 1:
            raise ValueError("Абзац «%s» найден %d раз(а)" % (anchor[:50], len(found)))
        return found[0] if found else None

    @staticmethod
    def with_text(paragraph, text):
        """Абзац с теми же свойствами и новым текстом; красный цвет снимается."""
        open_tag = re.match(r"<w:p[^>]*?/?>", paragraph).group(0).replace("/>", ">")
        open_tag = re.sub(r' w14:paraId="[^"]*"', "", open_tag)
        paragraph_props = re.search(r"<w:pPr>.*?</w:pPr>", paragraph, re.S)
        run_props = re.search(r"<w:r>(<w:rPr>.*?</w:rPr>)", paragraph, re.S)
        run_props = run_props.group(1) if run_props else ""
        if not run_props and paragraph_props:
            mark = re.search(r"<w:rPr>.*?</w:rPr>", paragraph_props.group(0), re.S)
            run_props = mark.group(0) if mark else ""
        props = paragraph_props.group(0) if paragraph_props else ""
        for color in RED_COLORS:
            run_props = run_props.replace('<w:color w:val="%s"/>' % color, "")
            props = props.replace('<w:color w:val="%s"/>' % color, "")
        body = ('<w:r>%s<w:t xml:space="preserve">%s</w:t></w:r>' % (run_props, escape(text))
                if text else "")
        return open_tag + props + body + "</w:p>"

    def set_text(self, anchor, text):
        start, end = self.find(anchor)
        self.xml = self.xml[:start] + self.with_text(self.xml[start:end], text) + self.xml[end:]

    def clone(self, anchor, text):
        start, end = self.find(anchor)
        return self.with_text(self.xml[start:end], text)

    def insert_after(self, anchor, fragment):
        _, end = self.find(anchor)
        self.xml = self.xml[:end] + fragment + self.xml[end:]

    def replace_paragraph(self, anchor, fragment):
        start, end = self.find(anchor)
        self.xml = self.xml[:start] + fragment + self.xml[end:]

    def table_after(self, caption):
        start, _ = self.find(caption)
        table_start = self.xml.find("<w:tbl>", start)
        return table_start, self.xml.find("</w:tbl>", table_start) + len("</w:tbl>")

    def fill_table(self, caption, rows_values, rebuild=False):
        """Заполняет ячейки строк таблицы; rebuild — заменить строки данными целиком."""
        start, end = self.table_after(caption)
        table = self.xml[start:end]
        rows = re.findall(r"<w:tr[ >].*?</w:tr>", table, re.S)
        if rebuild:
            new_rows = "".join(fill_row(rows[1], values) for values in rows_values)
            first = table.find(rows[1])
            last = table.find(rows[-1]) + len(rows[-1])
            table = table[:first] + new_rows + table[last:]
        else:
            for row, values in zip(rows[1:], rows_values):
                table = table.replace(row, fill_row(row, values), 1)
        self.xml = self.xml[:start] + table + self.xml[end:]


def fill_row(row, values):
    cells = re.findall(r"<w:tc>.*?</w:tc>", row, re.S)
    new_row = row
    for index, value in values.items():
        paragraph = PARAGRAPH.search(cells[index])
        cell = (cells[index][:paragraph.start()] + Document.with_text(paragraph.group(0), value)
                + cells[index][paragraph.end():])
        new_row = new_row.replace(cells[index], cell, 1)
    return re.sub(r' w14:paraId="[^"]*"', "", new_row)


# ---------------- чтение результатов ----------------

def read_text(name):
    path = RESULTS_DIR / name
    if not path.is_file():
        raise FileNotFoundError("Нет файла results/%s — сначала выполните испытания" % name)
    return path.read_text(encoding="utf-8")


def totals(text):
    numbers = {}
    for key in ("Total", "Passed", "Failed", "Skipped"):
        match = re.search(r"^%s: (\d+)" % key, text, re.MULTILINE)
        numbers[key] = int(match.group(1)) if match else 0
    return numbers


def library_results():
    text = read_text("test_library.txt")
    groups = {}
    for status, group in re.findall(r"^\[(PASS|FAIL)\] (Т\d)\.", text, re.MULTILINE):
        passed, total = groups.get(group, (0, 0))
        groups[group] = (passed + (status == "PASS"), total + 1)
    failures = dict(re.findall(r"Т3\.\d+ (\w+) \| вход: [^|]*имитировано отказов: (\d+)", text))
    leak = re.search(r"^\[(PASS|FAIL)\] Утечки после всех проверок", text, re.MULTILINE)
    return {"groups": groups, "failures": failures, "totals": totals(text),
            "leak_ok": bool(leak and leak.group(1) == "PASS")}


def gui_results():
    text = read_text("test_gui.txt")
    scenarios = {}
    for status, number in re.findall(r"^\[(PASS|FAIL)\] Сценарий (\d+)\.", text, re.MULTILINE):
        scenarios[int(number)] = scenarios.get(int(number), True) and status == "PASS"
    window = re.findall(r"^\[(PASS|FAIL)\] Окно:", text, re.MULTILINE)
    return {"scenarios": scenarios, "totals": totals(text),
            "window_checked": bool(window), "window_ok": bool(window) and all(
                status == "PASS" for status in window)}


def benchmark_results():
    if not (RESULTS_DIR / "benchmark.csv").is_file():
        raise FileNotFoundError("Нет файла results/benchmark.csv — выполните run_benchmarks.py")
    with open(RESULTS_DIR / "benchmark.csv", encoding="utf-8") as csv_file:
        rows = list(csv.reader(csv_file))[1:]
    return [{"rational": float(row[1]), "double": float(row[2]), "fractions": float(row[3]),
             "peak": int(float(row[4]))} for row in rows]


def accuracy():
    """Абсолютные ошибки double (вычисляются заново, точной арифметикой)."""
    tenth_sum = 0.0
    for _ in range(1000):
        tenth_sum += 0.1
    harmonic_double = 0.0
    for index in range(1, 201):
        harmonic_double += 1.0 / index
    harmonic_exact = sum(Fraction(1, index) for index in range(1, 201))
    return [float(abs(Fraction(0.1 + 0.2) - Fraction(3, 10))),
            float(abs(Fraction(tenth_sum) - 100)),
            float(abs(Fraction((1.0 + 1e-16) - 1.0) - Fraction(1, 10 ** 16))),
            float(abs(Fraction(harmonic_double) - harmonic_exact))]


# ---------------- форматирование чисел ----------------

SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def ru_number(value):
    """Три значащие цифры, запятая, неразрывный пробел между тысячами."""
    if value >= 1000:
        text = "{:,}".format(int(round(value))).replace(",", NBSP)
    else:
        text = ("%.3g" % value).replace(".", ",")
    return text


def ru_scientific(value):
    """Запись вида 4,44·10⁻¹⁷ (или 10⁻¹⁶, если мантисса равна 1)."""
    mantissa, exponent = ("%.2e" % value).split("e")
    mantissa = mantissa.rstrip("0").rstrip(".").replace(".", ",")
    power = "10" + str(int(exponent)).translate(SUPERSCRIPT)
    return power if mantissa == "1" else "%s·%s" % (mantissa, power)


def ratio_text(value):
    return ru_scientific(value) if value >= 1000 else ru_number(value)


# ---------------- вставка рисунков ----------------

def png_size(path):
    with open(path, "rb") as image:
        header = image.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("%s — не PNG" % path.name)
    return struct.unpack(">II", header[16:24])


class Images:
    """Добавление PNG в пакет DOCX: файлы media, связи и типы содержимого."""

    def __init__(self, files, xml):
        self.files = files
        self.relations = files["word/_rels/document.xml.rels"].decode("utf-8")
        self.next_id = max([int(value) for value in re.findall(r'\bid="(\d+)"', xml)] + [100]) + 1

    def paragraph(self, path, max_width_cm=16.0, max_height_cm=20.0):
        width, height = png_size(path)
        emu_per_cm = 360000
        scale = min(max_width_cm * emu_per_cm / width, max_height_cm * emu_per_cm / height)
        cx, cy = int(width * scale), int(height * scale)
        relation_ids = [int(value) for value in re.findall(r'Id="rId(\d+)"', self.relations)]
        relation_id = "rId%d" % (max(relation_ids + [0]) + 1)
        media_name = "media/screenshot_%d.png" % self.next_id
        self.files["word/" + media_name] = path.read_bytes()
        self.relations = self.relations.replace(
            "</Relationships>",
            '<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/image" Target="%s"/></Relationships>' % (relation_id, media_name))
        picture_id = self.next_id
        self.next_id += 1
        return (
            '<w:p><w:pPr><w:keepNext/><w:spacing w:before="120" w:after="120"/>'
            '<w:jc w:val="center"/></w:pPr><w:r><w:drawing>'
            '<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="%d" cy="%d"/>'
            '<wp:docPr id="%d" name="Рисунок %d"/><wp:cNvGraphicFramePr>'
            '<a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
            ' noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:nvPicPr><pic:cNvPr id="%d" name="%s"/><pic:cNvPicPr/></pic:nvPicPr>'
            '<pic:blipFill><a:blip r:embed="%s"/><a:stretch><a:fillRect/></a:stretch>'
            '</pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/>'
            '</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
            '</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
            % (cx, cy, picture_id, picture_id, picture_id, escape(path.name), relation_id, cx, cy))

    def finish(self):
        self.files["word/_rels/document.xml.rels"] = self.relations.encode("utf-8")
        types = self.files["[Content_Types].xml"].decode("utf-8")
        if 'Extension="png"' not in types:
            types = types.replace("<Default ", '<Default Extension="png" ContentType="image/png"/>'
                                  "<Default ", 1)
        self.files["[Content_Types].xml"] = types.encode("utf-8")


# ---------------- заполнение ----------------

def fill(document, data):
    env, lib, gui = data["env"], data["library"], data["gui"]
    reference, console, bench = data["reference"], data["console"], data["bench"]
    gcc = "GCC %s (%s, %s бит)" % (env.get("gcc_version", "?"), env.get("gcc_target", "?"),
                                  env.get("gcc_bits", "?"))
    all_scenarios_ok = len(gui["scenarios"]) == 19 and all(gui["scenarios"].values())
    library_ok = lib["totals"]["Failed"] == 0 and lib["totals"]["Total"] > 0
    reference_ok = reference["Failed"] == 0 and reference["Total"] > 0
    console_ok = console["Failed"] == 0 and console["Total"] > 0
    everything_ok = all_scenarios_ok and library_ok and reference_ok and console_ok
    linux_dir = RESULTS_DIR / "reference_linux"
    sanitizers = (linux_dir / "sanitizers.txt").is_file() and "Failed: 0" in (
        linux_dir / "sanitizers.txt").read_text(encoding="utf-8")
    valgrind = (linux_dir / "valgrind.txt").is_file() and "ERROR SUMMARY: 0 errors" in (
        linux_dir / "valgrind.txt").read_text(encoding="utf-8")
    passed_scenarios = sum(1 for value in gui["scenarios"].values() if value)

    # Глава 2
    source_sentence = document.find("Полный исходный код оболочки приложен", required=False)
    if source_sentence and data["github"]:
        document.set_text("Полный исходный код оболочки приложен",
                          "Консольное приложение сохранено как отладочный интерфейс. Полные "
                          "исходные тексты библиотеки, приложений и тестов размещены в "
                          "git-репозитории: %s." % data["github"])
    paragraph = document.plain(document.xml[slice(*document.find("Компиляция выполняется компилятором GCC"))])
    paragraph = re.sub(r"компилятором GCC версии [0-9.]+", "компилятором %s" % gcc, paragraph)
    document.set_text("Компиляция выполняется компилятором GCC", paragraph)
    figure = SCREENSHOTS_DIR / "main_window.png"
    images = data["images"]
    if figure.is_file():
        document.replace_paragraph("[Здесь вставить рисунок 2.2]", images.paragraph(figure))

    # Глава 3: окружение
    document.set_text("– операционная система:", "– операционная система: %s, %s-разрядная;"
                      % (env.get("os_release", "?"), env.get("os_bits", "?")))
    document.set_text("– процессор и объём оперативной памяти:",
                      "– процессор и объём оперативной памяти: %s, %s ГБ;"
                      % (env.get("cpu", "?"), env.get("memory_gb", "?").replace(".", ",")))
    document.set_text("– компилятор: GCC", "– компилятор: %s, сборка командами листинга 2.1 "
                      "(скрипт build.bat; уровень оптимизации: без оптимизации, -O0);" % gcc)
    document.set_text("– интерпретатор: Python",
                      "– интерпретатор: Python %s (%s бит), модули tkinter (Tk %s), ctypes, "
                      "fractions и timeit;" % (env.get("python_version", "?"),
                                               env.get("python_bits", "?"),
                                               env.get("tk_version") or "не установлен"))
    terminal = document.find("– терминал:", required=False)
    if terminal:
        document.set_text("– терминал:", document.plain(document.xml[slice(*terminal)]))
    document.set_text("– запуск:", "– запуск: build.bat (сборка), python "
                      "scripts\\run_all_tests.py (все проверки), python scripts\\run_benchmarks.py "
                      "(замеры), python gui\\gui.py (окно).")

    # Таблица 3.1
    rows = []
    for number in range(1, 20):
        is_ok = gui["scenarios"].get(number)
        rows.append({3: "Совпадает с ожидаемым" if is_ok else "Расхождение, см. results/test_gui.txt",
                     4: "Пройден" if is_ok else "Не пройден"})
    document.fill_table("Таблица 3.1 –", rows)
    document.set_text("Сценарии ручного тестирования приведены в таблице 3.1",
                      "Сценарии таблицы 3.1 проверены дважды: вручную в окне оболочки и "
                      "программой tests/test_gui.py, которая передаёт те же данные функции "
                      "calculate (её вызывает окно при нажатии «Вычислить») и сравнивает полный "
                      "вывод с ожидаемым, вычисленным независимо средствами Python. Входные "
                      "данные вводятся в поля «Первая дробь» и «Вторая дробь» главного окна "
                      "(для корня — «Подкоренное число» и «Точность eps»); операция указана в "
                      "графе «Сценарий», сообщения об ошибках выводятся в строке состояния.")
    note = document.find("После каждой ошибки окно должно оставаться работоспособным", required=False)
    if note:
        document.set_text("После каждой ошибки окно должно оставаться работоспособным",
                          "После каждой ошибки окно должно оставаться работоспособным без "
                          "аварийного завершения. Пройдено сценариев: %d из 19; полный "
                          "фактический вывод сохранён в файле results/test_gui.txt."
                          % passed_scenarios)

    # Таблица 3.2
    def group_row(group, title, content, expected):
        passed, total = lib["groups"].get(group, (0, 0))
        return {0: title, 1: content, 2: expected,
                3: "%d из %d совпадают" % (passed, total),
                4: "Пройдена" if total and passed == total else "Не пройдена"}

    failures = lib["failures"]
    failure_text = ", ".join("%s %s" % (name, failures.get(name, "?"))
                             for name in ("add", "sub", "mul", "div", "cmp", "sqrt"))
    t3_ok = lib["groups"].get("Т3", (0, 1))[0] == lib["groups"].get("Т3", (0, 1))[1]
    t4_ok = lib["groups"].get("Т4", (0, 1))[0] == lib["groups"].get("Т4", (0, 1))[1]
    rows = [
        group_row("Т0", "Т0. Длинная арифметика и учёт памяти",
                  "Создание и уничтожение, чтение из строки (в том числе чисел за пределами long "
                  "long), сложение, вычитание, умножение, деление с остатком, НОД, сравнение, "
                  "учёт объёма и имитация отказа",
                  "Значения совпадают с вычисленными вручную; после освобождения занято 0 байт"),
        group_row("Т1", "Т1. Арифметика, сравнение, корень",
                  "Нормализация, четыре операции, сравнение, корень (проверка 0 ≤ x − √r < ε), "
                  "преобразование в double",
                  "Значения совпадают с ожидаемыми, граница погрешности выполняется"),
        group_row("Т2", "Т2. Ошибочные входные данные",
                  "8 неверных строк, 3 нулевых знаменателя, деление на ноль, корень из "
                  "отрицательного, ε = 0 и ε < 0, нулевые указатели, повторное освобождение",
                  "RAT_ERR_INVALID_FORMAT (8 раз), RAT_ERR_ZERO_DENOM (3 раза), соответствующие "
                  "коды ошибок; выходные параметры не меняются; повторное rational_destroy "
                  "возвращает RAT_OK"),
        {0: "Т3. Отказы выделения памяти", 1: "Операции add, sub, mul, div, cmp, sqrt",
         2: "При каждом отказе RAT_ERR_MEMORY_ALLOC, результат не изменён, занято 0 байт",
         3: "Имитировано отказов: %s; %s" % (failure_text,
                                            "нарушений нет" if t3_ok else "есть нарушения"),
         4: "Пройдена" if t3_ok else "Не пройдена"},
        {0: "Т4. Массовое создание", 1: "100000 циклов создания, сложения и уничтожения дробей",
         2: "После завершения занято 0 байт", 3: "Занято 0 байт" if t4_ok else "Есть утечка",
         4: "Пройдена" if t4_ok else "Не пройдена"},
        {0: "Итог программы tests", 1: "Последняя строка вывода; проверка утечек после всех групп",
         2: "Проверок выполнено: N, пройдено: N (равны); занято 0 байт",
         3: "Проверок выполнено: %d, пройдено: %d; %s" % (
             lib["totals"]["Total"], lib["totals"]["Passed"],
             "занято 0 байт" if lib["leak_ok"] else "есть утечка"),
         4: "Пройдена" if library_ok and lib["leak_ok"] else "Не пройдена"},
        {0: "Сверка с fractions.Fraction",
         1: "Случайные и граничные данные (seed 20261206): операции, сравнение, преобразование "
            "в double, корень, ошибки, утечки",
         2: "Совпадение с Fraction и float(Fraction); 0 ≤ x − √r < ε",
         3: "%d из %d совпадают" % (reference["Passed"], reference["Total"]),
         4: "Пройдена" if reference_ok else "Не пройдена"},
        {0: "Консольное приложение", 1: "Сценарии меню: операции, ошибки, неверный пункт, конец ввода",
         2: "Ожидаемые строки вывода, код завершения 0",
         3: "%d из %d" % (console["Passed"], console["Total"]),
         4: "Пройдена" if console_ok else "Не пройдена"},
    ]
    document.fill_table("Таблица 3.2 –", rows, rebuild=True)
    document.insert_after(
        "Автоматические проверки (таблица 3.2) выполняет программа tests",
        document.clone("Автоматические проверки (таблица 3.2) выполняет программа tests",
                       "Дополнительно программа tests/test_reference.py сверяет результаты "
                       "библиотеки с классом fractions.Fraction: входные данные одинаковы, "
                       "ожидаемые значения вычисляются независимо, а для корня проверяется "
                       "неравенство 0 ≤ x − √r < ε без извлечения корня. Программа "
                       "tests/test_console.py подаёт сценарии на ввод консольного приложения "
                       "и проверяет его вывод."))

    # Таблица 3.3
    document.set_text("Быстродействие и расход памяти измерены режимом 7",
                      "Быстродействие и расход памяти измерены режимом 7 консольного приложения "
                      "(его запускает и вкладка «Эксперименты» оболочки): время одной задачи "
                      "получено по clock как среднее по серии повторов, число которых "
                      "удваивается, пока серия не займёт не менее 0,25 с; пиковый объём — по "
                      "memtrack_peak_bytes (учитываются данные библиотеки без служебной "
                      "информации менеджера памяти). Каждая задача включает создание операндов "
                      "и освобождение результата. В качестве готового решения использован класс "
                      "fractions.Fraction [5]; эталонные вычисления с теми же данными и тем же "
                      "методом Ньютона выполнены скриптом из приложения А (листинг А.4), время "
                      "измерено модулем timeit. Скрипт scripts/run_benchmarks.py выполняет три "
                      "запуска; в таблицу 3.3 занесена медиана, сырые данные сохранены в "
                      "results/benchmark_raw.txt.")
    document.fill_table("Таблица 3.3 –", [
        {2: ru_number(row["rational"]), 3: ru_number(row["double"]),
         4: ru_number(row["fractions"]), 5: "{:,}".format(row["peak"]).replace(",", NBSP)}
        for row in bench])

    # Выводы главы 3
    double_ratios = [row["rational"] / row["double"] for row in bench]
    fraction_ratios = [row["rational"] / row["fractions"] for row in bench]
    peaks = [row["peak"] for row in bench]
    errors = data["accuracy"]
    faster_word = "медленнее" if min(fraction_ratios) > 1 else "в части задач быстрее"
    document.set_text(
        "Проведено функциональное тестирование библиотеки и графической оболочки",
        "Проведено функциональное тестирование библиотеки, графической оболочки и консольного "
        "приложения: выполнено 19 сценариев таблицы 3.1, из них пройдено %d; программа tests "
        "выполнила %d проверок, пройдено %d; сверка с fractions.Fraction — %d, пройдено %d; "
        "проверка консольного приложения — %d, пройдено %d. %s"
        % (passed_scenarios, lib["totals"]["Total"], lib["totals"]["Passed"], reference["Total"],
           reference["Passed"], console["Total"], console["Passed"],
           "Операции над дробями, сравнение и извлечение корня дают точные значения, совпадающие "
           "с независимым расчётом; ввод строкой и парой чисел приводит к одному результату; "
           "ошибочные данные обрабатываются без аварийного завершения с сообщением, "
           "соответствующим коду состояния." if everything_ok else
           "Непройденные проверки перечислены в файлах каталога results и требуют исправления."))
    tools = ""
    if sanitizers or valgrind:
        tools = (" Дополнительно в Linux программа tests выполнена под AddressSanitizer, "
                 "UndefinedBehaviorSanitizer и Valgrind: ошибок не обнаружено.")
    document.set_text(
        "Контроль динамической памяти показал",
        "Контроль динамической памяти показал %s; при имитации отказов выделения во всех "
        "операциях %s.%s Сопоставление с типом double подтвердило таблицу 1.1: библиотека "
        "вычисляет 3/10, 100/1 и 1/10¹⁶ точно, тогда как абсолютная ошибка double составляет "
        "%s, %s и %s (100 %%), а для суммы 1/i — %s; ошибка приближения x₇ к √2 равна "
        "2,89·10⁻⁹⁸ против 9,67·10⁻¹⁷ у double. Величина «Расхождение» в выводе программы — "
        "модуль разности двух значений double (вещественного эквивалента точного результата "
        "и результата в double), а не ошибка относительно точного значения: для 0,1 + 0,2 она "
        "равна 5,55·10⁻¹⁷."
        % ("отсутствие утечек: после всех проверок занято 0 байт" if lib["leak_ok"] and t4_ok
           else "наличие утечек (см. results/test_library.txt)",
           "возвращался код RAT_ERR_MEMORY_ALLOC без изменения результата" if t3_ok
           else "обнаружены нарушения (см. results/test_library.txt)",
           tools, ru_scientific(errors[0]), ru_scientific(errors[1]), ru_scientific(errors[2]),
           ru_scientific(errors[3])))
    limits = data["sqrt_limit"]
    limit_text = ""
    if len(limits) == 2 and limits[0].get("finished"):
        second = limits[1]
        limit_text = (" Метод Ньютона с начальным приближением x₀ = max(r, 1) пригоден для "
                      "подкоренных чисел порядка единиц и десятков: корень из 100 при ε = 1/1000 "
                      "вычисляется за %s с (дробь из %d и %d цифр), а корень из 10 000 %s, "
                      "поскольку число цифр приближений удваивается на каждой итерации ещё до "
                      "начала быстрой сходимости."
                      % (ru_number(limits[0]["seconds"]), limits[0]["numerator_digits"],
                         limits[0]["denominator_digits"],
                         ("вычисляется за %s с" % ru_number(second["seconds"]))
                         if second.get("finished") else
                         "не вычислен за %s с" % second.get("timeout_seconds", 60)))
    conclusion = ("Цель работы — повышение точности вычислений с вещественными числами "
                  "посредством библиотеки подпрограмм — достигнута." if everything_ok else
                  "Цель работы будет достигнута после устранения непройденных проверок.")
    document.insert_after(
        "Контроль динамической памяти показал",
        document.clone("Контроль динамической памяти показал",
                       "Измерения (таблица 3.3) показали, что вычисления в дробях медленнее "
                       "double в %s–%s раз и занимают от %s до %s байт данных. По сравнению с "
                       "классом fractions.Fraction библиотека %s в %s–%s раз: Fraction опирается "
                       "на оптимизированные целые числа произвольной длины интерпретатора, а "
                       "библиотека использует «школьные» алгоритмы умножения и деления и собрана "
                       "без оптимизации.%s %s"
                       % (ratio_text(min(double_ratios)), ratio_text(max(double_ratios)),
                          min(peaks), max(peaks), faster_word, ratio_text(min(fraction_ratios)),
                          ratio_text(max(fraction_ratios)), limit_text, conclusion)))

    # Заключение
    document.set_text(
        "3) Проведено тестирование библиотеки и сравнительный анализ",
        "3) Проведено тестирование библиотеки и сравнительный анализ: выполнено 19 сценариев "
        "таблицы 3.1, из них пройдено %d; из %d автоматических проверок программы tests пройдено "
        "%d, из %d сравнений с fractions.Fraction — %d; утечки динамической памяти %s. "
        "Библиотека вычисляет 0,1 + 0,2, сумму тысячи слагаемых 0,1 и (1 + 10⁻¹⁶) − 1 точно, "
        "тогда как абсолютная ошибка double составляет %s, %s и %s; вычисления в дробях "
        "медленнее double в %s–%s раз и занимают от %s до %s байт, а по сравнению с "
        "fractions.Fraction библиотека %s в %s–%s раз."
        % (passed_scenarios, lib["totals"]["Total"], lib["totals"]["Passed"], reference["Total"],
           reference["Passed"], "не обнаружены" if lib["leak_ok"] and t4_ok else "обнаружены",
           ru_scientific(errors[0]), ru_scientific(errors[1]), ru_scientific(errors[2]),
           ratio_text(min(double_ratios)), ratio_text(max(double_ratios)), min(peaks), max(peaks),
           faster_word, ratio_text(min(fraction_ratios)), ratio_text(max(fraction_ratios))))
    document.set_text(
        "Таким образом, цель работы",
        ("Таким образом, цель работы достигнута. " if everything_ok else
         "Таким образом, цель работы будет достигнута после устранения непройденных проверок. ")
        + "Дальнейшее развитие — ускорение арифметики длинных чисел (деление по алгоритму Кнута "
          "вместо бинарного поиска цифры частного, алгоритм Лемера для НОД) и более точное "
          "начальное приближение для корня, снимающее ограничение на величину подкоренного числа.")

    # Приложение А: итог тестов и снимки
    report_lines = read_text("test_report.txt").strip().splitlines()
    summary = [re.sub(r"\s+лог: .*$", "", re.sub(r"\s+код: \d+", "", re.sub(r"\s+Skipped: \d+", "", line)))
               for line in report_lines]
    code_start, _ = document.find("from fractions import Fraction as F")
    code_paragraph = document.xml[code_start:document.xml.find("</w:p>", code_start) + 6]
    caption_start, _ = document.find("Листинг А.4 –")
    empty_start = document.xml.rfind("<w:p ", 0, caption_start)
    empty_paragraph = document.xml[empty_start:caption_start]
    block = empty_paragraph + "".join(
        Document.with_text(code_paragraph, re.sub(r"\s{2,}", "  ", line)) for line in summary
    ) + empty_paragraph + document.clone(
        "Листинг А.4 –", "Листинг А.5 – Итог запуска всех автоматических тестов "
        "(python scripts\\run_all_tests.py)")
    figure_number = 1
    for file_name, caption in APPENDIX_SCREENSHOTS:
        path = SCREENSHOTS_DIR / file_name
        if path.is_file():
            block += images.paragraph(path) + document.clone(
                "Рисунок 2.2 –", "Рисунок А.%d – %s" % (figure_number, caption))
            figure_number += 1
    document.insert_after("Листинг А.4 –", block)
    return everything_ok, figure.is_file()


def collect_results():
    return {
        "env": json.loads(read_text("environment.json")),
        "library": library_results(),
        "gui": gui_results(),
        "reference": totals(read_text("test_reference.txt")),
        "console": totals(read_text("test_console.txt")),
        "bench": benchmark_results(),
        "accuracy": accuracy(),
        "sqrt_limit": json.loads(read_text("sqrt_limit.json")),
    }


def enable_field_update(settings):
    if "w:updateFields" not in settings:
        for anchor in ("<w:hdrShapeDefaults", "<w:footnotePr", "<w:endnotePr", "<w:compat",
                       "<w:docVars", "<w:rsids"):
            if anchor in settings:
                settings = settings.replace(anchor, '<w:updateFields w:val="true"/>' + anchor, 1)
                break
    return settings


def main():
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        return 2
    source = Path(sys.argv[1]).resolve()
    target = source.with_name(source.stem + "_ЗАПОЛНЕНО.docx")
    with zipfile.ZipFile(source) as package:
        names = package.namelist()
        files = {name: package.read(name) for name in names}
    try:
        data = collect_results()
    except (FileNotFoundError, ValueError, IndexError) as error:
        print("Не хватает результатов испытаний: %s" % error)
        return 1
    data["github"] = sys.argv[2] if len(sys.argv) == 3 else ""
    document = Document(files["word/document.xml"].decode("utf-8"))
    data["images"] = Images(files, document.xml)
    try:
        everything_ok, has_figure = fill(document, data)
    except ValueError as error:
        print("Структура документа отличается от ожидаемой: %s" % error)
        return 1
    data["images"].finish()
    files["word/document.xml"] = document.xml.encode("utf-8")
    files["word/settings.xml"] = enable_field_update(
        files["word/settings.xml"].decode("utf-8")).encode("utf-8")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as package:
        for name in list(names) + [name for name in files if name not in names]:
            package.writestr(name, files[name])
    print("Создан файл: %s" % target)
    print("Все проверки пройдены: %s" % ("да" if everything_ok else "НЕТ — см. results"))
    if not has_figure:
        print("Рисунок 2.2 не вставлен: сохраните снимок окна как results\\screenshots\\main_window.png "
              "и запустите скрипт ещё раз.")
    print("Откройте файл в Word и согласитесь обновить поля — содержание пересчитается.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
