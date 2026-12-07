@echo off
rem Build of the project on Windows (GCC from PATH). Can be started from any folder:
rem the script changes to the project folder itself. Commands follow listing 2.1.
cd /d "%~dp0"

echo [1/5] Compiling library...
gcc -Wall -Wextra -std=c11 -Ilibrary/include -c library/src/status.c library/src/memtrack.c library/src/bigint.c library/src/rational.c library/src/rational_sqrt.c || goto error

echo [2/5] Creating static library...
ar rcs librational.a status.o memtrack.o bigint.o rational.o rational_sqrt.o || goto error

echo [3/5] Building app...
gcc -Wall -Wextra -std=c11 -Ilibrary/include -Iapp app/main.c app/experiment.c -L. -lrational -lm -o app || goto error

echo [4/5] Building tests...
gcc -Wall -Wextra -std=c11 -Ilibrary/include tests/test_library.c -L. -lrational -lm -o tests || goto error

echo [5/5] Building DLL for GUI...
gcc -shared -std=c11 -Ilibrary/include library/src/status.c library/src/memtrack.c library/src/bigint.c library/src/rational.c library/src/rational_sqrt.c -o gui/rational.dll -static-libgcc || goto error

echo.
echo BUILD OK
exit /b 0

:error
echo.
echo BUILD FAILED - see messages above
exit /b 1
