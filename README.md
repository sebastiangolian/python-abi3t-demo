# python-abi3t-demo

A small, self-contained example of a native C extension targeting CPython's `abi3t` Stable ABI (PEP 803), using the PEP 793 module export hook. It demonstrates a combined `abi3.abi3t` wheel for GIL-enabled and free-threaded CPython 3.15+.

## Documentation

- **[Read the published abi3t guide](https://sebastiangolian.github.io/python-abi3t-demo/)** — explanation, build walkthrough, CI verification, and troubleshooting.
- [Browse the documentation source](docs/index.md) in this repository.


## Complete local validation

The canonical end-to-end validation entry point is kept in sync with this README
and the [published guide](https://sebastiangolian.github.io/python-abi3t-demo/).
It checks Python sources, builds and inspects one wheel, then installs that same
wheel into isolated CPython 3.15 and 3.15t environments and runs the API tests.

<!-- abi3t-validation-command:start -->
```bash
python scripts/validate.py
```
<!-- abi3t-validation-command:end -->

The documentation command is checked automatically by
`scripts/check_validation_docs.py`; that check also guards the validator's
build, wheel-verification, binary-only installation, and cross-interpreter test
steps. The detailed commands below are useful for understanding individual
stages, while the command above is the recommended complete local check.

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
python3.15t -m venv .venv-abi3t-test
. .venv-abi3t-test/bin/activate
python -m pip install --upgrade pip pytest dist/*.whl
cd /tmp
python -m pytest -q "$OLDPWD/tests/test_api.py"
```

### CI: verify the same wheel on both CPython variants

The expected wheel tag is **`cp315-abi3.abi3t`** (followed by the
platform-specific tag). The `CI` workflow has four required jobs:

- `build-wheel` — builds exactly one wheel on free-threaded CPython 3.15t,
  verifies its filename and internal metadata, and publishes the wheel with
  its SHA-256 manifest as `abi3t-wheel`.
- `test-cpython-315` — installs that downloaded artifact on GIL-enabled
  CPython 3.15 and runs the API tests.
- `test-cpython-315t` — installs the same artifact on free-threaded CPython
  3.15t, checks that import leaves the GIL disabled, and runs the API tests.
- `build-docs` — builds the GitHub Pages site with Jekyll and verifies the
  generated `_site/index.html`.

The `test-cpython-315` and `test-cpython-315t` jobs depend on
`build-wheel`, download its `abi3t-wheel` artifact, and verify its SHA-256
checksum. Neither job rebuilds the extension. A failure in any of these jobs,
including the documentation build, fails the CI workflow.

The `CI` workflow verifies the built binary rather than rebuilding the extension separately for each interpreter:

1. `build-wheel` runs on free-threaded CPython 3.15t, builds exactly one wheel, and runs `scripts/verify_wheel.py` to validate its filename, platform tag, and internal `WHEEL` metadata.
2. The job calculates a SHA-256 checksum for that wheel and uploads both the `.whl` file and checksum as the `abi3t-wheel` workflow artifact.
3. `test-cpython-315` (GIL-enabled CPython 3.15) and `test-cpython-315t` (free-threaded CPython 3.15t) download that same artifact. Each job checks the wheel against the uploaded SHA-256 manifest before installation; a missing or modified wheel fails the job.
4. Each job creates an isolated virtual environment, installs only the downloaded wheel with `pip install --only-binary=:all: --no-deps <wheel>`, and runs `tests/test_api.py` from outside the repository. The import checks ensure both `abi3t_demo` and `abi3t_demo._native` resolve from the environment's installed package directories, not from the checkout.
5. The free-threaded job checks `sys._is_gil_enabled()` before importing the package and again after importing the native extension. It fails if the GIL is already enabled, the runtime check is unavailable, or importing the extension enables the GIL.

Because both test jobs download and verify the single wheel produced by `build-wheel`, passing results demonstrate that this exact `abi3.abi3t` binary installs and passes the same API tests on both interpreter variants. The `abi3t-wheel` artifact (wheel plus checksum) remains available in the GitHub Actions workflow run for inspection.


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
