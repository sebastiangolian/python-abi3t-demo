from __future__ import annotations

from setuptools import Extension, setup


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
    options={"bdist_wheel": {"py_limited_api": "cp315"}},
)
