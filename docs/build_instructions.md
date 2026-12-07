# Сборка и запуск

## 1. Что установить

| Программа | Обязательна | Где взять |
|---|---|---|
| MinGW-w64 GCC (Windows) | да | MSYS2 (`pacman -S mingw-w64-ucrt-x86_64-gcc`) или WinLibs; добавить папку `bin` в PATH |
| Python 3.8+ | да | python.org; при установке отметить «tcl/tk and IDLE» и «Add python.exe to PATH» |
| Git | для GitHub | git-scm.com |
| VS Code | нет | code.visualstudio.com |
| CMake | нет | cmake.org |

Проверка в новом окне терминала:

```
gcc --version
gcc -dumpmachine        (64 бита: x86_64-w64-mingw32)
python --version
python -c "import tkinter, struct; print(tkinter.TkVersion, struct.calcsize('P')*8)"
```

Разрядность Python (второе число) должна совпадать с разрядностью GCC: 64-битный
Python не загрузит 32-битную `rational.dll` (ошибка WinError 193). Классический
MinGW (mingw.org, GCC 6.3.0) собирает только 32-битные программы — для
64-битного Python нужен MinGW-w64.

## 2. Получение проекта

- Архив: распакуйте `rational-arithmetic-coursework.zip` в папку без кириллицы и пробелов
  в пути, например `C:\projects\rational-arithmetic-coursework`.
- GitHub: `git clone <адрес репозитория>`.
- VS Code: «Файл → Открыть папку…» → папка проекта; терминал — «Терминал → Создать терминал».

В корне должны быть `build.bat`, `Makefile`, каталоги `library`, `app`, `gui`, `tests`.

## 3. Сборка

Windows: `build.bat`. Скрипт выполняет команды листинга 2.1 и собирает:

| Шаг | Что компилируется | Результат |
|---|---|---|
| 1 | library/src/*.c | status.o, memtrack.o, bigint.o, rational.o, rational_sqrt.o |
| 2 | объектные файлы | статическая библиотека librational.a |
| 3 | app/main.c, app/experiment.c + librational.a | app.exe |
| 4 | tests/test_library.c + librational.a | tests.exe |
| 5 | library/src/*.c | динамическая библиотека gui\rational.dll для Python |

Статическая библиотека встраивается в app.exe и tests.exe, поэтому они не требуют DLL.
Оболочка на Python загружает `gui\rational.dll` через ctypes по пути рядом с `rational_lib.py`
(другой путь можно задать переменной окружения `RATIONAL_LIBRARY`).

Linux: `make` (результаты в `build/`, библиотека для Python — `gui/librational.so`).
CMake (любая ОС): `cmake -S . -B build-cmake` и `cmake --build build-cmake`.

## 4. Консольное приложение

`app.exe` (Linux: `./build/app`). Введите номер пункта и дроби:

```
Выберите пункт: 6
Подкоренное число: 2
Точность eps: 1/1000
Результат: 665857/470832
Вещественный эквивалент: 1.4142135623746899
sqrt: 1.4142135623730951
Расхождение: 1.59e-12
```

## 5. Графическая оболочка

`python gui\gui.py` (Linux: `python3 gui/gui.py`). Вкладка «Операции»: введите дроби,
выберите операцию, нажмите «Вычислить» (или Enter). Для корня поля называются
«Подкоренное число» и «Точность eps». Ошибки выводятся в строке состояния внизу.
Вкладка «Эксперименты» запускает режим 7 консольного приложения (нужен собранный app.exe)
и эталонные замеры fractions.Fraction.

## 6. Тесты и эксперименты

См. [testing_instructions.md](testing_instructions.md).
