#!/usr/bin/env python3
import argparse
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1]))
from build_environment import check_build_environment
from emit_user_bundle import emit_user_bundle

TOOLKIT_MAP = {
    "NES / SNES": ROOT / "nintendo-8-16bit-autotoolkit" / "nintendo_8_16bit_autotoolkit.py",
    "GB / GBC / GBA": ROOT / "nintendo-gameboy-autotoolkit" / "nintendo_gameboy_autotoolkit.py",
    "Nintendo 64": ROOT / "n64-autotoolkit" / "n64_autotoolkit.py",
    "Nintendo DS / 3DS": ROOT / "nintendo-ds-3ds-autotoolkit" / "nintendo_ds_3ds_autotoolkit.py",
    "GameCube / Wii": ROOT / "nintendo-gc-wii-autotoolkit" / "nintendo_gc_wii_autotoolkit.py",
    "Wii U": ROOT / "nintendo-wiiu-autotoolkit" / "nintendo_wiiu_autotoolkit.py",
    "Nintendo Switch": ROOT / "nintendo-switch-autotoolkit" / "nintendo_switch_autotoolkit.py",
    "Nintendo Switch 2": ROOT / "nintendo-switch2-autotoolkit" / "nintendo_switch2_autotoolkit.py",
}

def detect_nintendo_platform(target: Path) -> str:
    ext = target.suffix.lower()
    name_up = target.name.upper()

    if ext in (".nes", ".sfc", ".smc"):
        return "NES / SNES"
    if ext in (".gb", ".gbc", ".gba"):
        return "GB / GBC / GBA"
    if ext in (".z64", ".n64", ".v64"):
        return "Nintendo 64"
    if ext in (".nds", ".3ds", ".cci", ".cia", ".cxi"):
        return "Nintendo DS / 3DS"
    if ext in (".dol", ".gcm", ".rvz", ".wbfs"):
        return "GameCube / Wii"
    if ext in (".rpx", ".wud", ".wux"):
        return "Wii U"
    if "SWITCH2" in name_up or "OUNCE" in name_up or "T239" in name_up or "NVN2" in name_up:
        return "Nintendo Switch 2"
    if ext in (".nsp", ".xci", ".nro", ".nso"):
        return "Nintendo Switch"

    if target.is_dir():
        if (target / "code").exists() and (target / "content").exists() and (target / "meta").exists():
            return "Wii U"
        if (target / "exefs").exists() or (target / "romfs").exists() or (target / "main.npdm").exists():
            npdm = target / "main.npdm"
            if not npdm.exists():
                npdm = target / "exefs" / "main.npdm"
            if npdm.exists() and b"Ounce" in npdm.read_bytes():
                return "Nintendo Switch 2"
            return "Nintendo Switch"

    if target.is_file():
        head = target.read_bytes()[:65536]
        if head.startswith(b"NES\x1a"):
            return "NES / SNES"
        if head[:4] in (b"\x80\x37\x12\x40", b"\x37\x80\x40\x12", b"\x40\x12\x37\x80"):
            return "Nintendo 64"
        if len(head) >= 0x20 and head[0x18:0x1C] in (b"\x5d\x1c\x9e\xa3", b"\xc2\x33\x9f\x3d"):
            return "GameCube / Wii"
        if head.startswith(b"NSO0") or head.startswith(b"PFS0"):
            return "Nintendo Switch 2" if b"nvn2" in head.lower() else "Nintendo Switch"

    return "Nintendo 64"

