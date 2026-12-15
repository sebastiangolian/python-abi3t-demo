# python-abi3t-demo

A small, self-contained example of a native C extension targeting CPython's `abi3t` Stable ABI (PEP 803), using the PEP 793 module export hook.

## Requirements

- CPython 3.15 or newer (GIL-enabled or free-threaded build)
- A C compiler
- `pip`, `setuptools`, and `wheel`

## Build and install

```bash
python -m pip install --upgrade pip setuptools wheel
python setup.py build_ext --inplace
```

The build defines `Py_TARGET_ABI3T=0x30f0000` and `Py_LIMITED_API=0x030f0000`, selecting the CPython 3.15 Limited API for `abi3t`. On Unix-like systems the extension uses the `.abi3t.so` suffix; Windows uses the normal `.pyd` suffix.

## Use

```python
from abi3t_demo import add

assert add(20, 22) == 42
```

`add(left, right)` accepts two Python integers representable as signed C `long long` values. It raises `TypeError` for invalid arguments and `OverflowError` when the mathematical sum is outside that range.

## Test

```bash
python -m pip install pytest
python -m pytest -q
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
