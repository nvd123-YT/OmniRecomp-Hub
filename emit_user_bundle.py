#!/usr/bin/env python3
import sys
from pathlib import Path


def emit_user_bundle(out_dir: Path, title: str = "RecompiledGame"):
    out_dir.mkdir(parents=True, exist_ok=True)
    guide = f"""============================================================
  {title} — Static Recompilation Build & Controls Guide
============================================================

1. BUILD & RUN
   - Windows: Double-click Build_And_Run.bat.
   - macOS:   Run ./build_and_run.sh in Terminal.
   - Linux:   Run ./build_and_run.sh in Terminal.

2. BUILD TOOL REQUIREMENTS
   These are generated project sources, not prebuilt game binaries.
   Each build creates a native executable for the OS where CMake runs.
   This does NOT cross-compile or produce all three OS builds at once.

   Required on the build machine:
   - CMake 3.24 or newer.
   - A native C++20-compatible compiler/toolchain.

   Windows: Visual Studio 2022 Build Tools with the "Desktop development
   with C++" workload, or a configured LLVM/MinGW C++ toolchain.
   macOS:   Xcode Command Line Tools (install with: xcode-select --install).
   Linux:   GCC or Clang with C++20 support (Debian/Ubuntu:
            sudo apt install cmake build-essential).

   CMake and compilers are separate system build tools. They are NOT
   included in the OmniRecomp launcher or in this generated game folder.
   The generated scripts check for missing prerequisites before building.

3. BUILD FOR ALL DESKTOP OPERATING SYSTEMS
   The generated project includes .github/workflows/build-recompiled-game.yml.
   Push the generated project to a GitHub repository; Actions builds it on
   separate native runners and publishes artifacts for:
   - Windows x64
   - macOS Apple Silicon (arm64)
   - macOS Intel (x86_64)
   - Linux x64

   These are independent native builds, not cross-compilation. A platform
   artifact is only produced when that generated project's source and required
   libraries support that operating system. Check the workflow results for
   any platform-specific failures.

4. CONTROLLER SUPPORT (Plug & Play)
   - PlayStation DualSense / DualShock 4 (Adaptive Triggers, Haptics, Lightbar)
   - Xbox One / Series X|S Controllers (Impulse Triggers)
   - Nintendo Switch Pro / Dual Joy-Con / Joy-Con 2 Mouse-Mode / GameCube USB Adapter
   - Sega 6-Button USB/BT / Saturn 3D Pad / Dreamcast Controller + VMU

5. HOTKEYS & FEATURES
   - F2 : Tap / Swap Virtual Amiibo NFC Tag (3DS / Wii U / Switch / Switch 2)
   - F5 : Quick-Save State  |  F9 : Quick-Load State
   - Coverage & Fault Report : Open *_coverage_report.html in your browser
"""
    (out_dir / "HOW_TO_PLAY.txt").write_text(guide, encoding="utf-8")

    bat = r"""@echo off
setlocal
cd /d "%~dp0"

where cmake >nul 2>nul
if errorlevel 1 (
    echo ERROR: CMake 3.24 or newer was not found on PATH.
    echo Install CMake from https://cmake.org/download/, then reopen this window.
    pause
    exit /b 127
)

for /f "tokens=3" %%V in ('cmake --version') do set "CMAKE_VERSION=%%V"
powershell -NoProfile -Command "if ([version]$env:CMAKE_VERSION -lt [version]'3.24') { exit 1 }"
if errorlevel 1 (
    echo ERROR: CMake 3.24 or newer is required. Found %CMAKE_VERSION%.
    pause
    exit /b 127
)

where cl >nul 2>nul
if not errorlevel 1 goto compiler_found
where clang-cl >nul 2>nul
if not errorlevel 1 goto compiler_found
where clang++ >nul 2>nul
if not errorlevel 1 goto compiler_found
where g++ >nul 2>nul
if not errorlevel 1 goto compiler_found
where c++ >nul 2>nul
if not errorlevel 1 goto compiler_found

set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if exist "%VSWHERE%" (
    "%VSWHERE%" -latest -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath >nul
    if not errorlevel 1 goto compiler_found
)
echo ERROR: No C++ compiler was found.
echo Install Visual Studio 2022 Build Tools with the "Desktop development with C++" workload,
echo or install a C++20-compatible LLVM/MinGW toolchain.
pause
exit /b 127

:compiler_found
echo Configuring the native Windows C++ build...
cmake -S . -B build
if errorlevel 1 goto build_failed

echo Building Release executable...
cmake --build build --config Release
if errorlevel 1 goto build_failed

for %%F in (build\Release\*.exe build\*.exe) do (
    if exist "%%~fF" start "" "%%~fF"
)
echo Build finished. If the game did not launch, find its executable under build.
goto done

:build_failed
echo.
echo Build failed. Confirm your compiler supports C++20 and all project dependencies are installed.
pause
exit /b 1

:done
pause
"""
    (out_dir / "Build_And_Run.bat").write_text(bat, encoding="utf-8")

    sh = r"""#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v cmake >/dev/null 2>&1; then
    echo "ERROR: CMake 3.24 or newer was not found on PATH."
    echo "Install CMake from https://cmake.org/download/ and reopen this terminal."
    exit 127
fi

CMAKE_VERSION="$(cmake --version | awk 'NR == 1 { print $3 }')"
if ! awk -v version="$CMAKE_VERSION" 'BEGIN {
    split(version, parts, ".");
    if (parts[1] > 3 || (parts[1] == 3 && parts[2] >= 24)) exit 0;
    exit 1;
}'; then
    echo "ERROR: CMake 3.24 or newer is required. Found $CMAKE_VERSION."
    exit 127
fi

case "$(uname -s)" in
    Darwin)
        if ! command -v xcrun >/dev/null 2>&1 || ! xcrun --find clang++ >/dev/null 2>&1; then
            echo "ERROR: Apple's C++ compiler was not found."
            echo "Install Xcode Command Line Tools with: xcode-select --install"
            exit 127
        fi
        ;;
    Linux)
        if ! command -v c++ >/dev/null 2>&1 && ! command -v g++ >/dev/null 2>&1 && ! command -v clang++ >/dev/null 2>&1; then
            echo "ERROR: No C++ compiler was found."
            echo "Install GCC or Clang with C++20 support (Debian/Ubuntu: sudo apt install build-essential)."
            exit 127
        fi
        ;;
    *)
        echo "ERROR: This helper supports native macOS and Linux builds only."
        exit 2
        ;;
esac

echo "Configuring a native $(uname -s) build..."
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release

APP_PATH="$(find build -maxdepth 4 -type d -name '*.app' -print -quit)"
if [ -n "$APP_PATH" ] && [ "$(uname -s)" = "Darwin" ]; then
    open "$APP_PATH"
    exit 0
fi

GAME_BIN="$(find build -maxdepth 2 -type f -perm -111 ! -name '*.dylib' ! -name '*.so' -print -quit)"
if [ -n "$GAME_BIN" ]; then
    "$GAME_BIN"
else
    echo "Build succeeded. Find the generated native executable under the build folder."
fi
"""
    (out_dir / "build_and_run.sh").write_text(sh, encoding="utf-8")
    (out_dir / "build_and_run.sh").chmod(0o755)
    # Building on one OS creates one native executable. This workflow uses
    # separate native runners to build the same project for each desktop OS.
    game_workflow = """name: Build Recompiled Game (Windows, macOS, Linux)

on:
  push:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    name: Build ${{ matrix.platform }}
    strategy:
      fail-fast: false
      matrix:
        include:
          - runner: windows-latest
            platform: windows-x64
          - runner: macos-26
            platform: macos-arm64
          - runner: macos-26-intel
            platform: macos-x86_64
          - runner: ubuntu-latest
            platform: linux-x64
    runs-on: ${{ matrix.runner }}
    timeout-minutes: 45
    steps:
      - uses: actions/checkout@v5

      - name: Install macOS SDL2 build dependency
        if: runner.os == 'macOS'
        run: brew install sdl2 pkg-config

      - name: Install Linux SDL2 build dependency
        if: runner.os == 'Linux'
        run: |
          sudo apt-get update
          sudo apt-get install -y libsdl2-dev pkg-config

      - name: Check native build tools
        shell: bash
        run: |
          set -euo pipefail
          if ! command -v cmake >/dev/null 2>&1; then
            echo "CMake 3.24 or newer is required."
            exit 1
          fi
          cmake --version

      - name: Configure and build for this operating system
        shell: bash
        run: |
          set -euo pipefail
          cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
          cmake --build build --config Release --parallel 2

      - name: Upload native game build
        uses: actions/upload-artifact@v4
        with:
          name: recompiled-game-${{ matrix.platform }}
          path: build/
          if-no-files-found: error
          retention-days: 30
"""
    workflow_path = out_dir / ".github" / "workflows" / "build-recompiled-game.yml"
    workflow_path.parent.mkdir(parents=True, exist_ok=True)
    workflow_path.write_text(game_workflow, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        emit_user_bundle(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "RecompiledGame")