def launch_gui():
    root = tk.Tk()
    root.title("NintendoRecomp Studio — Universal Nintendo Auto-Toolkit (Windows / Linux / macOS)")
    root.geometry("620x275")

    in_var = tk.StringVar()
    out_var = tk.StringVar(value=str(ROOT / "_local_tests" / "nintendo_recomp_out"))
    sys_var = tk.StringVar(value="Nintendo 64")
    build_var = tk.BooleanVar(value=True)

    def on_pick_file():
        p = filedialog.askopenfilename(title="Select Any Nintendo ROM / Package / Executable")
        if p:
            in_var.set(p)
            sys_var.set(detect_nintendo_platform(Path(p)))

    def on_pick_dir():
        p = filedialog.askdirectory(title="Select Extracted Nintendo Game Folder")
        if p:
            in_var.set(p)
            sys_var.set(detect_nintendo_platform(Path(p)))

    def on_pick_out():
        p = filedialog.askdirectory(title="Select Output Project Directory")
        if p:
            out_var.set(p)

    def on_run():
        if not in_var.get() or not out_var.get():
            messagebox.showerror("Missing Input", "Select a game file/folder and output path first.")
            return
        script = TOOLKIT_MAP.get(sys_var.get())
        if not script or not script.exists():
            messagebox.showerror("Toolkit Not Found", f"Could not find script:\n{script}")
            return
        cmd = [sys.executable, str(script), "-i", in_var.get(), "-o", out_var.get()]
        if build_var.get():
            build_error = check_build_environment()
            if build_error:
                messagebox.showerror("Build Tools Required", build_error)
                return
            cmd.append("--build")
        subprocess.Popen(cmd)
        emit_user_bundle(Path(out_var.get()), Path(in_var.get()).stem)

    tk.Label(root, text="Game File or Folder (NES / SNES / GB / GBA / N64 / DS / 3DS / GC / Wii / Wii U / Switch / Switch 2):").pack(anchor="w", padx=12, pady=(10, 0))
    f1 = tk.Frame(root)
    f1.pack(fill="x", padx=12)
    tk.Entry(f1, textvariable=in_var).pack(side="left", fill="x", expand=True)
    tk.Button(f1, text="File", command=on_pick_file).pack(side="right", padx=(4, 0))
    tk.Button(f1, text="Folder", command=on_pick_dir).pack(side="right", padx=(4, 0))

    tk.Label(root, text="Detected Target Nintendo Platform:").pack(anchor="w", padx=12, pady=(8, 0))
    f_sys = tk.Frame(root)
    f_sys.pack(fill="x", padx=12)
    ttk.Combobox(f_sys, textvariable=sys_var, values=list(TOOLKIT_MAP.keys()), state="readonly", width=26).pack(side="left")
    tk.Checkbutton(f_sys, text="Auto-Build CMake Output", variable=build_var).pack(side="left", padx=16)

    tk.Label(root, text="Output Recompilation Project Directory:").pack(anchor="w", padx=12, pady=(8, 0))
    f2 = tk.Frame(root)
    f2.pack(fill="x", padx=12)
    tk.Entry(f2, textvariable=out_var).pack(side="left", fill="x", expand=True)
    tk.Button(f2, text="Browse", command=on_pick_out).pack(side="right", padx=(6, 0))

    tk.Button(root, text="Launch Nintendo Auto-Recompilation Pipeline", command=on_run, height=2, bg="#dc2626", fg="white").pack(fill="x", padx=12, pady=12)
    root.mainloop()

def main():
    if len(sys.argv) == 1:
        launch_gui()
        return
    parser = argparse.ArgumentParser(description="NintendoRecomp Studio Universal Router")
    parser.add_argument("--input", "-i", required=True)
    parser.add_argument("--out", "-o", required=True)
    parser.add_argument("--system", choices=list(TOOLKIT_MAP.keys()))
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()

    target = Path(args.input).resolve()
    platform = args.system or detect_nintendo_platform(target)
    script = TOOLKIT_MAP[platform]
    print(f"[NINTENDO STUDIO] Auto-detected {platform} -> {script}")
    cmd = [sys.executable, str(script), "-i", str(target), "-o", args.out]
    if args.build:
        build_error = check_build_environment()
        if build_error:
            parser.error(build_error)
        cmd.append("--build")
    result = subprocess.run(cmd).returncode
    emit_user_bundle(Path(args.out), target.stem)
    sys.exit(result)

if __name__ == "__main__":
    main()
