#!/usr/bin/env python3
import argparse
import re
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
    "Original Xbox": ROOT / "xbox-og-autotoolkit" / "xbox_og_autotoolkit.py",
    "Xbox 360": ROOT / "xbox360-autotoolkit" / "xbox360_autotoolkit.py",
    "Xbox One (Fat / S / X)": ROOT / "xboxone-autotoolkit" / "xboxone_autotoolkit.py",
    "Xbox Series X|S": ROOT / "xboxseries-autotoolkit" / "xboxseries_autotoolkit.py",
}

def detect_xbox_console(target: Path) -> str:
    ext = target.suffix.lower()
    if ext == ".xbe":
        return "Original Xbox"
    if ext == ".xex":
        return "Xbox 360"

    if target.is_dir():
        if (target / "default.xbe").exists() or list(target.rglob("*.xbe")):
            return "Original Xbox"
        if (target / "default.xex").exists() or list(target.rglob("*.xex")):
            return "Xbox 360"
        for cfg in list(target.rglob("MicrosoftGame.config")) + list(target.rglob("AppxManifest.xml")):
            txt = cfg.read_text(encoding="utf-8", errors="ignore")
            if "Scarlett" in txt or "XboxSeries" in txt or "d3d12_xs" in txt:
                return "Xbox Series X|S"
            return "Xbox One (Fat / S / X)"
        for exe in target.rglob("*.exe"):
            raw = exe.read_bytes()[:262144]
            if b"d3d12_xs.dll" in raw or b"dstorage_xs.dll" in raw:
                return "Xbox Series X|S"
            if b"era.dll" in raw or b"d3d11_x.dll" in raw or b"d3d12_x.dll" in raw:
                return "Xbox One (Fat / S / X)"

    if target.is_file():
        head = target.read_bytes()[:262144]
        if head.startswith(b"XBEH") or b"XBEH" in head[:8192]:
            return "Original Xbox"
        if head.startswith(b"XEX2") or b"XEX2" in head[:8192]:
            return "Xbox 360"
        if b"d3d12_xs.dll" in head or b"dstorage_xs.dll" in head or b"Scarlett" in head:
            return "Xbox Series X|S"
        if b"era.dll" in head or b"d3d11_x.dll" in head or b"d3d12_x.dll" in head or b"Durango" in head:
            return "Xbox One (Fat / S / X)"

    return "Xbox 360"

def launch_gui():
    root = tk.Tk()
    root.title("XboxRecomp Studio — Cross-Platform Xbox Auto-Toolkit (Windows / Linux / macOS)")
    root.geometry("600x275")

    in_var = tk.StringVar()
    out_var = tk.StringVar(value=str(ROOT / "_local_tests" / "xbox_recomp_out"))
    console_var = tk.StringVar(value="Xbox 360")
    build_var = tk.BooleanVar(value=True)

    def on_pick_file():
        p = filedialog.askopenfilename(title="Select Xbox Game File (.xbe, .xex, .iso, .xvc, .exe)")
        if p:
            in_var.set(p)
            console_var.set(detect_xbox_console(Path(p)))

    def on_pick_dir():
        p = filedialog.askdirectory(title="Select Extracted Xbox Game Folder")
        if p:
            in_var.set(p)
            console_var.set(detect_xbox_console(Path(p)))

    def on_pick_out():
        p = filedialog.askdirectory(title="Select Output Project Directory")
        if p:
            out_var.set(p)

    def on_run():
        if not in_var.get() or not out_var.get():
            messagebox.showerror("Missing Input", "Select a game file/folder and output path first.")
            return
        script = TOOLKIT_MAP.get(console_var.get())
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

    tk.Label(root, text="Game File or Folder (Auto-Detects OG Xbox / Xbox 360 / Xbox One Fat-S-X / Series X|S):").pack(anchor="w", padx=12, pady=(10, 0))
    f1 = tk.Frame(root)
    f1.pack(fill="x", padx=12)
    tk.Entry(f1, textvariable=in_var).pack(side="left", fill="x", expand=True)
    tk.Button(f1, text="File", command=on_pick_file).pack(side="right", padx=(4, 0))
    tk.Button(f1, text="Folder", command=on_pick_dir).pack(side="right", padx=(4, 0))

    tk.Label(root, text="Detected Target Xbox Console:").pack(anchor="w", padx=12, pady=(8, 0))
    f_sys = tk.Frame(root)
    f_sys.pack(fill="x", padx=12)
    ttk.Combobox(f_sys, textvariable=console_var, values=list(TOOLKIT_MAP.keys()), state="readonly", width=26).pack(side="left")
    tk.Checkbutton(f_sys, text="Auto-Build CMake Output", variable=build_var).pack(side="left", padx=16)

    tk.Label(root, text="Output Recompilation Project Directory:").pack(anchor="w", padx=12, pady=(8, 0))
    f2 = tk.Frame(root)
    f2.pack(fill="x", padx=12)
    tk.Entry(f2, textvariable=out_var).pack(side="left", fill="x", expand=True)
    tk.Button(f2, text="Browse", command=on_pick_out).pack(side="right", padx=(6, 0))

    tk.Button(root, text="Launch Xbox Auto-Recompilation Pipeline", command=on_run, height=2, bg="#15803d", fg="white").pack(fill="x", padx=12, pady=12)
    root.mainloop()

def main():
    if len(sys.argv) == 1:
        launch_gui()
        return
    parser = argparse.ArgumentParser(description="XboxRecomp Studio Universal Router")
    parser.add_argument("--input", "-i", required=True)
    parser.add_argument("--out", "-o", required=True)
    parser.add_argument("--console", choices=list(TOOLKIT_MAP.keys()))
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()

    target = Path(args.input).resolve()
    console = args.console or detect_xbox_console(target)
    script = TOOLKIT_MAP[console]
    print(f"[XBOX STUDIO] Auto-detected {console} -> {script}")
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
