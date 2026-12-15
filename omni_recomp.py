#!/usr/bin/env python3
import argparse
import collections, hashlib, json, re, runpy, shutil, struct, sys
import tkinter as tk
import tkinter.ttk as ttk
from pathlib import Path
from tkinter import filedialog, messagebox
from emit_user_bundle import emit_user_bundle
from auto_heal_recomp import auto_heal_project
from build_environment import check_build_environment

def get_bundle_root() -> Path:
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parent

    executable_dir = Path(sys.executable).resolve().parent
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass))
    candidates.extend((
        executable_dir,
        executable_dir / "_internal",
        executable_dir.parent / "Resources",
        executable_dir.parent / "Resources" / "OmniRecompRuntime" / "_internal",
    ))

    for candidate in candidates:
        if (candidate / "toolkits").is_dir():
            return candidate

    # Preserve a useful path for diagnostics if a packaged build is incomplete.
    return candidates[0] if candidates else executable_dir

ROOT = get_bundle_root()
TK = ROOT / "toolkits"

def resolve_suite(rel_subpath: str, fallback_abs: str) -> Path:
    bundled = TK / rel_subpath
    if bundled.exists():
        return bundled
    fb = Path(fallback_abs)
    return fb if fb.exists() else bundled

STUDIOS = [
    ("PlayStation Suite (PS1 • PSP • PS Vita • PS2 • PS3 • PS4 • PS5)",
     resolve_suite("PSRecomp-AutoToolkits/recomp_studio.py", r"D:\PSRecomp-AutoToolkits\recomp_studio.py"), "#1d4ed8"),
    ("Xbox Suite (Original Xbox • Xbox 360 • Xbox One Fat/S/X • Series X|S)",
     resolve_suite("XboxRecomp-AutoToolkits/xbox_studio.py", r"D:\XboxRecomp-AutoToolkits\xbox_studio.py"), "#15803d"),
    ("Nintendo Suite (NES • SNES • GB/GBA • N64 • DS/3DS • GC/Wii • Wii U • Switch 1/2)",
     resolve_suite("NintendoRecomp-AutoToolkits/nintendo_studio.py", r"D:\NintendoRecomp-AutoToolkits\nintendo_studio.py"), "#dc2626"),
    ("Sega Suite (Master System • Game Gear • Genesis • Sega CD • 32X • Saturn • Dreamcast)",
     resolve_suite("SegaRecomp-AutoToolkits/sega_studio.py", r"D:\SegaRecomp-AutoToolkits\sega_studio.py"), "#0284c7"),
    ("Win95/98/DOS & Arcade Suite (Men in Black Win98 • CPS-1/2/3 • Neo Geo • NAOMI • 3DO • Jaguar)",
     resolve_suite("Arcade-LegacyPC-AutoToolkits/dos-win9x-recomp/win9x_dos_autotoolkit.py",
                   r"D:\Arcade-LegacyPC-AutoToolkits\dos-win9x-recomp\win9x_dos_autotoolkit.py"), "#7c3aed"),
]

HEAL_CHOICES = {
    "Off (0 Passes)": 0,
    "1 Pass": 1,
    "3 Passes": 3,
    "5 Passes": 5,
}

def detect_family_router(target: Path) -> Path:
    ext = target.suffix.lower()
    if ext in (".vpk", ".pkg", ".pbp", ".cso"):
        return STUDIOS[0][1]
    if ext in (".xbe", ".xex", ".xvc", ".msixvc"):
        return STUDIOS[1][1]
    if ext in (".nes", ".sfc", ".smc", ".gb", ".gbc", ".gba", ".z64", ".n64", ".v64", ".nds", ".3ds", ".cci", ".cia", ".dol", ".rvz", ".wbfs", ".rpx", ".wud", ".wux", ".nsp", ".xci", ".nro"):
        return STUDIOS[2][1]
    if ext in (".sms", ".gg", ".md", ".gen", ".smd", ".32x", ".gdi", ".cdi"):
        return STUDIOS[3][1]
    if ext in (".exe", ".com", ".bat", ".j64", ".zip"):
        if target.is_file() and target.read_bytes()[:8].startswith(b"PS-X EXE"):
            return STUDIOS[0][1]
        return STUDIOS[4][1]
    if target.is_file():
        head = target.read_bytes()[:8192]
        if head.startswith((b"PS-X EXE", b"SCE\x00", b"\x7fELF")):
            return STUDIOS[0][1]
        if b"XBEH" in head or b"XEX2" in head:
            return STUDIOS[1][1]
        if b"SEGA" in head:
            return STUDIOS[3][1]
    return STUDIOS[0][1]

