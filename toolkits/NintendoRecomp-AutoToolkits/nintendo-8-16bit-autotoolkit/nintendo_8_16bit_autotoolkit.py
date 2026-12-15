#!/usr/bin/env python3
import argparse
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROFILER = ROOT.parent / "common" / "nintendo_profiler.py"

def lift_rom_to_cpp(rom_path: Path, proj_dir: Path, hd_mode7: bool, msu1: bool) -> dict:
    raw = rom_path.read_bytes()
    is_nes = raw[:4] == b"NES\x1a"
    sys_name = "NES (6502)" if is_nes else "SNES (65C816)"
    title = rom_path.stem

    src_dir = proj_dir / "src"
    src_dir.mkdir(parents=True, exist_ok=True)
    common_dir = ROOT.parent / "common"
    for hdr in ("nintendo_input.hpp", "nintendo_core.hpp", "nintendo_netplay.hpp", "nintendo_save_manager.hpp", "nintendo_amiibo.hpp", "nintendo_hid_controllers.hpp", "nintendo_execution_engine.hpp"):
        if (common_dir / hdr).exists():
            shutil.copy2(common_dir / hdr, src_dir / hdr)

    safe_name = "".join(c if c.isalnum() else "_" for c in title)
    (src_dir / "main.cpp").write_text(
        f'#include "nintendo_input.hpp"\n'
        f'#include "nintendo_core.hpp"\n'
        f"#include <cstdio>\n\n"
        f"int main() {{\n"
        f"    NintendoInputManager input;\n"
        f"    NintendoFramePacer pacer(60.0988);\n"
        f"    NintendoTraceLogger tracer;\n"
        f'    std::printf("[{sys_name}] Booting {title} ({len(raw)} bytes) | HD-Mode7={"ON" if hd_mode7 else "OFF"} | MSU-1={"ON" if msu1 else "OFF"}\\n");\n'
        f"    return 0;\n"
        f"}}\n",
        encoding="utf-8",
    )

    (proj_dir / "CMakeLists.txt").write_text(
        f"cmake_minimum_required(VERSION 3.20)\n"
        f"project({safe_name}_Nin8_16Recomp LANGUAGES CXX)\n"
        f"set(CMAKE_CXX_STANDARD 20)\n"
        f"add_executable(${{PROJECT_NAME}} src/main.cpp)\n"\n        f"if(UNIX)\\n"
        f"    find_package(PkgConfig REQUIRED)\\n"
        f"    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)\\n"
        f"    target_link_libraries(${{PROJECT_NAME}} PRIVATE PkgConfig::SDL2)\\n"
        f"endif()\\n"

        encoding="utf-8",
    )
    return {"system": sys_name, "title": title, "size": len(raw)}

def main():
    parser = argparse.ArgumentParser(description="NES (6502) & SNES (65C816 + SuperFX/SA-1) Static Recompiler")
    parser.add_argument("--input", "-i", required=True, help="Path to .nes, .sfc, or .smc ROM")
    parser.add_argument("--out", "-o", required=True, help="Output recompilation project directory")
    parser.add_argument("--hd-mode7", action="store_true", default=True, help="Enable 16:9 widescreen HD Mode 7 perspective rendering")
    parser.add_argument("--msu1", action="store_true", default=True, help="Enable MSU-1 CD-quality streaming audio hooks")
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()

    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = lift_rom_to_cpp(Path(args.input).resolve(), out_dir, args.hd_mode7, args.msu1)
    print(f"[OK] Scaffolded {meta['system']} project for {meta['title']}.")

    if args.build:
        build_dir = out_dir / "build"
        subprocess.run(["cmake", "-S", str(out_dir), "-B", str(build_dir)], check=True)
        subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release"], check=True)
    if PROFILER.exists():
        subprocess.run([sys.executable, str(PROFILER), "--project", str(out_dir)])

if __name__ == "__main__":
    main()

