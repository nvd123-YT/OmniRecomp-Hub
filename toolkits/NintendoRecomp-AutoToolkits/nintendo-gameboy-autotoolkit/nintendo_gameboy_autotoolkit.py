#!/usr/bin/env python3
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROFILER = ROOT.parent / "common" / "nintendo_profiler.py"

def main():
    parser = argparse.ArgumentParser(description="GB/GBC (SM83) & GBA (ARM7TDMI) Static Recompiler")
    parser.add_argument("--input", "-i", required=True, help="Path to .gb, .gbc, or .gba ROM")
    parser.add_argument("--out", "-o", required=True, help="Output recompilation project directory")
    parser.add_argument("--res-scale", type=int, default=4, choices=[1, 2, 3, 4, 6], help="Pixel upscaler multiplier")
    parser.add_argument("--link-udp", action="store_true", default=True, help="Enable UDP Link-Cable multiplayer bridge")
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()

    src = Path(args.input).resolve()
    out_dir = Path(args.out).resolve()
    src_dir = out_dir / "src"
    src_dir.mkdir(parents=True, exist_ok=True)

    is_gba = src.suffix.lower() == ".gba"
    sys_name = "GBA (ARM7TDMI)" if is_gba else "GB/GBC (SM83)"
    base_w, base_h = (240, 160) if is_gba else (160, 144)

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
        f"    NintendoFramePacer pacer(59.7275);\n"
        f'    std::printf("[{sys_name}] Booting {src.stem} | Res={base_w*args.res_scale}x{base_h*args.res_scale} | LinkUDP={"ON" if args.link_udp else "OFF"}\\n");\n'
        f"    return 0;\n"
        f"}}\n",
        encoding="utf-8",
    )

    (out_dir / "CMakeLists.txt").write_text(
        f"cmake_minimum_required(VERSION 3.20)\n"
        f"project({safe_name}_NinHandheldRecomp LANGUAGES CXX)\n"
        f"set(CMAKE_CXX_STANDARD 20)\n"
        f"add_executable(${{PROJECT_NAME}} src/main.cpp)\n"\n        f"if(UNIX)\\n"
        f"    find_package(PkgConfig REQUIRED)\\n"
        f"    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)\\n"
        f"    target_link_libraries(${{PROJECT_NAME}} PRIVATE PkgConfig::SDL2)\\n"
        f"endif()\\n"

        encoding="utf-8",
    )
    print(f"[OK] Scaffolded {sys_name} project for {src.stem} ({base_w*args.res_scale}x{base_h*args.res_scale}).")

    if args.build:
        build_dir = out_dir / "build"
        subprocess.run(["cmake", "-S", str(out_dir), "-B", str(build_dir)], check=True)
        subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release"], check=True)
    if PROFILER.exists():
        subprocess.run([sys.executable, str(PROFILER), "--project", str(out_dir)])

if __name__ == "__main__":
    main()

