# Необязательная сборка через CMake (Windows, Linux, macOS).
#   cmake -S . -B build-cmake
#   cmake --build build-cmake
# Динамическая библиотека для оболочки копируется в каталог gui.
cmake_minimum_required(VERSION 3.13)
project(rational_arithmetic C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    add_compile_options(-Wall -Wextra)
endif()

set(LIBRARY_SOURCES
    library/src/status.c
    library/src/memtrack.c
    library/src/bigint.c
    library/src/rational.c
    library/src/rational_sqrt.c)

find_library(MATH_LIBRARY m)

add_library(rational STATIC ${LIBRARY_SOURCES})
target_include_directories(rational PUBLIC library/include)
if(MATH_LIBRARY)
    target_link_libraries(rational PUBLIC ${MATH_LIBRARY})
endif()

add_library(rational_shared SHARED ${LIBRARY_SOURCES})
target_include_directories(rational_shared PUBLIC library/include)
set_target_properties(rational_shared PROPERTIES OUTPUT_NAME rational PREFIX "lib"
                      LIBRARY_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR}/gui
                      RUNTIME_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR}/gui)
if(WIN32)
    set_target_properties(rational_shared PROPERTIES PREFIX "")
endif()
if(MATH_LIBRARY)
    target_link_libraries(rational_shared PRIVATE ${MATH_LIBRARY})
endif()

add_executable(app app/main.c app/experiment.c)
target_include_directories(app PRIVATE app)
target_link_libraries(app PRIVATE rational)

add_executable(tests tests/test_library.c)
target_link_libraries(tests PRIVATE rational)

enable_testing()
add_test(NAME library_tests COMMAND tests)
