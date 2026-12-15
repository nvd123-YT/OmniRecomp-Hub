#!/usr/bin/env python3
import argparse
import json
import shutil
import subprocess
from pathlib import Path

XONE_RUNTIME_HPP = """#pragma once
#include "xbox_input_impulse.hpp"
#include "xbox_perf.hpp"
#include "xbox_trace.hpp"
#include "xbox_netplay.hpp"
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <vector>

struct EraHostRuntime {
    std::vector<uint8_t> pe_image;
    std::vector<uint8_t> esram_heap; // 32 MB committed fast heap emulating Xbox One Fat/S ESRAM
    XboxInputManager input;
    XboxFramePacer pacer{60.0};
    XboxTraceLogger tracer{"xbox_trace_misses.jsonl"};

    EraHostRuntime() : esram_heap(32 * 1024 * 1024, 0) {}

    bool load_pe(const char* path) {
        std::ifstream f(path, std::ios::binary);
        if (!f) return false;
        pe_image.assign((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
        return !pe_image.empty();
    }

    void trigger_achievement_toast(uint32_t id, const char* name) {
        std::printf("[XBOX LIVE ACHIEVEMENT] #%u - %s\\n", id, name ? name : "Achievement Unlocked");
    }
};
"""

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()

    proj = Path(args.project)
    meta = json.loads((proj / "work" / "xboxone_meta.json").read_text(encoding="utf-8"))
    src_dir = proj / "src"
    src_dir.mkdir(parents=True, exist_ok=True)

    common_dir = Path(__file__).resolve().parents[2] / "common"
    for hdr in ("xbox_input_impulse.hpp", "xbox_simd_compat.hpp", "xbox_perf.hpp", "xbox_trace.hpp", "xbox_netplay.hpp", "xbox_execution_engine.hpp"):
        if (common_dir / hdr).exists():
            shutil.copy2(common_dir / hdr, src_dir / hdr)

    (src_dir / "xboxone_runtime.hpp").write_text(XONE_RUNTIME_HPP, encoding="utf-8")
    safe_name = "".join(c if c.isalnum() else "_" for c in meta["title"])

    (src_dir / "main.cpp").write_text(
        f'#include "xboxone_runtime.hpp"\n\n'
        f"int main() {{\n"
        f"    EraHostRuntime rt;\n"
        f'    rt.load_pe("work/pe/Game_relinked.exe");\n'
        f'    std::printf("[XBOX ONE ({meta["hardware_profile"].upper()})] Loaded {meta["title"]} (%zu bytes) | ESRAM=32MB\\n", rt.pe_image.size());\n'
        f"    return 0;\n"
        f"}}\n",
        encoding="utf-8",
    )

    (proj / "CMakeLists.txt").write_text(
        f"cmake_minimum_required(VERSION 3.20)\n"
        f"project({safe_name}_XboxOneRecomp LANGUAGES CXX)\n"
        f"set(CMAKE_CXX_STANDARD 20)\n"
        f"add_executable(${{PROJECT_NAME}} src/main.cpp)\n",
        f"if(UNIX)\\n"
        f"    find_package(PkgConfig REQUIRED)\\n"
        f"    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)\\n"
        f"    target_link_libraries(${{PROJECT_NAME}} PRIVATE PkgConfig::SDL2)\\n"
        f"endif()\\n"
        encoding="utf-8",
    )

    print(f"[OK] Scaffolded cross-platform CMake/C++20 Xbox One ({meta['hardware_profile'].upper()}) project.")
    if args.build:
        build_dir = proj / "build"
        subprocess.run(["cmake", "-S", str(proj), "-B", str(build_dir)], check=True)
        subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release"], check=True)

if __name__ == "__main__":
    main()


