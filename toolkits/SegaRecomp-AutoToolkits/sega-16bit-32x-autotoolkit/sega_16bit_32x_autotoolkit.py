#!/usr/bin/env python3
import argparse, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
PROFILER = ROOT.parent / "common" / "sega_profiler.py"

def main():
    p = argparse.ArgumentParser(description="Genesis (68000), Sega CD (PCM/CDDA) & 32X (Dual SH-2) Static Recompiler")
    p.add_argument("--input", "-i", required=True)
    p.add_argument("--out", "-o", required=True)
    p.add_argument("--widescreen", action="store_true", default=True)
    p.add_argument("--build", action="store_true")
    args = p.parse_args()

    src, out_dir = Path(args.input).resolve(), Path(args.out).resolve()
    src_dir = out_dir / "src"
    src_dir.mkdir(parents=True, exist_ok=True)
    for h in ("sega_core.hpp", "sega_netplay.hpp", "sega_hid_controllers.hpp", "sega_vmu_display.hpp", "sega_execution_engine.hpp"):
        if (ROOT.parent / "common" / h).exists():
            shutil.copy2(ROOT.parent / "common" / h, src_dir / h)

    ext = src.suffix.lower()
    sys_name = "Sega 32X (68000 + Dual SH-2)" if ext == ".32x" else "Sega CD (68000 + RF5C164)" if ext in (".bin", ".cue", ".iso", ".chd") else "Genesis / Mega Drive (68000 + YM2612)"
    safe = "".join(c if c.isalnum() else "_" for c in src.stem)
    (src_dir / "main.cpp").write_text(
        f'#include "sega_core.hpp"\n#include "sega_netplay.hpp"\n#include <cstdio>\n'
        f'int main() {{ SegaFramePacer pacer(60.0); SegaUdpNetplayBridge net; net.init(11461); '
        f'std::printf("[{sys_name}] Booting {src.stem} | 16:9={"ON" if args.widescreen else "OFF"}\\n"); return 0; }}\n',
        encoding="utf-8",
    )
    (out_dir / "CMakeLists.txt").write_text(f"cmake_minimum_required(VERSION 3.20)\nproject({safe}_Sega16_32XRecomp LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\nadd_executable(${{PROJECT_NAME}} src/main.cpp)\n"
        f"if(UNIX)\\n"
        f"    find_package(PkgConfig REQUIRED)\\n"
        f"    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)\\n"
        f"    target_link_libraries(${{PROJECT_NAME}} PRIVATE PkgConfig::SDL2)\\n"
        f"endif()\\n", encoding="utf-8")
    print(f"[OK] Scaffolded {sys_name} project for {src.stem}.")
    if args.build:
        subprocess.run(["cmake", "-S", str(out_dir), "-B", str(out_dir / "build")], check=True)
        subprocess.run(["cmake", "--build", str(out_dir / "build"), "--config", "Release"], check=True)
    if PROFILER.exists():
        subprocess.run([sys.executable, str(PROFILER), "--project", str(out_dir)])

if __name__ == "__main__":
    main()


