#!/usr/bin/env python3
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROFILER = ROOT.parent / "common" / "nintendo_profiler.py"

def ensure_cli_built() -> Path:
    build_dir = ROOT / "build"
    subprocess.run(["cmake", "-S", str(ROOT), "-B", str(build_dir)], check=True)
    subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release"], check=True)
    for cand in [
        # Windows multi-config generators append Release/ and .exe; macOS
        # Xcode generators append Release/ but keep the native no-suffix name.
        build_dir / "Release" / "n64_recomp_cli.exe",
        build_dir / "n64_recomp_cli.exe",
        build_dir / "Release" / "n64_recomp_cli",
        build_dir / "n64_recomp_cli",
    ]:
        if cand.exists():
            return cand
    raise RuntimeError("Could not locate compiled n64_recomp_cli binary")

def main():
    parser = argparse.ArgumentParser(description="N64AutoRecomp (VR4300 + libultra + Overlay Scanner) Wrapper")
    parser.add_argument("--input", "-i", required=True, help="Path to .z64, .n64, or .v64 ROM")
    parser.add_argument("--out", "-o", required=True, help="Output recompilation project directory")
    parser.add_argument("--build", action="store_true", help="Build generated output CMake project if emitted")
    args = parser.parse_args()

    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "textures" / "override").mkdir(parents=True, exist_ok=True)

    common_dir = ROOT.parent / "common"
    for hdr in ("nintendo_input.hpp", "nintendo_core.hpp"):
        if (common_dir / hdr).exists():
            shutil.copy2(common_dir / hdr, out_dir / hdr)

    cli_bin = ensure_cli_built()
    print(f"[N64] Running native C++ VR4300 lifter: {cli_bin}")
    subprocess.run([str(cli_bin), str(Path(args.input).resolve()), str(out_dir)], check=False)

        # Sanitize generated CMakeLists.txt
    cmake_file = out_dir / "CMakeLists.txt"
    if cmake_file.exists():
        c_txt = cmake_file.read_text(encoding="utf-8", errors="ignore").replace("\x00", "")
        import re
        c_txt = re.sub(r"project\(\s*_Recomp", "project(N64_Rom_Recomp", c_txt)
        cmake_file.write_text(c_txt, encoding="utf-8")
    if args.build and (out_dir / "CMakeLists.txt").exists():
        gen_build = out_dir / "build"
        subprocess.run(["cmake", "-S", str(out_dir), "-B", str(gen_build)], check=True)
        subprocess.run(["cmake", "--build", str(gen_build), "--config", "Release"], check=True)

    if PROFILER.exists():
        subprocess.run([sys.executable, str(PROFILER), "--project", str(out_dir)])
    print(f"[DONE] N64AutoRecomp output ready at: {out_dir}")

if __name__ == "__main__":
    main()

