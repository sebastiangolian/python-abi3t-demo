# python-abi3t-demo

A small, self-contained example of a native C extension targeting CPython's `abi3t` Stable ABI (PEP 803), using the PEP 793 module export hook. It demonstrates a combined `abi3.abi3t` wheel for GIL-enabled and free-threaded CPython 3.15+.

## Build requirements

- **Build interpreter:** free-threaded CPython 3.15 or newer (the `python3.15t` executable for the baseline build).
- A C compiler supported by that Python installation.
- `pip` and the `build` frontend.
- **Build backend:** `setuptools.build_meta`, with **setuptools 84.2.0 or newer**. The minimum is declared in `pyproject.toml` and is installed automatically in the isolated PEP 517 build environment.

### Why the build interpreter must be free-threaded

The extension opts into the `abi3t` Stable ABI using `Py_TARGET_ABI3T` and `Py_LIMITED_API`. Setuptools determines the `abi3t` part of the wheel ABI tag from the interpreter used for the build. Therefore, build with a free-threaded CPython interpreter (`Py_GIL_DISABLED=1`); an ordinary GIL-enabled interpreter does not provide the build configuration needed to emit the combined `abi3.abi3t` tag.

## Build a wheel

From the repository root, run this command with `python3.15t` available:

```bash
python3.15t -m pip install build && python3.15t -m build --wheel
```

The command builds through the PEP 517 backend in an isolated environment. The resulting wheel is written to `dist/`. For CPython 3.15t, its filename has this form:

```text
python_abi3t_demo-0.1.0-cp315-abi3.abi3t-<platform>.whl
```

Here, `<platform>` is the platform tag produced for the build machine (for example, a Linux architecture/platform tag); it is not the universal `any` tag. The filename's `cp315-abi3.abi3t` tags must agree with the `Tag:` entries in the wheel's internal `.dist-info/WHEEL` metadata. The repository's `scripts/verify_wheel.py` checks the filename, platform tag, metadata tags, and presence of the `.abi3t.so` extension.

Setuptools generates the wheel filename and metadata during the build. Do not rename the wheel or edit its metadata after building.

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

GitHub Actions builds the wheel on free-threaded CPython 3.15t, verifies its ABI/platform tags and internal metadata, installs it, and runs the test suite.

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
