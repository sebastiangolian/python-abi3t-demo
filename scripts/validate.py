#!/usr/bin/env python3
"""Build once and validate the same abi3t wheel across CPython variants."""

from __future__ import annotations

import argparse
import compileall
import hashlib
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


def run(command: list[str], *, cwd: Path = ROOT) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def interpreter_info(executable: str, *, require_free_threaded: bool = False) -> None:
    gil_check = (
        "assert sysconfig.get_config_var('Py_GIL_DISABLED') == 1"
        if require_free_threaded
        else "assert sysconfig.get_config_var('Py_GIL_DISABLED') in (0, None)"
    )
    probe = (
        "import sys, sysconfig; print(sys.version); "
        "assert sys.implementation.name == 'cpython'; "
        "assert sys.version_info >= (3, 15); " + gil_check
    )
    run([executable, "-c", probe])


def source_checks() -> None:
    for directory in ("abi3t_demo", "scripts", "tests"):
        if not compileall.compile_dir(ROOT / directory, quiet=1):
            raise SystemExit(f"Python source compilation failed: {directory}")


def build_wheel() -> Path:
    interpreter_info(BUILD_PYTHON, require_free_threaded=True)
    shutil.rmtree(DIST, ignore_errors=True)
    run([BUILD_PYTHON, "-m", "pip", "install", "--upgrade", "pip", "build"])
    run([BUILD_PYTHON, "-m", "build", "--wheel"])
    wheels = list(DIST.glob("*.whl"))
    if len(wheels) != 1:
        raise SystemExit(f"Expected exactly one wheel in dist/, found {len(wheels)}")
    wheel = wheels[0]
    run([BUILD_PYTHON, "scripts/verify_wheel.py"])
    checksum = hashlib.sha256(wheel.read_bytes()).hexdigest()
    (DIST / "abi3t-wheel.sha256").write_text(f"{checksum}  dist/{wheel.name}\n", encoding="utf-8")
    print(f"Built one verified wheel: {wheel.name}; SHA-256: {checksum}", flush=True)
    return wheel


def test_wheel(executable: str, wheel: Path, *, free_threaded: bool) -> None:
    interpreter_info(executable, require_free_threaded=free_threaded)
    with tempfile.TemporaryDirectory(prefix="abi3t-validation-") as temporary:
        temp = Path(temporary)
        venv = temp / "venv"
        run([executable, "-m", "venv", str(venv)])
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        run([str(python), "-m", "pip", "install", "--upgrade", "pip", "pytest"])
        run([str(python), "-m", "pip", "install", "--only-binary=:all:", "--no-deps", str(wheel)])
        probe = """
import sys, sysconfig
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--build-only", action="store_true", help="build and checksum one wheel")
    mode.add_argument("--test-wheel", type=Path, help="test an existing wheel without rebuilding it")
    parser.add_argument("--interpreter", choices=("gil", "free-threaded"), help="interpreter for --test-wheel")
    args = parser.parse_args()
    os.chdir(ROOT)

    if args.test_wheel:
        if not args.interpreter:
            parser.error("--test-wheel requires --interpreter")
        wheel = args.test_wheel.resolve()
        if not wheel.is_file() or wheel.suffix != ".whl":
            raise SystemExit(f"Wheel does not exist: {wheel}")
        test_wheel(
            GIL_PYTHON if args.interpreter == "gil" else FREE_THREADED_PYTHON,
            wheel,
            free_threaded=args.interpreter == "free-threaded",
        )
        return

    if args.interpreter:
        parser.error("--interpreter is only valid with --test-wheel")

    source_checks()
    wheel = build_wheel()
    if args.build_only:
        return

    test_wheel(GIL_PYTHON, wheel, free_threaded=False)
    test_wheel(FREE_THREADED_PYTHON, wheel, free_threaded=True)
    print(f"All abi3t validation checks passed. Tested wheel: {wheel.name}", flush=True)


if __name__ == "__main__":
    main()
