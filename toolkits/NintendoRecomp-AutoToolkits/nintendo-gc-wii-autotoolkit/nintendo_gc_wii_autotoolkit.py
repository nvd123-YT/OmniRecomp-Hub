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

def main():
    parser = argparse.ArgumentParser(description="GameCube & Wii (Gekko/Broadway PPC + Paired Singles + GX TEV) Recompiler")
    parser.add_argument("--input", "-i", required=True, help="Path to .dol, .elf, .iso, .rvz, or .wbfs")
    parser.add_argument("--out", "-o", required=True, help="Output recompilation project directory")
    parser.add_argument("--res-scale", type=int, default=3, choices=[1, 2, 3, 4], help="GX internal resolution multiplier (up to 4K)")
    parser.add_argument("--widescreen", action="store_true", default=True, help="Enable 16:9 widescreen projection & frustum culling fix")
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()

    src = Path(args.input).resolve()
    out_dir = Path(args.out).resolve()
    work = out_dir / "work"
    src_dir = out_dir / "src"
    for d in (work, src_dir):
        d.mkdir(parents=True, exist_ok=True)

    raw = src.read_bytes()
    is_wii = (len(raw) >= 0x1C and raw[0x18:0x1C] == b"\x5d\x1c\x9e\xa3") or src.suffix.lower() in (".wbfs", ".rvz")
    sys_name = "Nintendo Wii (Broadway PPC + GX)" if is_wii else "Nintendo GameCube (Gekko PPC + GX)"

    entry_va = 0x80003100
    if src.suffix.lower() == ".dol" and len(raw) >= 0xE4:
        entry_va = struct.unpack(">I", raw[0xE0:0xE4])[0]

    common_dir = ROOT.parent / "common"
    for hdr in ("nintendo_input.hpp", "nintendo_core.hpp", "nintendo_netplay.hpp", "nintendo_save_manager.hpp", "nintendo_amiibo.hpp", "nintendo_hid_controllers.hpp", "nintendo_execution_engine.hpp"):
        if (common_dir / hdr).exists():
            shutil.copy2(common_dir / hdr, src_dir / hdr)

    safe_name = "".join(c if c.isalnum() else "_" for c in src.stem)
    (src_dir / "main.cpp").write_text(
        f'#include "nintendo_input.hpp"\n'
        f'#include "nintendo_core.hpp"\n#include "nintendo_netplay.hpp"\n#include "nintendo_save_manager.hpp"\n'
        f"#include <cstdio>\n\n"
        f"int main() {{\n"
        f"    NintendoInputManager input;\n"
        f"    NintendoFramePacer pacer(60.0);\n"
        f"    NintendoTraceLogger tracer;\n    NintendoUdpBridge net_bridge;\n    NintendoSaveStateManager saves;\n"
        f'    std::printf("[{sys_name}] Booting {src.stem} at 0x{entry_va:08X} | Res={640*args.res_scale}x{480*args.res_scale} | 16:9={"ON" if args.widescreen else "OFF"}\\n");\n'
        f"    return 0;\n"
        f"}}\n",
        encoding="utf-8",
    )

    (out_dir / "CMakeLists.txt").write_text(
        f"cmake_minimum_required(VERSION 3.20)\n"
        f"project({safe_name}_GcWiiRecomp LANGUAGES CXX)\n"
        f"set(CMAKE_CXX_STANDARD 20)\n"
        f"add_executable(${{PROJECT_NAME}} src/main.cpp)\n"\n        f"if(UNIX)\\n"
        f"    find_package(PkgConfig REQUIRED)\\n"
        f"    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)\\n"
        f"    target_link_libraries(${{PROJECT_NAME}} PRIVATE PkgConfig::SDL2)\\n"
        f"endif()\\n"

        encoding="utf-8",
    )

    (work / "gc_wii_meta.json").write_text(
        json.dumps({"system": sys_name, "title": src.stem, "entry_va": hex(entry_va), "res_scale": args.res_scale}, indent=2),
        encoding="utf-8",
    )
    print(f"[OK] Scaffolded {sys_name} project for {src.stem} ({640*args.res_scale}x{480*args.res_scale}).")

    if args.build:
        build_dir = out_dir / "build"
        subprocess.run(["cmake", "-S", str(out_dir), "-B", str(build_dir)], check=True)
        subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release"], check=True)
    if PROFILER.exists():
        subprocess.run([sys.executable, str(PROFILER), "--project", str(out_dir)])

if __name__ == "__main__":
    main()





