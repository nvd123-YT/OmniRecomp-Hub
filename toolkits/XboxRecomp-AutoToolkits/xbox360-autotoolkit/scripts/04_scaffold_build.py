#!/usr/bin/env python3
import argparse
import json
import shutil
import subprocess
from pathlib import Path

X360_RUNTIME_HPP = """#pragma once
#include "xbox_input_impulse.hpp"
#include "xbox_perf.hpp"
#include "xbox_simd_compat.hpp"
#include "xbox_trace.hpp"
#include "xbox_netplay.hpp"
#include <cstdint>
#include <cstring>
#include <vector>

struct XenonContext {
    uint64_t gpr[32]{};
    double fpr[32]{};
    XboxVec128 vr[128]{}; // Full 128-register Xenon VMX128 vector file
    uint64_t lr = 0;
    uint64_t ctr = 0;
    std::vector<uint8_t> ram;
    XboxInputManager input;
    XboxFramePacer pacer{60.0};
    XboxTraceLogger tracer{"xbox_trace_misses.jsonl"};

    XenonContext() : ram(512 * 1024 * 1024, 0) {}

    uint32_t read32(uint32_t va) const {
        uint32_t off = va & 0x1FFFFFFFu;
        if (off < ram.size() - 3) {
            uint32_t v = 0;
            std::memcpy(&v, &ram[off], 4);
            return ((v & 0xFF) << 24) | ((v & 0xFF00) << 8) | ((v >> 8) & 0xFF00) | ((v >> 24) & 0xFF);
        }
        return 0;
    }

    void write32(uint32_t va, uint32_t val) {
        uint32_t off = va & 0x1FFFFFFFu;
        if (off < ram.size() - 3) {
            uint32_t be = ((val & 0xFF) << 24) | ((val & 0xFF00) << 8) | ((val >> 8) & 0xFF00) | ((val >> 24) & 0xFF);
            std::memcpy(&ram[off], &be, 4);
        }
    }
};

using XenonFn = void (*)(XenonContext&);
bool xenon_dispatch(uint32_t va, XenonContext& ctx);
"""

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()

    proj = Path(args.project)
    meta = json.loads((proj / "work" / "xex_meta.json").read_text(encoding="utf-8"))
    src_dir = proj / "src"
    src_dir.mkdir(parents=True, exist_ok=True)

    common_dir = Path(__file__).resolve().parents[2] / "common"
    for hdr in ("xbox_input_impulse.hpp", "xbox_simd_compat.hpp", "xbox_perf.hpp", "xbox_trace.hpp", "xbox_netplay.hpp", "xbox_execution_engine.hpp"):
        if (common_dir / hdr).exists():
            shutil.copy2(common_dir / hdr, src_dir / hdr)

    (src_dir / "xbox360_runtime.hpp").write_text(X360_RUNTIME_HPP, encoding="utf-8")
    safe_name = "".join(c if c.isalnum() else "_" for c in meta["title_id"])

    (src_dir / "main.cpp").write_text(
        f'#include "xbox360_runtime.hpp"\n'
        f"#include <cstdio>\n\n"
        f"int main() {{\n"
        f"    XenonContext ctx;\n"
        f"    ctx.gpr[1] = 0x8F000000u;\n"
        f'    std::printf("[XBOX 360] Booting {meta["title_id"]} at 0x{meta["entry_va"]:08X}...\\n");\n'
        f"    xenon_dispatch(0x{meta['entry_va']:08X}u, ctx);\n"
        f"    return 0;\n"
        f"}}\n",
        encoding="utf-8",
    )

    (proj / "CMakeLists.txt").write_text(
        f"cmake_minimum_required(VERSION 3.20)\n"
        f"project({safe_name}_Xbox360Recomp LANGUAGES CXX)\n"
        f"set(CMAKE_CXX_STANDARD 20)\n"
        f"add_executable(${{PROJECT_NAME}} src/main.cpp src/recomp/xenon_recomp_unit.cpp)\n",
        f"if(UNIX)\\n"
        f"    find_package(PkgConfig REQUIRED)\\n"
        f"    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)\\n"
        f"    target_link_libraries(${{PROJECT_NAME}} PRIVATE PkgConfig::SDL2)\\n"
        f"endif()\\n"
        encoding="utf-8",
    )

    print(f"[OK] Scaffolded cross-platform CMake/C++20 Xbox 360 project for {meta['title_id']}.")
    if args.build:
        build_dir = proj / "build"
        subprocess.run(["cmake", "-S", str(proj), "-B", str(build_dir)], check=True)
        subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release"], check=True)

if __name__ == "__main__":
    main()


