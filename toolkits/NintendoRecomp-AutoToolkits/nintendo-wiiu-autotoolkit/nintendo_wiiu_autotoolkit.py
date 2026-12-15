#!/usr/bin/env python3
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROFILER = ROOT.parent / "common" / "nintendo_profiler.py"

def main():
    parser = argparse.ArgumentParser(description="Nintendo Wii U (Espresso PPC + AMD Latte GX2) Static Recompiler")
    parser.add_argument("--input", "-i", required=True, help="Path to .rpx, .wud, .wux, or unpacked Wii U folder")
    parser.add_argument("--out", "-o", required=True, help="Output recompilation project directory")
    parser.add_argument("--res-scale", type=int, default=2, choices=[1, 2, 3], help="GX2 resolution scale (2x=1440p, 3x=4K)")
    parser.add_argument("--gamepad-mode", default="dual-window", choices=["dual-window", "tab-toggle", "pip"], help="Wii U GamePad DRC display mode")
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()

    src = Path(args.input).resolve()
    out_dir = Path(args.out).resolve()
    work = out_dir / "work"
    src_dir = out_dir / "src"
    for d in (work, src_dir):
        d.mkdir(parents=True, exist_ok=True)

    common_dir = ROOT.parent / "common"
    for hdr in ("nintendo_input.hpp", "nintendo_core.hpp", "nintendo_netplay.hpp", "nintendo_save_manager.hpp", "nintendo_amiibo.hpp", "nintendo_hid_controllers.hpp", "nintendo_execution_engine.hpp"):
        if (common_dir / hdr).exists():
            shutil.copy2(common_dir / hdr, src_dir / hdr)

    safe_name = "".join(c if c.isalnum() else "_" for c in src.stem)
    (src_dir / "main.cpp").write_text(
        f'#include "nintendo_input.hpp"\n'
        f'#include "nintendo_core.hpp"\n'
        f"#include <cstdio>\n\n"
        f"int main() {{\n"
        f"    NintendoInputManager input;\n"
        f"    NintendoFramePacer pacer(60.0);\n"
        f"    NintendoTraceLogger tracer;\n"
        f'    std::printf("[WII U ESPRESSO] Booting {src.stem} | Res={1280*args.res_scale}x{720*args.res_scale} | GamePad={args.gamepad_mode}\\n");\n'
        f"    return 0;\n"
        f"}}\n",
        encoding="utf-8",
    )

    (out_dir / "CMakeLists.txt").write_text(
        f"cmake_minimum_required(VERSION 3.20)\n"
        f"project({safe_name}_WiiURecomp LANGUAGES CXX)\n"
        f"set(CMAKE_CXX_STANDARD 20)\n"
        f"add_executable(${{PROJECT_NAME}} src/main.cpp)\n"\n        f"if(UNIX)\\n"
        f"    find_package(PkgConfig REQUIRED)\\n"
        f"    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)\\n"
        f"    target_link_libraries(${{PROJECT_NAME}} PRIVATE PkgConfig::SDL2)\\n"
        f"endif()\\n"

        encoding="utf-8",
    )

    (work / "wiiu_meta.json").write_text(
        json.dumps({"system": "Nintendo Wii U", "title": src.stem, "res": f"{1280*args.res_scale}x{720*args.res_scale}", "gamepad": args.gamepad_mode}, indent=2),
        encoding="utf-8",
    )
    print(f"[OK] Scaffolded Wii U (Espresso + GX2) project for {src.stem} ({1280*args.res_scale}x{720*args.res_scale}).")

    if args.build:
        build_dir = out_dir / "build"
        subprocess.run(["cmake", "-S", str(out_dir), "-B", str(build_dir)], check=True)
        subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release"], check=True)
    if PROFILER.exists():
        subprocess.run([sys.executable, str(PROFILER), "--project", str(out_dir)])

if __name__ == "__main__":
    main()


