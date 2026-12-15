cmake_minimum_required(VERSION 3.20)
project(ps2_cpp_core LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(ps2_core
    src/ps2_memory_bus.cpp
    src/ps2_dmac_vif.cpp
    src/ps2_gs.cpp
    src/ps2_ee_kernel.cpp
    src/ps2_iop_devices.cpp
    src/ps2_network.cpp
    src/ps2_bridge.cpp
)
target_include_directories(ps2_core PUBLIC include)

if(WIN32)
    target_link_libraries(ps2_core PUBLIC opengl32 ws2_32 winmm xinput)
else()
    find_package(PkgConfig REQUIRED)
    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)
    find_package(OpenGL REQUIRED)
    find_package(Threads REQUIRED)
    target_compile_definitions(ps2_core PUBLIC PS2_PLATFORM_SDL=1)
    target_link_libraries(ps2_core PUBLIC PkgConfig::SDL2 OpenGL::GL Threads::Threads)
endif()

option(PS2_BUILD_HARDWARE_TESTS "Build deterministic PS2 host subsystem tests" OFF)
if(PS2_BUILD_HARDWARE_TESTS)
    enable_testing()
    add_executable(ps2_hw_test tests/ps2_hw_test.cpp)
    target_link_libraries(ps2_hw_test PRIVATE ps2_core)
    add_test(NAME ps2_hw_test COMMAND ps2_hw_test)
endif()
