#!/usr/bin/env python3
import argparse, subprocess, sys, tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1]))
from build_environment import check_build_environment
from emit_user_bundle import emit_user_bundle
TOOLKIT_MAP = {
    "Master System / Game Gear": ROOT / "sega-8bit-autotoolkit" / "sega_8bit_autotoolkit.py",
    "Genesis / Mega Drive / Sega CD / 32X": ROOT / "sega-16bit-32x-autotoolkit" / "sega_16bit_32x_autotoolkit.py",
    "Sega Saturn": ROOT / "sega-saturn-autotoolkit" / "sega_saturn_autotoolkit.py",
    "Sega Dreamcast": ROOT / "sega-dreamcast-autotoolkit" / "sega_dreamcast_autotoolkit.py",
}

def detect_sega_platform(target: Path) -> str:
    ext = target.suffix.lower()
    if ext in (".sms", ".gg", ".sg"):
        return "Master System / Game Gear"
    if ext in (".md", ".gen", ".smd", ".32x"):
        return "Genesis / Mega Drive / Sega CD / 32X"
    if ext in (".gdi", ".cdi"):
        return "Sega Dreamcast"
    if target.is_file():
        head = target.read_bytes()[:4096]
        if b"SEGA SEGASATURN" in head:
            return "Sega Saturn"
        if b"SEGA SEGAKATANA" in head or b"SEGA DREAMCAST" in head:
            return "Sega Dreamcast"
        if b"SEGA GENESIS" in head or b"SEGA MEGA DRIVE" in head or b"SEGADISCSYSTEM" in head:
            return "Genesis / Mega Drive / Sega CD / 32X"
    return "Sega Dreamcast"

def launch_gui():
    root = tk.Tk()
    root.title("SegaRecomp Studio — Universal Sega Auto-Toolkit (Windows / Linux / macOS)")
    root.geometry("600x265")
    in_var, out_var = tk.StringVar(), tk.StringVar(value=str(ROOT / "_local_tests" / "sega_recomp_out"))
    sys_var, build_var = tk.StringVar(value="Sega Dreamcast"), tk.BooleanVar(value=True)

    def pick_file():
        p = filedialog.askopenfilename(title="Select Sega ROM / Disc Image (.sms, .gg, .md, .32x, .cue, .gdi, .cdi)")
        if p:
            in_var.set(p)
            sys_var.set(detect_sega_platform(Path(p)))

    def pick_out():
        p = filedialog.askdirectory(title="Select Output Directory")
        if p:
            out_var.set(p)

    def run_cmd():
        if not in_var.get() or not out_var.get():
            messagebox.showerror("Missing Input", "Select a Sega ROM/Disc and output directory first.")
            return
        cmd = [sys.executable, str(TOOLKIT_MAP[sys_var.get()]), "-i", in_var.get(), "-o", out_var.get()]
        if build_var.get():
            build_error = check_build_environment()
            if build_error:
                messagebox.showerror("Build Tools Required", build_error)
                return
            cmd.append("--build")
        subprocess.Popen(cmd)
        emit_user_bundle(Path(out_var.get()), Path(in_var.get()).stem)

    tk.Label(root, text="Sega ROM or Disc Image (Master System / Game Gear / Genesis / Sega CD / 32X / Saturn / Dreamcast):").pack(anchor="w", padx=12, pady=(10, 0))
    f1 = tk.Frame(root); f1.pack(fill="x", padx=12)
    tk.Entry(f1, textvariable=in_var).pack(side="left", fill="x", expand=True)
    tk.Button(f1, text="Browse", command=pick_file).pack(side="right", padx=(6, 0))

    tk.Label(root, text="Detected Target Sega Console:").pack(anchor="w", padx=12, pady=(8, 0))
    f_sys = tk.Frame(root); f_sys.pack(fill="x", padx=12)
    ttk.Combobox(f_sys, textvariable=sys_var, values=list(TOOLKIT_MAP.keys()), state="readonly", width=34).pack(side="left")
    tk.Checkbutton(f_sys, text="Auto-Build CMake", variable=build_var).pack(side="left", padx=14)

    tk.Label(root, text="Output Recompilation Project Directory:").pack(anchor="w", padx=12, pady=(8, 0))
    f2 = tk.Frame(root); f2.pack(fill="x", padx=12)
    tk.Entry(f2, textvariable=out_var).pack(side="left", fill="x", expand=True)
    tk.Button(f2, text="Browse", command=pick_out).pack(side="right", padx=(6, 0))

    tk.Button(root, text="Launch Sega Auto-Recompilation Pipeline", command=run_cmd, height=2, bg="#0284c7", fg="white").pack(fill="x", padx=12, pady=12)
    root.mainloop()

def main():
    if len(sys.argv) == 1:
        launch_gui()
        return
    p = argparse.ArgumentParser()
    p.add_argument("--input", "-i", required=True)
    p.add_argument("--out", "-o", required=True)
    p.add_argument("--system", choices=list(TOOLKIT_MAP.keys()))
    p.add_argument("--build", action="store_true")
    args = p.parse_args()
    target = Path(args.input).resolve()
    plat = args.system or detect_sega_platform(target)
    cmd = [sys.executable, str(TOOLKIT_MAP[plat]), "-i", str(target), "-o", args.out]
    if args.build:
        build_error = check_build_environment()
        if build_error:
            p.error(build_error)
        cmd.append("--build")
    result = subprocess.run(cmd).returncode
    emit_user_bundle(Path(args.out), target.stem)
    sys.exit(result)

if __name__ == "__main__":
    main()
