# OmniRecomp-Hub — All-in-One Cross-Platform Static Recompilation Package (Windows • Linux • macOS)

Complete, self-contained package bundling **all five static recompilation suites** (35+ consoles, handhelds, arcade boards, and Win95/98/DOS) into one cross-platform repository with native **Windows**, **macOS**, and **Linux** launchers.

## Cross-Platform Launchers

* **Windows:** Double-click `Launch_OmniRecomp.bat`.
* **macOS (Finder):** Download and unzip the matching self-contained app archive. Right-click `Setup_Mac.command`, choose **Open**, then confirm **Open**; it removes the download quarantine flag and launches the bundled app.
* **Linux / Terminal:** Run `chmod +x launch_omni_recomp.sh && ./launch_omni_recomp.sh`.

### Self-contained macOS app

Download the **arm64** or **x86_64** ZIP from the latest successful [Build Self-Contained macOS App workflow](https://github.com/nvd123-YT/OmniRecomp-Hub/actions/workflows/macos-app.yml). The workflow builds a native app for each architecture and includes the Python interpreter, Tcl/Tk, and every toolkit inside `OmniRecomp.app`.

The packaged app does **not** require Homebrew, a separately installed Python/Tcl/Tk runtime, administrator access, or a first-launch runtime download. Releases created from `v*` tags also receive both macOS ZIPs as release assets. A source checkout contains the app launcher/template; use the packaged workflow artifact or tagged release for the ready-to-run app.

## Included Suites (`toolkits/`)

1. **`toolkits/PSRecomp-AutoToolkits/`** — PS1, PSP, PS Vita, PS2, PS3 (`RPCN` + `re-psn`), PS4, PS5
2. **`toolkits/XboxRecomp-AutoToolkits/`** — Original Xbox (`Insignia`), Xbox 360 (`Xenon` + `VMX128`), Xbox One (Fat/S/X), Xbox Series X|S
3. **`toolkits/NintendoRecomp-AutoToolkits/`** — NES, SNES, GB/GBC, GBA, N64, DS, 3DS, GameCube, Wii, Wii U, Switch, Switch 2 (`Amiibo NFC` + `Pretendo`/`Wiimmfi`)
4. **`toolkits/SegaRecomp-AutoToolkits/`** — Master System, Game Gear, Genesis, Sega CD, 32X, Saturn, Dreamcast (`Dreamcast Live` + `VMU`)
5. **`toolkits/Arcade-LegacyPC-AutoToolkits/`** — Win95/98/DOS (`DirectDraw`/`DirectInput` + `XInput`/`DualSense` bridge), CPS-1/2/3, Neo Geo, NAOMI, Model 2/3, 3DO, Atari Jaguar


## Building the recompiled games

The toolkits generate source projects; they do not currently produce Windows, macOS, and Linux game binaries in one click. Running a generated CMake build produces a **native build for the OS and compiler used on that machine**. Separate native builds are needed for each operating system, and cross-platform portability still depends on the generated project and its libraries supporting that OS.

Game compilation is separate from the OmniRecomp launcher. Each build machine needs **CMake 3.24 or newer** and a **C++20-compatible native compiler**. The launcher bundles Python and the toolkit's Python packages, but it does not bundle large OS-specific compilers or CMake.

- **Windows:** Visual Studio 2022 Build Tools with the *Desktop development with C++* workload, or a configured LLVM/MinGW C++ toolchain.
- **macOS:** Xcode Command Line Tools (run `xcode-select --install`), CMake, and SDL2 for toolkit host backends (`brew install cmake sdl2 pkg-config`).
- **Linux:** GCC or Clang with C++20 support, plus SDL2 development files for toolkit host backends (Debian/Ubuntu: `sudo apt install cmake build-essential libsdl2-dev pkg-config`).

### macOS toolkit portability notes

- PS2 host projects use SDL2/OpenGL for windowing, SDL2 for controller/audio input, POSIX sockets, and portable timing/file APIs. Both copies of the PS2 toolkit have the same host changes.
- PSP host projects use SDL2 for windowing, controllers, and audio. On macOS/Linux, the built-in compressed BGM decoder is not Media Foundation; the current SDL fallback handles PCM WAV streams. Windows retains its Media Foundation decoder.
- PS3's runtime has an Apple Metal backend and uses SDL2 for non-Windows input/audio. The macOS workflow builds this runtime.
- Nintendo, Sega, and Xbox controller helpers now have SDL2 backends, with platform-specific native networking and SIMD paths. Their generated POSIX projects link SDL2 where those helpers are compiled.
- PS4, PS5, and PS Vita front ends remain Python orchestration/scaffolding. A generated game still needs to use a host/runtime implementation that supports the target OS; a `.command` launcher alone does not port a game runtime.
- DOS/Win9x and PS1/PSX are intentionally outside this macOS porting pass.

Generated `HOW_TO_PLAY.txt` and build scripts explain/check these prerequisites before compiling.


### Recompiled-game executables

Each toolkit currently generates a CMake/C++ project. Building locally produces a native executable for the operating system and compiler on that machine; it does not create all operating-system binaries from one local build. Generated projects now also include `.github/workflows/build-recompiled-game.yml`. Push a generated project to a GitHub repository to build separate native artifacts for Windows x64, macOS Apple Silicon, macOS Intel, and Linux x64. A platform artifact is produced only when that generated project's code and libraries support the platform.

CMake 3.24+ and a native C++20 compiler are separate requirements for local game builds. The OmniRecomp launcher bundles Python and the toolkit's Python dependencies, not system compilers or CMake.
