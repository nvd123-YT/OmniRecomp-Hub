#!/usr/bin/env python3
"""Preflight checks for native CMake/C++ game builds.

The OmniRecomp app bundles Python and toolkit libraries, not platform compilers.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MIN_CMAKE = (3, 24)


def _version_tuple(text: str) -> tuple[int, int]:
    match = re.search(r"cmake version\s+(\d+)\.(\d+)", text, re.IGNORECASE)
    if not match:
        return (0, 0)
    return int(match.group(1)), int(match.group(2))


def _has_visual_studio_cpp() -> bool:
    program_files_x86 = os.environ.get("ProgramFiles(x86)")
    if not program_files_x86:
        return False
    vswhere = Path(program_files_x86) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    if not vswhere.is_file():
        return False
    try:
        result = subprocess.run(
            [
                str(vswhere),
                "-latest",
                "-requires",
                "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                "-property",
                "installationPath",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and bool(result.stdout.strip())


def _has_cpp_compiler() -> bool:
    configured = os.environ.get("CXX", "").strip().strip('"')
    if configured and (Path(configured).is_file() or shutil.which(configured)):
        return True

    if sys.platform == "darwin":
        xcrun = shutil.which("xcrun")
        if xcrun:
            try:
                result = subprocess.run(
                    [xcrun, "--find", "clang++"],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )
                if result.returncode == 0 and result.stdout.strip():
                    return True
            except (OSError, subprocess.SubprocessError):
                pass
        return bool(shutil.which("clang++"))

    if sys.platform == "win32":
        if any(shutil.which(name) for name in ("cl", "clang-cl", "clang++", "g++", "c++")):
            return True
        return _has_visual_studio_cpp()

    return any(shutil.which(name) for name in ("c++", "g++", "clang++"))


def check_build_environment() -> str | None:
    """Return an actionable error string if native build tools are missing."""
    cmake = shutil.which("cmake")
    if not cmake:
        return (
            "CMake 3.24 or newer is required to compile the generated game, "
            "but CMake was not found on PATH. Install CMake, then reopen OmniRecomp."
        )

    try:
        result = subprocess.run(
            [cmake, "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return f"Could not run CMake: {exc}"

    if result.returncode != 0:
        return "CMake was found but could not report its version. Reinstall CMake and try again."

    version = _version_tuple(result.stdout + result.stderr)
    if version < MIN_CMAKE:
        return (
            f"CMake {version[0]}.{version[1]} was found, but these toolkits require "
            "CMake 3.24 or newer. Upgrade CMake and try again."
        )

    if _has_cpp_compiler():
        return None

    if sys.platform == "darwin":
        return (
            "A C++20 compiler was not found. Install Apple's Xcode Command Line Tools "
            "by running 'xcode-select --install' in Terminal, then reopen OmniRecomp."
        )
    if sys.platform == "win32":
        return (
            "A C++ compiler was not found. Install Visual Studio 2022 Build Tools with "
            "the 'Desktop development with C++' workload, or install a C++20-compatible "
            "LLVM/MinGW toolchain. Then reopen OmniRecomp."
        )
    return (
        "A C++ compiler was not found. Install GCC or Clang with C++20 support "
        "(on Debian/Ubuntu: 'sudo apt install build-essential'), then reopen OmniRecomp."
    )
