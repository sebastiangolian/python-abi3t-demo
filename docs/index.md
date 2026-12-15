---
layout: default
title: python-abi3t-demo
---

# python-abi3t-demo

This page documents a minimal C extension targeting CPython's `abi3t` Stable ABI.

## What the example demonstrates

- `Py_TARGET_ABI3T=0x30f0000` selects the CPython 3.15 Limited API for `abi3t`.
- `PyModExport__native` and a static `PySlot` array use the PEP 793 module export mechanism.
- `PyObject` remains opaque: the C implementation uses only public API functions.
- `Py_MOD_GIL_NOT_USED` is declared because the extension has no mutable global state and each call uses only local variables.

See the [project README](../README.md) for build and test instructions.

## References

- [PEP 803 – Stable ABI for Free-Threaded Builds](https://peps.python.org/pep-0803/)
- [PEP 793 – Module export hooks](https://peps.python.org/pep-0793/)
- [CPython 3.15 abi3t migration guide](https://docs.python.org/3.15/howto/abi3t-migration.html)
