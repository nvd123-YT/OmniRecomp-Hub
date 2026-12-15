cmake_minimum_required(VERSION 3.20)
project(OmniRecompNativeMacSmoke LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(PkgConfig REQUIRED)
pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)
find_package(OpenGL REQUIRED)
find_package(Threads REQUIRED)

set(TOOLKITS_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../")
set(PSP_RUNTIME "${TOOLKITS_DIR}/PSRecomp-AutoToolkits/psp-autotoolkit/runtime")

add_executable(omni_native_host_smoke
    src/main.cpp
    "${PSP_RUNTIME}/psp_window.cpp"
    "${PSP_RUNTIME}/psp_audio_mixer.cpp"
)

target_include_directories(omni_native_host_smoke PRIVATE
    "${TOOLKITS_DIR}/NintendoRecomp-AutoToolkits/common"
    "${TOOLKITS_DIR}/SegaRecomp-AutoToolkits/common"
    "${TOOLKITS_DIR}/XboxRecomp-AutoToolkits/common"
    "${PSP_RUNTIME}"
)

target_link_libraries(omni_native_host_smoke PRIVATE
    PkgConfig::SDL2
    OpenGL::GL
    Threads::Threads
)

set(PS2_BASELINE "${TOOLKITS_DIR}/PSRecomp-AutoToolkits/ps2-autotoolkit/ps2_baseline")
set(PS2_CPP_INCLUDE "${TOOLKITS_DIR}/PSRecomp-AutoToolkits/ps2-autotoolkit/ps2_cpp/include")

add_library(ps2_legacy_gs_host OBJECT
    "${PS2_BASELINE}/ps2_gs_host.c"
    "${PS2_BASELINE}/ps2_ee.c"
    "${PS2_BASELINE}/ps2_bios.c"
    "${PS2_BASELINE}/ps2_net.c"
    "${PS2_BASELINE}/ps2_sdk_hle.c"
)
target_include_directories(ps2_legacy_gs_host PRIVATE
    "${PS2_BASELINE}"
    "${PS2_CPP_INCLUDE}"
)
target_link_libraries(ps2_legacy_gs_host PRIVATE PkgConfig::SDL2 OpenGL::GL)
