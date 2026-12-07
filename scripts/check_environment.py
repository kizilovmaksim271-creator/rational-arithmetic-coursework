"""Проверка окружения: версии Windows, GCC, Python, Tk, Git и их совместимость.

Запуск из корня проекта: python scripts\\check_environment.py
Результат печатается и сохраняется в results/environment.json (его читают
run_benchmarks.py и fill_coursework.py для строк «Тестовое окружение»).
"""

import json
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = PROJECT_DIR / "results"


def run(command):
    """Вывод команды или пустая строка, если её нет."""
    try:
        completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   timeout=60)
        text = completed.stdout.decode("utf-8", errors="replace").strip()
    except (OSError, subprocess.TimeoutExpired):
        text = ""
    return text


def windows_details():
    """Название процессора и объём памяти через PowerShell (только Windows)."""
    details = {"cpu": platform.processor() or platform.machine(), "memory_gb": ""}
    if os.name == "nt":
        cpu = run(["powershell", "-NoProfile", "-Command",
                   "(Get-CimInstance Win32_Processor | Select-Object -First 1).Name"])
        memory = run(["powershell", "-NoProfile", "-Command",
                      "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"])
        details["cpu"] = cpu or details["cpu"]
        if memory.isdigit():
            details["memory_gb"] = "%.1f" % (int(memory) / 1024 ** 3)
    else:
        try:
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.startswith("model name"):
                    details["cpu"] = line.split(":", 1)[1].strip()
                    break
            kilobytes = int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text())
                            .group(1))
            details["memory_gb"] = "%.1f" % (kilobytes / 1024 ** 2)
        except (OSError, AttributeError):
            pass
    return details


def os_release():
    """Windows 11 сообщает о себе как 10.0, поэтому версия определяется по номеру сборки."""
    release = "%s %s" % (platform.system(), platform.release())
    if os.name == "nt":
        build = platform.version().split(".")[-1]
        if build.isdigit():
            release = "Windows %s (сборка %s)" % ("11" if int(build) >= 22000 else "10", build)
    return release


def tk_version():
    try:
        import tkinter
        version = str(tkinter.TkVersion)
    except ImportError:
        version = ""
    return version


def main():
    RESULTS_DIR.mkdir(exist_ok=True)
    gcc_path = shutil.which("gcc") or ""
    gcc_version_line = run(["gcc", "--version"]).splitlines()[0] if gcc_path else ""
    gcc_version = run(["gcc", "-dumpversion"]) if gcc_path else ""
    gcc_target = run(["gcc", "-dumpmachine"]) if gcc_path else ""
    gcc_bits = 64 if gcc_target.startswith(("x86_64", "amd64", "aarch64")) else (32 if gcc_target else 0)
    python_bits = struct.calcsize("P") * 8
    details = windows_details()
    environment = {
        "os": platform.platform(),
        "os_release": os_release(),
        "os_version": platform.version(),
        "os_bits": 64 if platform.machine().endswith("64") else 32,
        "cpu": details["cpu"],
        "memory_gb": details["memory_gb"],
        "gcc_path": gcc_path,
        "gcc_version_line": gcc_version_line,
        "gcc_version": gcc_version,
        "gcc_target": gcc_target,
        "gcc_bits": gcc_bits,
        "python_version": platform.python_version(),
        "python_executable": sys.executable,
        "python_bits": python_bits,
        "tk_version": tk_version(),
        "git_version": run(["git", "--version"]),
    }
    (RESULTS_DIR / "environment.json").write_text(json.dumps(environment, ensure_ascii=False,
                                                             indent=2), encoding="utf-8")
    rows = [
        ("ОС", "%s (%s), %d бит" % (environment["os_release"], environment["os_version"],
                                     environment["os_bits"])),
        ("Процессор", environment["cpu"]),
        ("Оперативная память", (environment["memory_gb"] + " ГБ") if environment["memory_gb"] else "?"),
        ("GCC", ("%s; цель %s (%d бит); путь %s" % (gcc_version_line, gcc_target, gcc_bits, gcc_path))
         if gcc_path else "НЕ НАЙДЕН в PATH"),
        ("Python", "%s, %d бит, %s" % (environment["python_version"], python_bits, sys.executable)),
        ("Tkinter", ("Tk " + environment["tk_version"]) if environment["tk_version"] else "НЕТ"),
        ("Git", environment["git_version"] or "НЕ НАЙДЕН"),
    ]
    for name, value in rows:
        print("%-20s %s" % (name + ":", value))
    print()
    problems = []
    if not gcc_path:
        problems.append("GCC не найден: установите компилятор и добавьте папку bin в PATH.")
    elif gcc_bits != python_bits:
        problems.append("Разрядность GCC (%d) и Python (%d) различается: Python не загрузит "
                        "rational.dll. См. раздел о совместимости в инструкции." % (gcc_bits, python_bits))
    if not environment["tk_version"]:
        problems.append("Нет tkinter: переустановите Python с компонентом «tcl/tk and IDLE».")
    if not environment["git_version"]:
        problems.append("Git не найден (нужен только для публикации на GitHub).")
    print("\n".join(problems) if problems else "ВСЁ СОВМЕСТИМО: можно собирать проект.")
    print("Сохранено: results/environment.json")
    return 1 if problems and (not gcc_path or gcc_bits != python_bits) else 0


if __name__ == "__main__":
    sys.exit(main())
