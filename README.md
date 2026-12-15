# python-abi3t-demo

A small, self-contained example of a native C extension targeting CPython's `abi3t` Stable ABI (PEP 803), using the PEP 793 module export hook.

## Requirements

- Free-threaded CPython 3.15 or newer (`python3.15t`)
- A C compiler
- `pip` and `build`

## Build a wheel

Run this single command from the repository root with free-threaded CPython 3.15+ installed:

```bash
python3.15t -m pip install build && python3.15t -m build --wheel
```

The wheel is written to `dist/` and setuptools generates its filename and metadata directly. On CPython 3.15t the expected compatibility tag is `cp315-abi3.abi3t`; no post-build renaming or metadata editing is needed. The isolated build environment installs the backend version declared in `pyproject.toml`.

The extension build defines `Py_TARGET_ABI3T=0x30f0000` and `Py_LIMITED_API=0x030f0000`, with `py_limited_api=True`. The wheel configuration sets the Limited API Python tag to `cp315`; setuptools combines it with the `abi3t` ABI tag when building under free-threaded CPython.

## Use

After building, install the wheel from `dist/` and use the public API:

```python
from abi3t_demo import add

assert add(20, 22) == 42
```

`add(left, right)` accepts two Python integers representable as signed C `long long` values. It raises `TypeError` for invalid arguments and `OverflowError` when the mathematical sum is outside that range.

## Test

```bash
python3.15t -m pip install pytest
python3.15t -m pytest -q
```

GitHub Actions builds and tests on ordinary CPython 3.15 and free-threaded CPython 3.15t.

## Why this is abi3t-compatible

- **PEP 803:** the code never accesses `PyObject` or `PyVarObject` fields, assumes object sizes, or uses private CPython symbols.
- **PEP 793:** `PyModExport__native` returns a static `PySlot` array containing the ABI descriptor, module name, documentation, and methods. There is no `PyInit_*` initializer or `PyModuleDef` layout.
- **Free-threading:** the module has no mutable process-global state. Its only method uses call-local values and public Python C API operations, so it declares `Py_MOD_GIL_NOT_USED`.

This is a focused API demonstration, not a claim that arbitrary extensions can be made `abi3t`-compatible without source changes.

## GitHub Pages

The documentation source is in `docs/`. The `pages.yml` workflow builds and deploys it after documentation changes reach `main`. In repository settings, set Pages deployment source to **GitHub Actions**.

## References

- [PEP 803](https://peps.python.org/pep-0803/)
- [PEP 793](https://peps.python.org/pep-0793/)
- [CPython 3.15 abi3t migration guide](https://docs.python.org/3.15/howto/abi3t-migration.html)
