#!/usr/bin/env python3
"""Audit toolkit imports against the bundled runtime dependency manifests.

This catches normal and literal dynamic imports in the toolkit runtime sources.
It intentionally skips test modules: test-only dependencies do not belong in
the end-user app. Add discovered third-party packages to both manifests.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLKITS = ROOT / "toolkits"
COLLECT_MANIFEST = ROOT / "packaging" / "pyinstaller-collect.txt"
RUNTIME_MANIFEST = ROOT / "packaging" / "runtime-requirements.txt"

IMPORT_TO_DISTRIBUTION = {
    "Crypto": "pycryptodome",
    "PIL": "pillow",
    "yaml": "pyyaml",
    "elftools": "pyelftools",
    "bs4": "beautifulsoup4",
    "cv2": "opencv-python",
    "sklearn": "scikit-learn",
}

# tomli is only used as a fallback on Python versions before 3.11. The app
# runtime is Python 3.14, where tomllib is part of the standard library.
RUNTIME_OPTIONAL_FALLBACKS = {"tomli"} if sys.version_info >= (3, 11) else set()

# These APIs are supplied only by an installed IDA Pro environment. The
# associated analysis scripts are optional developer tooling, not app runtime
# dependencies, and IDA does not permit redistributing its Python modules.
HOST_PROVIDED_IMPORTS = {
    "idapro", "ida_auto", "ida_bytes", "ida_funcs", "ida_nalt",
    "ida_xref", "idaapi", "idautils", "idc",
}


def normalized(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def read_requirement_names(path: Path) -> set[str]:
    names: set[str] = set()
    if not path.is_file():
        return names
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        line = line.split(";", 1)[0].strip()
        match = re.match(r"([A-Za-z0-9_.-]+)", line)
        if match:
            names.add(normalized(match.group(1)))
    return names


def toolkit_sources() -> list[Path]:
    paths = []
    for path in TOOLKITS.rglob("*.py"):
        relative = path.relative_to(TOOLKITS)
        parts = {part.lower() for part in relative.parts}
        if "test" in parts or "tests" in parts or path.name.lower().startswith("test_"):
            continue
        paths.append(path)
    return paths


def local_module_names(paths: list[Path]) -> set[str]:
    names = set(sys.stdlib_module_names) | set(sys.builtin_module_names)
    names.update({"__future__", "_tkinter"})
    # First-party helper modules live beside omni_recomp.py at the repo root.
    names.update(path.stem for path in ROOT.glob("*.py"))
    for path in paths:
        if path.name == "__init__.py":
            names.add(path.parent.name)
        else:
            names.add(path.stem)
        # Namespace-package and sys.path-added toolkit folders.
        names.add(path.parent.name)
    return names


def imported_roots(path: Path) -> list[tuple[str, int]]:
    source = path.read_text(encoding="utf-8-sig", errors="replace")
    tree = ast.parse(source, filename=str(path))
    results: list[tuple[str, int]] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                results.append((alias.name.split(".", 1)[0], node.lineno))
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                results.append((node.module.split(".", 1)[0], node.lineno))
        elif isinstance(node, ast.Call) and node.args:
            dynamic_name = None
            if isinstance(node.func, ast.Name) and node.func.id == "__import__":
                dynamic_name = node.args[0]
            elif isinstance(node.func, ast.Attribute) and node.func.attr == "import_module":
                dynamic_name = node.args[0]
            if isinstance(dynamic_name, ast.Constant) and isinstance(dynamic_name.value, str):
                results.append((dynamic_name.value.split(".", 1)[0], node.lineno))

    return results


def main() -> int:
    paths = toolkit_sources()
    local_names = local_module_names(paths)

    collected = {
        line.strip()
        for line in COLLECT_MANIFEST.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    requirement_files = [RUNTIME_MANIFEST, *TOOLKITS.rglob("requirements*.txt")]
    distributions = set()
    for requirement_file in requirement_files:
        distributions.update(read_requirement_names(requirement_file))

    missing: dict[tuple[str, str], list[str]] = {}
    for path in paths:
        for module, line in imported_roots(path):
            if (
                module in local_names
                or module in RUNTIME_OPTIONAL_FALLBACKS
                or module in HOST_PROVIDED_IMPORTS
            ):
                continue
            distribution = IMPORT_TO_DISTRIBUTION.get(module, module)
            if module not in collected or normalized(distribution) not in distributions:
                key = (module, distribution)
                missing.setdefault(key, []).append(f"{path.relative_to(ROOT)}:{line}")

    if missing:
        print("Unbundled third-party toolkit imports were found:")
        for (module, distribution), locations in sorted(missing.items()):
            print(f"  {module} (distribution: {distribution})")
            for location in locations[:8]:
                print(f"    - {location}")
        print()
        print("Add each package to packaging/runtime-requirements.txt and its")
        print("import name to packaging/pyinstaller-collect.txt.")
        return 1

    print(
        f"Toolkit dependency audit passed: {len(paths)} runtime Python files "
        f"checked; declared third-party packages are present in both manifests."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
