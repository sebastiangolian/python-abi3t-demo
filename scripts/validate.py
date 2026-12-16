#!/usr/bin/env python3
"""Run the complete local abi3t demo validation using one built wheel."""

from __future__ import annotations

import compileall
import os
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
BUILD_PYTHON = os.environ.get("ABI3T_BUILD_PYTHON", "python3.15t")
GIL_PYTHON = os.environ.get("ABI3T_GIL_PYTHON", "python3.15")
FREE_THREADED_PYTHON = os.environ.get("ABI3T_FREE_THREADED_PYTHON", "python3.15t")


def run(command: list[str], *, cwd: Path = ROOT, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, env=env, check=True)


def interpreter_info(executable: str, *, require_free_threaded: bool = False) -> None:
    probe = (
        "import sys, sysconfig; "
        "print(sys.version); "
        "print('Py_GIL_DISABLED =', sysconfig.get_config_var('Py_GIL_DISABLED')); "
        "assert sys.implementation.name == 'cpython'; "
        + (
            "assert sys.version_info >= (3, 15); "
            "assert sysconfig.get_config_var('Py_GIL_DISABLED') == 1"
            if require_free_threaded
            else "assert sys.version_info >= (3, 15)"
        )
    )
    run([executable, "-c", probe])


def main() -> None:
    os.chdir(ROOT)
    print("== Python source checks ==", flush=True)
    if not compileall.compile_dir(ROOT / "abi3t_demo", quiet=1):
        raise SystemExit("Python package source compilation failed")
    if not compileall.compile_dir(ROOT / "scripts", quiet=1):
        raise SystemExit("Python script source compilation failed")
    if not compileall.compile_dir(ROOT / "tests", quiet=1):
        raise SystemExit("Python test source compilation failed")

    print("== Validate build interpreter ==", flush=True)
    interpreter_info(BUILD_PYTHON, require_free_threaded=True)

    print("== Build exactly one wheel ==", flush=True)
    shutil.rmtree(DIST, ignore_errors=True)
    run([BUILD_PYTHON, "-m", "pip", "install", "--upgrade", "pip", "build"])
    run([BUILD_PYTHON, "-m", "build", "--wheel"])
    wheels = list(DIST.glob("*.whl"))
    if len(wheels) != 1:
        raise SystemExit(f"Expected exactly one wheel in dist/, found {len(wheels)}")
    wheel = wheels[0]
    run([BUILD_PYTHON, "scripts/verify_wheel.py"])

    print("== Test the same wheel on both CPython variants ==", flush=True)
    for label, executable, free_threaded in (
        ("CPython 3.15 (GIL-enabled)", GIL_PYTHON, False),
        ("CPython 3.15t (free-threaded)", FREE_THREADED_PYTHON, True),
    ):
        print(f"== {label} ==", flush=True)
        interpreter_info(executable, require_free_threaded=free_threaded)
        with tempfile.TemporaryDirectory(prefix="abi3t-validation-") as temporary:
            temp = Path(temporary)
            venv = temp / "venv"
            run([executable, "-m", "venv", str(venv)])
            python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            run([str(python), "-m", "pip", "install", "--upgrade", "pip", "pytest"])
            run([str(python), "-m", "pip", "install", "--only-binary=:all:", "--no-deps", str(wheel)])
            probe = """
import sys
import sysconfig
from pathlib import Path
import abi3t_demo
from abi3t_demo import _native

paths = [Path(sysconfig.get_path(name)).resolve() for name in ("purelib", "platlib")]
for module in (abi3t_demo, _native):
    location = Path(module.__file__).resolve()
    assert any(location.is_relative_to(path) for path in paths), location
assert sys.prefix != sys.base_prefix
"""
            if free_threaded:
                probe = """
import sys
check = getattr(sys, "_is_gil_enabled", None)
assert check is not None, "sys._is_gil_enabled() is unavailable"
assert not check(), "GIL is enabled before importing the extension"
""" + probe + """
assert not check(), "Importing abi3t_demo/_native enabled the GIL"
"""
            run([str(python), "-c", probe], cwd=temp)
            run([str(python), "-m", "pytest", "-q", str(ROOT / "tests/test_api.py")], cwd=temp)

    print(f"All abi3t validation checks passed. Tested wheel: {wheel.name}", flush=True)


if __name__ == "__main__":
    main()
