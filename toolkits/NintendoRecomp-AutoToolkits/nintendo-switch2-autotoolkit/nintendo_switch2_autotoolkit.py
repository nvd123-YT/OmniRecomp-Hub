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

def lift_arm64_block(raw: bytes, max_insns: int = 256) -> str:
    lines = [
        "// Auto-generated AArch64 (ARMv8.2-A Tegra) Static Recompilation Unit",
        '#include "nintendo_input.hpp"',
        '#include "nintendo_core.hpp"',
        '#include "nintendo_amiibo.hpp"',
        '#include "nintendo_netplay.hpp"',
        "#include <cstdint>",
        "",
        "struct Arm64Context {",
        "    uint64_t x[31]{};",
        "    uint64_t sp = 0x80000000ull;",
        "    uint64_t pc = 0;",
        "};",
        "",
        "void nso_entry_lifted(Arm64Context& ctx, NintendoTraceLogger& tracer) {",
    ]
    for off in range(0, min(len(raw) - 3, max_insns * 4), 4):
        insn = struct.unpack("<I", raw[off : off + 4])[0]
        if insn == 0xD503201F:
            lines.append(f"    /* {off:04X} */ /* nop */")
        elif insn == 0xD65F03C0:
            lines.append(f"    /* {off:04X} */ return;")
        elif (insn & 0x7F800000) == 0x52800000:  # MOVZ Wd, #imm16
            rd = insn & 0x1F
            imm16 = (insn >> 5) & 0xFFFF
            hw = (insn >> 21) & 0x3
            lines.append(f"    /* {off:04X} */ ctx.x[{rd}] = 0x{(imm16 << (hw * 16)):X}ull;")
        elif (insn & 0x7F800000) == 0x11000000:  # ADD Wd, Wn, #imm12
            rd = insn & 0x1F
            rn = (insn >> 5) & 0x1F
            imm12 = (insn >> 10) & 0xFFF
            lines.append(f"    /* {off:04X} */ ctx.x[{rd}] = static_cast<uint32_t>(ctx.x[{rn}] + 0x{imm12:X}u);")
        else:
            lines.append(f'    /* {off:04X} */ tracer.log_miss("Switch2", "arm64_op", 0x{off:04X}u, 0x{insn:08X}u);')
    lines.append("}")
    return "\n".join(lines) + "\n"

def main():
    parser = argparse.ArgumentParser(description="Nintendo Switch 2 (Tegra T239 ARMv8.2-A + Ampere NVN2) Static Recompiler")
    parser.add_argument("--input", "-i", required=True)
    parser.add_argument("--out", "-o", required=True)
    parser.add_argument("--upscaler", default="fsr3", choices=["fsr3", "metalfx", "native"])
    parser.add_argument("--joycon2-mouse", action="store_true", default=True)
    parser.add_argument("--vrr-120fps", action="store_true", default=True)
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

    raw = src.read_bytes()
    (src_dir / "nso_recomp_unit.cpp").write_text(lift_arm64_block(raw), encoding="utf-8")

    safe_name = "".join(c if c.isalnum() else "_" for c in src.stem)
    (src_dir / "main.cpp").write_text(
        f'#include "nintendo_input.hpp"\n'
        f'#include "nintendo_core.hpp"\n'
        f'#include "nintendo_amiibo.hpp"\n'
        f'#include "nintendo_netplay.hpp"\n'
        f"#include <cstdio>\n\n"
        f"struct Arm64Context {{ uint64_t x[31]{{}}; uint64_t sp = 0x80000000ull; uint64_t pc = 0; }};\n"
        f"void nso_entry_lifted(Arm64Context& ctx, NintendoTraceLogger& tracer);\n\n"
        f"int main() {{\n"
        f"    NintendoInputManager input;\n"
        f"    NintendoAmiiboManager amiibo;\n"
        f"    NintendoNetplayConfig netplay;\n"
        f"    NintendoFramePacer pacer({'120.0' if args.vrr_120fps else '60.0'});\n"
        f"    NintendoTraceLogger tracer;\n"
        f"    Arm64Context ctx;\n"
        f"    netplay.log_connection(\"Switch 2\");\n"
        f'    std::printf("[SWITCH 2 TEGRA T239] Booting {src.stem} | Upscaler={args.upscaler.upper()} | JoyCon2Mouse={"ON" if args.joycon2_mouse else "OFF"} | 120HzVRR={"ON" if args.vrr_120fps else "OFF"}\\n");\n'
        f"    nso_entry_lifted(ctx, tracer);\n"
        f"    return 0;\n"
        f"}}\n",
        encoding="utf-8",
    )

    (out_dir / "CMakeLists.txt").write_text(
        f"cmake_minimum_required(VERSION 3.20)\n"
        f"project({safe_name}_Switch2Recomp LANGUAGES CXX)\n"
        f"set(CMAKE_CXX_STANDARD 20)\n"
        f"add_executable(${{PROJECT_NAME}} src/main.cpp src/nso_recomp_unit.cpp)\n"\n        f"if(UNIX)\\n"
        f"    find_package(PkgConfig REQUIRED)\\n"
        f"    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)\\n"
        f"    target_link_libraries(${{PROJECT_NAME}} PRIVATE PkgConfig::SDL2)\\n"
        f"endif()\\n"

        encoding="utf-8",
    )

    (work / "switch2_meta.json").write_text(
        json.dumps({"system": "Nintendo Switch 2 (Tegra T239)", "title": src.stem, "upscaler": args.upscaler, "joycon2_mouse": args.joycon2_mouse, "amiibo_nfc": True}, indent=2),
        encoding="utf-8",
    )
    print(f"[OK] Scaffolded & ARM64-lifted Nintendo Switch 2 project for {src.stem} (Upscaler={args.upscaler.upper()}, Amiibo NFC=ON).")

    if args.build:
        build_dir = out_dir / "build"
        subprocess.run(["cmake", "-S", str(out_dir), "-B", str(build_dir)], check=True)
        subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release"], check=True)
    if PROFILER.exists():
        subprocess.run([sys.executable, str(PROFILER), "--project", str(out_dir)])

if __name__ == "__main__":
    main()

