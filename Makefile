# Makefile для Linux и macOS (в Windows используйте build.bat).
# Результаты сборки: build/librational.a, build/app, build/tests,
# gui/librational.so (для графической оболочки).

CC      ?= gcc
CFLAGS  ?= -Wall -Wextra -Wpedantic -std=c11
INCLUDE  = -Ilibrary/include
SOURCES  = library/src/status.c library/src/memtrack.c library/src/bigint.c \
           library/src/rational.c library/src/rational_sqrt.c
OBJECTS  = $(patsubst library/src/%.c,build/%.o,$(SOURCES))
PYTHON  ?= python3

.PHONY: all clean test test-c test-python sanitize valgrind experiments

all: build/librational.a build/app build/tests gui/librational.so

build:
	mkdir -p build

build/%.o: library/src/%.c library/include/*.h | build
	$(CC) $(CFLAGS) $(INCLUDE) -c $< -o $@

build/librational.a: $(OBJECTS)
	ar rcs $@ $^

build/app: app/main.c app/experiment.c app/experiment.h build/librational.a
	$(CC) $(CFLAGS) $(INCLUDE) -Iapp app/main.c app/experiment.c -Lbuild -lrational -lm -o $@

build/tests: tests/test_library.c build/librational.a
	$(CC) $(CFLAGS) $(INCLUDE) tests/test_library.c -Lbuild -lrational -lm -o $@

gui/librational.so: $(SOURCES) library/include/*.h
	$(CC) $(CFLAGS) -shared -fPIC $(INCLUDE) $(SOURCES) -o $@ -lm

# Все автоматические тесты одной командой.
test: test-c test-python

test-c: build/tests
	./build/tests

test-python: gui/librational.so
	$(PYTHON) tests/test_reference.py
	$(PYTHON) tests/test_gui.py

# Сборка тестов с AddressSanitizer и UndefinedBehaviorSanitizer.
sanitize: | build
	$(CC) $(CFLAGS) -g -fsanitize=address,undefined -fno-omit-frame-pointer $(INCLUDE) \
	    $(SOURCES) tests/test_library.c -lm -o build/tests_sanitized
	./build/tests_sanitized

valgrind: build/tests
	valgrind --leak-check=full --error-exitcode=1 ./build/tests

experiments: build/app
	printf '7\n0\n' | ./build/app

clean:
	rm -rf build gui/librational.so
