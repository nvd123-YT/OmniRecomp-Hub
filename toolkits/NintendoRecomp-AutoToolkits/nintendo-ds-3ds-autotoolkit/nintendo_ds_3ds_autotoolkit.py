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
    parser = argparse.ArgumentParser(description="Nintendo DS (ARM9/ARM7) & 3DS (ARM11 + PICA200) Static Recompiler")
    parser.add_argument("--input", "-i", required=True, help="Path to .nds, .3ds, .cci, .cia, or .cxi")
    parser.add_argument("--out", "-o", required=True, help="Output recompilation project directory")
    parser.add_argument("--res-scale", type=int, default=4, choices=[1, 2, 3, 4, 6], help="3D internal resolution multiplier (up to 4K)")
    parser.add_argument("--screen-layout", default="side-by-side", choices=["side-by-side", "top-focus", "vertical", "dual-window"])
    parser.add_argument("--right-stick-touch", action="store_true", default=True, help="Map Right Stick / Mouse to Bottom Touchscreen")
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()

    src = Path(args.input).resolve()
    out_dir = Path(args.out).resolve()
    work = out_dir / "work"
    src_dir = out_dir / "src"
    for d in (work, src_dir):
        d.mkdir(parents=True, exist_ok=True)

    ext = src.suffix.lower()
    is_3ds = ext in (".3ds", ".cci", ".cia", ".cxi")
    sys_name = "Nintendo 3DS (ARM11 + PICA200)" if is_3ds else "Nintendo DS (ARM9 + ARM7)"
    top_w, top_h = (400 * args.res_scale, 240 * args.res_scale) if is_3ds else (256 * args.res_scale, 192 * args.res_scale)

    common_dir = ROOT.parent / "common"
    for hdr in ("nintendo_input.hpp", "nintendo_core.hpp", "nintendo_netplay.hpp", "nintendo_save_manager.hpp", "nintendo_amiibo.hpp", "nintendo_hid_controllers.hpp", "nintendo_execution_engine.hpp"):
        if (common_dir / hdr).exists():
            shutil.copy2(common_dir / hdr, src_dir / hdr)

    safe_name = "".join(c if c.isalnum() else "_" for c in src.stem)
    (src_dir / "main.cpp").write_text(
        f'#include "nintendo_input.hpp"\n'
        f'#include "nintendo_core.hpp"\n'
        f'#include "nintendo_netplay.hpp"\n'
        f'#include "nintendo_save_manager.hpp"\n'
        f'#include "nintendo_amiibo.hpp"\n'
        f"#include <cstdio>\n\n"
        f"int main() {{\n"
        f"    NintendoInputManager input;\n"
        f"    NintendoFramePacer pacer(60.0);\n"
        f"    NintendoTraceLogger tracer;\n"
        f"    NintendoUdpBridge net_bridge;\n"
        f"    NintendoSaveStateManager saves;\n"
        f"    NintendoAmiiboManager amiibo;\n"
        f"    net_bridge.init({'11456' if is_3ds else '11454'});\n"
        f'    std::printf("[{sys_name}] Booting {src.stem} | TopRes={top_w}x{top_h} | Layout={args.screen_layout} | Netplay=ON\\n");\n'
        f"    return 0;\n"
        f"}}\n",
        encoding="utf-8",
    )

    (out_dir / "CMakeLists.txt").write_text(
        f"cmake_minimum_required(VERSION 3.20)\n"
        f"project({safe_name}_NinDualScreenRecomp LANGUAGES CXX)\n"
        f"set(CMAKE_CXX_STANDARD 20)\n"
        f"add_executable(${{PROJECT_NAME}} src/main.cpp)\n"\n        f"if(UNIX)\\n"
        f"    find_package(PkgConfig REQUIRED)\\n"
        f"    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)\\n"
        f"    target_link_libraries(${{PROJECT_NAME}} PRIVATE PkgConfig::SDL2)\\n"
        f"endif()\\n"

        encoding="utf-8",
    )

    (work / "ds_3ds_meta.json").write_text(
        json.dumps({"system": sys_name, "title": src.stem, "top_res": f"{top_w}x{top_h}", "layout": args.screen_layout, "netplay": True}, indent=2),
        encoding="utf-8",
    )
    print(f"[OK] Scaffolded {sys_name} project for {src.stem} ({top_w}x{top_h}, {args.screen_layout}).")

    if args.build:
        build_dir = out_dir / "build"
        subprocess.run(["cmake", "-S", str(out_dir), "-B", str(build_dir)], check=True)
        subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release"], check=True)
    if PROFILER.exists():
        subprocess.run([sys.executable, str(PROFILER), "--project", str(out_dir)])

if __name__ == "__main__":
    main()

