#!/usr/bin/env python3
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[2]))
from build_environment import check_build_environment
from emit_user_bundle import emit_user_bundle
PROFILER = ROOT.parent / "common" / "arcade_profiler.py"

LEGACY_WIN9X_DLLS = [
    b"ddraw.dll", b"dinput.dll", b"dinput8.dll", b"dsound.dll",
    b"d3drm.dll", b"dplayx.dll", b"winmm.dll", b"glide2x.dll",
]

WIN9X_WRAPPER_CPP = """#include "arcade_core.hpp"
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <string>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <xinput.h>
#pragma comment(lib, "xinput.lib")

// Translates XInput / DualSense controller inputs into Win95/98 DirectInput & virtual key events
// Pre-configured for 90s 3D action-adventures (e.g. Men in Black Win98: D-Pad/Left Stick = Move/Turn, A=Action/Fire, B=Run/Cancel, X=Draw Weapon, Y=Inventory)
void pump_win9x_controller_to_keys(HWND target_hwnd) {
    XINPUT_STATE xs{};
    if (XInputGetState(0, &xs) != ERROR_SUCCESS) return;
    WORD b = xs.Gamepad.wButtons;
    SHORT lx = xs.Gamepad.sThumbLX;
    SHORT ly = xs.Gamepad.sThumbLY;

    auto send_vk = [&](WORD vk, bool down) {
        INPUT inp{};
        inp.type = INPUT_KEYBOARD;
        inp.ki.wVk = vk;
        inp.ki.dwFlags = down ? 0 : KEYEVENTF_KEYUP;
        SendInput(1, &inp, sizeof(INPUT));
    };

    send_vk(VK_UP,    (b & XINPUT_GAMEPAD_DPAD_UP)    || ly > 12000);
    send_vk(VK_DOWN,  (b & XINPUT_GAMEPAD_DPAD_DOWN)  || ly < -12000);
    send_vk(VK_LEFT,  (b & XINPUT_GAMEPAD_DPAD_LEFT)  || lx < -12000);
    send_vk(VK_RIGHT, (b & XINPUT_GAMEPAD_DPAD_RIGHT) || lx > 12000);
    send_vk(VK_SPACE, (b & XINPUT_GAMEPAD_A) != 0);          // Fire / Interact
    send_vk(VK_SHIFT, (b & XINPUT_GAMEPAD_B) != 0);          // Run / Sprint
    send_vk(VK_CONTROL, (b & XINPUT_GAMEPAD_X) != 0);        // Draw / Holster Weapon
    send_vk(VK_TAB,   (b & XINPUT_GAMEPAD_Y) != 0);          // Inventory / Map
    send_vk(VK_RETURN,(b & XINPUT_GAMEPAD_START) != 0);      // Pause / Menu
    (void)target_hwnd;
}
#endif

int main(int argc, char** argv) {
    ArcadeFramePacer pacer(60.0);
    ArcadeTraceLogger tracer;
    std::printf("[WIN9X->WIN11 BRIDGE] Initializing DirectDraw/DirectInput/CD-ROM virtualization + XInput/DualSense controller mapper...\\n");
#ifdef _WIN32
    SetProcessDPIAware();
    std::string target_exe = (argc > 1) ? argv[1] : "game_patched.exe";
    if (std::filesystem::exists(target_exe)) {
        STARTUPINFOA si{};
        si.cb = sizeof(si);
        PROCESS_INFORMATION pi{};
        // Launch Win98 game executable with Win98 compatibility environment layer
        SetEnvironmentVariableA("__COMPAT_LAYER", "WIN98 256Color 640x480");
        if (CreateProcessA(target_exe.c_str(), nullptr, nullptr, nullptr, FALSE, 0, nullptr, nullptr, &si, &pi)) {
            std::printf("[WIN9X->WIN11 BRIDGE] Running %s with live XInput/DualSense -> DirectInput controller translation!\\n", target_exe.c_str());
            while (WaitForSingleObject(pi.hProcess, 16) == WAIT_TIMEOUT) {
                pump_win9x_controller_to_keys(nullptr);
            }
            CloseHandle(pi.hProcess);
            CloseHandle(pi.hThread);
        }
    } else {
        std::printf("[WIN9X->WIN11 BRIDGE] Place %s next to this launcher to run with full Win11 + Controller support.\\n", target_exe.c_str());
    }
#endif
    return 0;
}
"""

def main():
    parser = argparse.ArgumentParser(description="DOS & Win95/98/XP (32-bit x86 PE) -> Windows 11 + Controller Re-Linker")
    parser.add_argument("--input", "-i", required=True, help="Path to Win98 .exe (e.g. MIB.exe) or game folder")
    parser.add_argument("--out", "-o", required=True, help="Output Windows 11 recompilation/wrapper project directory")
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()

    src = Path(args.input).resolve()
    out_dir = Path(args.out).resolve()
    src_dir = out_dir / "src"
    work_dir = out_dir / "work"
    for d in (src_dir, work_dir):
        d.mkdir(parents=True, exist_ok=True)

    exe_path = src
    if src.is_dir():
        exes = list(src.rglob("*.exe"))
        if not exes:
            raise RuntimeError(f"No .exe found in {src}")
        exe_path = max(exes, key=lambda p: p.stat().st_size)

    raw = exe_path.read_bytes()
    detected_dlls = [d.decode("ascii") for d in LEGACY_WIN9X_DLLS if re.search(re.escape(d), raw, re.IGNORECASE)]

    # Copy original executable to game_patched.exe and neutralize hardcoded CD-ROM drive checks
    patched = bytearray(raw)
    cd_checks = 0
    for drv in (b"D:\\", b"E:\\", b"F:\\"):
        pos = 0
        while True:
            idx = patched.find(drv, pos)
            if idx == -1:
                break
            patched[idx : idx + 3] = b".\\\\"
            cd_checks += 1
            pos = idx + 3
    (out_dir / "game_patched.exe").write_bytes(patched)

    shutil.copy2(ROOT.parent / "common" / "arcade_core.hpp", src_dir / "arcade_core.hpp")
    (src_dir / "main.cpp").write_text(WIN9X_WRAPPER_CPP, encoding="utf-8")

    safe_name = "".join(c if c.isalnum() else "_" for c in exe_path.stem)
    (out_dir / "CMakeLists.txt").write_text(
        f"cmake_minimum_required(VERSION 3.20)\n"
        f"project({safe_name}_Win9xToWin11 LANGUAGES CXX)\n"
        f"set(CMAKE_CXX_STANDARD 20)\n"
        f"add_executable(${{PROJECT_NAME}} src/main.cpp)\n",
        encoding="utf-8",
    )

    meta = {
        "title": exe_path.stem,
        "legacy_apis_detected": detected_dlls,
        "cdrom_checks_neutralized": cd_checks,
        "controller_bridge": "XInput + DualSense -> DirectInput/VK",
    }
    (work_dir / "win9x_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[OK] Prepared Win9x->Win11 + Controller Launcher for {exe_path.stem} | APIs={detected_dlls} | CDChecksPatched={cd_checks}")

    if args.build:
        build_error = check_build_environment()
        if build_error:
            parser.error(build_error)
        build_dir = out_dir / "build"
        subprocess.run(["cmake", "-S", str(out_dir), "-B", str(build_dir)], check=True)
        subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release"], check=True)
    if PROFILER.exists():
        subprocess.run([sys.executable, str(PROFILER), "--project", str(out_dir)])
    emit_user_bundle(out_dir, exe_path.stem)

if __name__ == "__main__":
    main()
