from __future__ import annotations

import sys
from setuptools import Extension, setup
from setuptools.command.build_ext import build_ext


class Abi3tBuildExt(build_ext):
    """Use CPython's abi3t extension suffix on Unix-like platforms."""

    def get_ext_filename(self, fullname: str) -> str:
        filename = super().get_ext_filename(fullname)
        if sys.platform != "win32":
            # CPython 3.15 recognizes .abi3t.so on both GIL and free-threaded builds.
            filename = filename.replace(".abi3.so", ".abi3t.so")
        return filename


setup(
    packages=["abi3t_demo"],
    ext_modules=[
        Extension(
            "abi3t_demo._native",
            sources=["src/native.c"],
            define_macros=[("Py_TARGET_ABI3T", "0x30f0000"), ("Py_LIMITED_API", "0x030f0000")],
            py_limited_api=True,
        )
    ],
    cmdclass={"build_ext": Abi3tBuildExt},
)