def launch_gui():
    root = tk.Tk()
    root.title("OmniRecomp Hub — All-in-One Cross-Platform Static Recompilation Suite")
    root.geometry("710x475")

    default_out = Path.home() / "OmniRecomp_Output"
    in_var = tk.StringVar()
    out_var = tk.StringVar(value=str(default_out))
    build_var = tk.BooleanVar(value=True)
    heal_var = tk.StringVar(value="3 Passes")
    status_var = tk.StringVar(value=f"Ready ({len(STUDIOS)} Suites Bundled)")

    def run_in_process(script: Path, extra_args: list[str]):
        if "--build" in extra_args:
            build_error = check_build_environment()
            if build_error:
                messagebox.showerror("Build Tools Required", build_error)
                return
        if not script.exists():
            messagebox.showerror("Missing Studio Script", f"Could not locate:\n{script}")
            return
        status_var.set(f"Opened: {script.name}")
        old_argv = sys.argv[:]
        _OrigTk = tk.Tk
        def _ChildToplevel(*a, **kw):
            win = tk.Toplevel()
            win.mainloop = lambda: None
            return win
        tk.Tk = _ChildToplevel
        try:
            sys.argv = [str(script)] + extra_args
            runpy.run_path(str(script), run_name="__main__")
        except SystemExit:
            pass
        except Exception as exc:
            messagebox.showerror("Studio Error", f"Error running {script.name}:\n{exc}")
        finally:
            tk.Tk = _OrigTk
            sys.argv = old_argv

    def quick_auto_recomp():
        p = filedialog.askopenfilename(title="Select Any Console ROM, ISO, Package, or Win98 EXE")
        if not p:
            return
        in_var.set(p)
        target = Path(p).resolve()
        router = detect_family_router(target)
        out_path = Path(out_var.get())
        args = ["-i", str(target), "-o", str(out_path)]
        if build_var.get():
            args.append("--build")
        run_in_process(router, args)
        emit_user_bundle(out_path, target.stem)
        passes = HEAL_CHOICES.get(heal_var.get(), 0)
        if passes > 0:
            status_var.set(f"Running Auto-Healer ({passes} passes) on {target.stem}...")
            root.update_idletasks()
            auto_heal_project(out_path, passes=passes)
        status_var.set(f"Completed: {target.name}")
        messagebox.showinfo("Auto-Recompilation Complete", f"Processed {target.name}!\nAuto-Heal Passes: {passes}\nOutput saved to:\n{out_path}")

    def heal_existing_project():
        proj_dir = filedialog.askdirectory(title="Select Existing Recompilation Output Folder to Auto-Heal")
        if not proj_dir:
            return
        passes = max(1, HEAL_CHOICES.get(heal_var.get(), 3))
        status_var.set(f"Auto-Healing {Path(proj_dir).name} ({passes} passes)...")
        root.update_idletasks()
        auto_heal_project(Path(proj_dir), passes=passes)
        status_var.set(f"Finished Auto-Healing: {Path(proj_dir).name}")
        messagebox.showinfo("Auto-Heal Complete", f"Finished {passes}-pass trace-feedback healing on:\n{proj_dir}")

    tk.Label(root, text="Quick Auto-Detect Any Game (35+ Consoles, Handhelds, Arcade & Win95/98):", font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=16, pady=(12, 2))
    f_top = tk.Frame(root)
    f_top.pack(fill="x", padx=16)
    tk.Entry(f_top, textvariable=in_var).pack(side="left", fill="x", expand=True)
    tk.Button(f_top, text="Browse & Auto-Recompile", command=quick_auto_recomp, bg="#0f172a", fg="white").pack(side="right", padx=(6, 0))

    f_opt = tk.Frame(root)
    f_opt.pack(fill="x", padx=16, pady=(6, 8))
    tk.Label(f_opt, text="Output:").pack(side="left")
    tk.Entry(f_opt, textvariable=out_var, width=28).pack(side="left", padx=(4, 10))
    tk.Checkbutton(f_opt, text="Auto-Build CMake", variable=build_var).pack(side="left")
    tk.Label(f_opt, text="Auto-Heal:").pack(side="left", padx=(10, 4))
    ttk.Combobox(f_opt, textvariable=heal_var, values=list(HEAL_CHOICES.keys()), state="readonly", width=14).pack(side="left")

    f_heal = tk.Frame(root)
    f_heal.pack(fill="x", padx=16, pady=(0, 6))
    tk.Button(f_heal, text="Auto-Heal Existing Project Folder...", command=heal_existing_project, bg="#334155", fg="white").pack(side="right")

    tk.Label(root, text="Or Open a Dedicated Console Family Studio:", font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=16, pady=(4, 4))
    for label, script, color in STUDIOS:
        tk.Button(root, text=label, command=lambda s=script: run_in_process(s, []), height=2, bg=color, fg="white").pack(fill="x", padx=16, pady=3)

    tk.Label(root, textvariable=status_var, fg="#475569", anchor="w").pack(fill="x", padx=16, pady=(6, 4))
    root.mainloop()

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--tk-smoke-test":
        # Used by the macOS packaging workflow to prove Tcl/Tk is inside the app.
        smoke_root = tk.Tk()
        smoke_root.withdraw()
        try:
            smoke_root.update_idletasks()
        finally:
            smoke_root.destroy()
        return

    if len(sys.argv) > 1 and sys.argv[1] == "--runtime-dependency-smoke-test":
        from Crypto.Cipher import AES
        from Crypto.Util import Counter
        import capstone
        import construct
        import tabulate
        import tqdm
        import io
        from PIL import Image

        AES.new(bytes(16), AES.MODE_ECB).encrypt(bytes(16))
        Counter.new(128)
        capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        construct.Struct("magic" / construct.Const(b"OMNI")).build({})
        tabulate.tabulate([["runtime", "ok"]])
        list(tqdm.tqdm([1], disable=True))
        png = io.BytesIO()
        Image.new("RGB", (1, 1), (32, 64, 96)).save(png, format="PNG")
        Image.open(io.BytesIO(png.getvalue())).load()
        return

    if len(sys.argv) == 1:
        launch_gui()
        return
    if sys.argv[1].endswith('.py') and Path(sys.argv[1]).exists():
        target_script = sys.argv[1]
        sys.argv = sys.argv[1:]
        runpy.run_path(target_script, run_name='__main__')
        return
    parser = argparse.ArgumentParser(description="OmniRecomp All-in-One Cross-Platform CLI Router")
    parser.add_argument("--input", "-i", required=True)
    parser.add_argument("--out", "-o", required=True)
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--auto-heal-passes", type=int, default=0, help="Number of iterative trace-feedback auto-heal passes (0 to disable)")
    args = parser.parse_args()

    target = Path(args.input).resolve()
    router = detect_family_router(target)
    print(f"[OMNIRECOMP] Auto-routed {target.name} -> {router}")
    sys.argv = [str(router), "-i", str(target), "-o", args.out] + (["--build"] if args.build else [])
    runpy.run_path(str(router), run_name="__main__")
    emit_user_bundle(Path(args.out), target.stem)
    if args.auto_heal_passes > 0:
        auto_heal_project(Path(args.out), passes=args.auto_heal_passes)

if __name__ == "__main__":
    main()

