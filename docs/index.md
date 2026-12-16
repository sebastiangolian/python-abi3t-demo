---
layout: default
title: python-abi3t-demo
---

# A practical guide to CPython's `abi3t`

This repository is a small, runnable C-extension example for the CPython `abi3t`
Stable ABI. It demonstrates how one extension wheel can support both conventional
GIL-enabled CPython and free-threaded CPython, rather than publishing a separate
binary for each interpreter build.

The guide is intentionally static: it is ordinary Markdown rendered by Jekyll on
GitHub Pages. The code and build configuration in this repository are the source
of truth; links below point to those files so you can compare the explanation with
the implementation.


## One-command end-to-end validation

From the repository root, with CPython 3.15 and free-threaded CPython 3.15t
available (or configured through the `ABI3T_BUILD_PYTHON`,
`ABI3T_GIL_PYTHON`, and `ABI3T_FREE_THREADED_PYTHON` environment variables),
run the same complete validation used by the local workflow:

<!-- abi3t-validation-command:start -->
```bash
python scripts/validate.py
```
<!-- abi3t-validation-command:end -->

This entry point compiles the Python sources, builds exactly one wheel with
CPython 3.15t, runs the wheel-tag verifier, and installs that exact wheel into
separate CPython 3.15 and 3.15t virtual environments. Both environments run
the API tests; the free-threaded run also verifies that importing the module
does not enable the GIL. The command is checked against this page and the
README by `scripts/check_validation_docs.py`.

## API and ABI: two different contracts

An **API** (Application Programming Interface) describes how source code uses a
library: available functions, types, constants, and their documented behavior.
For a Python extension, the Python C API is the set of declarations and functions
provided by headers such as `Python.h`.

An **ABI** (Application Binary Interface) describes the binary-level contract
between compiled code and the runtime: calling conventions, data layouts, symbol
availability, and other details that must agree for a compiled extension to load
and run.

This distinction matters for native extensions:

- Source code can use a documented API and still produce a binary tied to one
  particular CPython version or build configuration.
- The Limited API restricts the C API surface available to an extension so that
  CPython can provide a stable binary compatibility promise.
- A wheel's compatibility tags describe which Python implementations, versions,
  ABIs, and platforms may install that binary. They are not a substitute for
  writing the extension against the appropriate API contract.

## Why `abi3t`?

Free-threaded CPython builds can run without the Global Interpreter Lock (GIL).
That changes assumptions that traditional extension modules may have made about
object internals, shared state, and synchronization.

Historically, an extension author commonly had to choose between:

- building against the Stable ABI used for regular GIL-enabled CPython; or
- producing free-threaded, interpreter-version-specific wheels and maintaining
  those binaries separately.

The `abi3t` Stable ABI is intended to make a single compatible extension binary
possible across GIL-enabled and free-threaded CPython builds, when the extension
uses the required stable API and correctly supports free-threaded execution.
It does not automatically make arbitrary existing extensions thread-safe or
binary-compatible. The source must follow the ABI restrictions and declare its
GIL behavior accurately.

## Compatibility at a glance

| Extension / wheel approach | GIL-enabled CPython | Free-threaded CPython | Compatibility model |
| --- | --- | --- | --- |
| Version-specific regular wheel (for example, `cp315-cp315`) | Matching regular build | No | Tied to a specific CPython version and regular ABI |
| Version-specific free-threaded wheel (for example, `cp315-cp315t`) | No | Matching free-threaded build | Tied to a specific CPython version and free-threaded ABI |
| Traditional `abi3` wheel | Stable-ABI-compatible regular builds | Not the `abi3t` cross-build promise | Stable ABI for the conventional GIL-enabled build |
| `abi3.abi3t` wheel | Yes, when its Python and platform tags match | Yes, when its Python and platform tags match | Combined Stable ABI compatibility for both build variants |

The example built on CPython 3.15t is expected to have a filename shaped like:

```text
python_abi3t_demo-0.1.0-cp315-abi3.abi3t-<platform>.whl
```

The `cp315` Python tag identifies the minimum CPython version targeted by this
example. The combined ABI tag `abi3.abi3t` communicates the Stable ABI
compatibility. The final platform tag is specific to the machine used to build
the wheel; this is not a universal `py3-none-any` wheel.

A wheel is installable only when all of its tags are compatible with the target
interpreter and platform. In particular, `abi3t` is not a promise that the same
binary works on older CPython versions than the version selected by the build.

## How to read this repository

The most relevant files are:

- [`src/native.c`](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/src/native.c) — the native implementation and module export.
- [`abi3t_demo/__init__.py`](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/abi3t_demo/__init__.py) — the small public Python API.
- [`setup.py`](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/setup.py) — extension and Limited API build configuration.
- [`pyproject.toml`](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/pyproject.toml) — PEP 517 build-system requirements and project metadata.
- [`tests/test_api.py`](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/tests/test_api.py) — API behavior and error handling tests.
- [`scripts/verify_wheel.py`](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/scripts/verify_wheel.py) — wheel filename, platform, and internal metadata validation.
- [`README.md`](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/README.md) — copy-pasteable local build and test commands, plus the CI artifact verification flow.

The extension exports a native `add(left, right)` function. It accepts values
that can be parsed as signed C `long long` integers, checks addition overflow
before performing the operation, and returns a Python integer. The deliberately
small API keeps the example focused on ABI and packaging mechanics.

## Inside the native implementation

The complete implementation is in [`src/native.c`](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/src/native.c). It is
intentionally small, but each part demonstrates an important constraint of a
Stable-ABI extension.

### Opaque Python objects and public API calls

The source includes `Python.h` and uses `PyObject *` only as an opaque handle.
It does not dereference a Python object, access CPython structure fields, or
depend on private object layouts. Instead, it uses public C API functions:

- `PyArg_ParseTuple` parses the two positional arguments using the `LL`
  format, storing them in C `long long` variables.
- `PyErr_SetString` reports an overflow using `PyExc_OverflowError`.
- `PyLong_FromLongLong` creates the Python integer result.

This is important because object layout and implementation details are not a
portable extension interface. Staying within the supported Limited API is part
of producing a binary that can rely on the Stable ABI.

### The native function and overflow handling

`native_add` has the conventional C-extension method signature: it receives
the module (or method receiver) and the argument tuple, and returns a new
`PyObject *`. The receiver is unused, so the implementation explicitly casts
it to `void` to avoid an unused-parameter warning.

Before evaluating `left + right`, the function checks whether the result would
exceed `LLONG_MAX` or fall below `LLONG_MIN`. Checking first matters: signed
integer overflow in C is undefined behavior, so calculating the sum and then
checking it would be too late. On overflow the function sets a Python exception
and returns `NULL`, the C API convention for a failed call. Otherwise it
converts the sum to a Python integer.

The `native_methods` table registers this function under the Python-visible
name `add`. Its final all-zero entry is the sentinel that terminates the
method table.

### PEP 793: exporting the module with `PyModExport__native`

Traditional extension modules commonly expose a `PyInit_<name>` initialization
function that constructs and returns a module. This example instead follows the
PEP 793 module-export mechanism: it exposes a function named
`PyModExport__native` that returns a static array of module slots.

The `PyMODEXPORT_FUNC` declaration applies the export convention expected by
the CPython build. The function itself does not allocate or initialize a module;
it simply returns `native_slots`. The static slot array describes the module
declaratively, and its lifetime covers the module loader's use of that data.

This is why the implementation comment says that PEP 793 replaces the
`PyInit_*` entry point with a static-data export hook. The hook name corresponds
to the final component of the extension module name, `_native`, in
`abi3t_demo._native`.

### `PyABIInfo_VAR` and the ABI descriptor

`PyABIInfo_VAR(abi_info)` declares the ABI information object required by the
PEP 793 export. The first entry in the slot array is
`PySlot_STATIC_DATA(Py_mod_abi, &abi_info)`, which associates that descriptor
with the module's `Py_mod_abi` slot.

The descriptor is not an application-level feature. It is part of the module
export contract: it allows the runtime to identify the ABI the extension is
claiming to target. Keeping it in the module's static export data avoids
constructing the module through a version-specific initialization routine.

### The module slot array

Each entry in `native_slots` supplies one piece of module metadata or behavior:

| Slot | Value | Purpose |
| --- | --- | --- |
| `Py_mod_abi` | `&abi_info` | Supplies the ABI descriptor. |
| `Py_mod_name` | `"_native"` | Declares the module's short name. |
| `Py_mod_doc` | A static string | Provides the module docstring. |
| `Py_mod_methods` | `native_methods` | Registers the C method table. |
| `Py_mod_gil` | `Py_MOD_GIL_NOT_USED` | Declares that the module does not require the GIL. |
| `PySlot_END` | Terminator | Marks the end of the slot array. |

The `PySlot_STATIC_DATA` entries describe static data such as the ABI
descriptor, name, documentation, and method table. The GIL declaration uses
`PySlot_DATA` because it supplies the slot's value directly. The array is
static and immutable after definition, matching the export hook's static-data
design.

### Why `Py_MOD_GIL_NOT_USED` is justified here

The module explicitly declares `Py_MOD_GIL_NOT_USED`. This is a promise that
the extension can be used without the GIL; it is not an instruction to CPython
to make the implementation thread-safe.

For this example, the declaration is supported by the implementation:

- there is no mutable process-global native state;
- each invocation keeps its operands in local variables;
- the method uses Python's public C API rather than inspecting internal object
  representations; and
- the function does not share or mutate extension-owned native data between
  calls.

If an extension adds shared mutable state, caches, background threads, or
references to native resources, this analysis must be revisited. Such state
may require locks or another synchronization strategy. A module must never
declare `Py_MOD_GIL_NOT_USED` merely to obtain a desired wheel tag.

## Build configuration and wheel tags

The extension build is configured in [`setup.py`](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/setup.py), while
[`pyproject.toml`](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/pyproject.toml) selects `setuptools.build_meta` and
requires setuptools 84.2.0 or newer.

The `Extension` definition contains four important settings:

| Setting | Value in this project | Meaning |
| --- | --- | --- |
| `sources` | `["src/native.c"]` | Compiles the native implementation. |
| `Py_TARGET_ABI3T` | `0x30f0000` | Selects the CPython 3.15 `abi3t` target API. |
| `Py_LIMITED_API` | `0x030f0000` | Enables the corresponding CPython 3.15 Limited API declarations. |
| `py_limited_api` | `True` | Tells setuptools to build the extension using the Limited API mode. |

The `bdist_wheel` option sets `py_limited_api` to `cp315`. This sets the
minimum CPython version encoded in the wheel's Python tag. The build is
intentionally performed with a free-threaded CPython 3.15 interpreter, as
described in the [README](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/README.md), so the produced artifact carries the
combined Stable ABI tag.

### Reading `cp315-abi3.abi3t`

The relevant portion of the wheel filename is:

```text
cp315-abi3.abi3t
```

It contains two separate wheel-tag fields:

- `cp315` is the Python/implementation tag: this wheel targets CPython 3.15
  and later versions covered by the relevant ABI compatibility.
- `abi3.abi3t` is the ABI tag field. It advertises compatibility with both the
  conventional `abi3` Stable ABI and the free-threaded `abi3t` Stable ABI.

The tag does not mean “any Python 3” and does not remove platform constraints.
The platform field follows it in the full wheel filename, and must also match
the target system. Nor does a tag alone prove that the extension is safe:
the source must use the promised API and meet the free-threading requirements.

The repository's [wheel verifier](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/scripts/verify_wheel.py) checks that the
filename contains the expected `cp315` and `abi3.abi3t` tags, that the
platform tag matches the build host, and that the internal `WHEEL` metadata
agrees with the filename. It also checks that the built wheel contains the
native extension.

## The free-threading requirement is more than a wheel tag

A module must be safe to run in a free-threaded interpreter before it can
truthfully advertise that it does not require the GIL. This example has no
mutable process-global state; each call stores its operands in local variables
and uses public Python C API functions. Its module slots therefore declare
`Py_MOD_GIL_NOT_USED`.

That declaration is a statement about the implementation, not a switch that
makes unsafe code safe. An extension that accesses shared mutable state must
provide suitable synchronization or otherwise follow the applicable CPython
thread-safety requirements. Do not copy the declaration into another extension
without reviewing its complete implementation.

## Reproducible local build and test

### Prerequisites

Run the following commands from the repository root on a POSIX-like shell
(Linux or macOS). You need:

- a **free-threaded CPython 3.15 or newer** installation, available as
  `python3.15t` for the baseline example;
- a C compiler and the platform's native build tools;
- network access the first time, so pip can install the build and test tools.

Check that the selected interpreter really is free-threaded:

```bash
python3.15t -c "import sys, sysconfig; print(sys.version); print('Py_GIL_DISABLED =', sysconfig.get_config_var('Py_GIL_DISABLED'))"
```

For this build, `Py_GIL_DISABLED` should report `1`. A regular GIL-enabled
CPython 3.15 interpreter is not a substitute: setuptools determines the
`abi3t` portion of the wheel tag from the interpreter used for the build.

### Install build dependencies and build the wheel

The project uses the PEP 517 backend `setuptools.build_meta`. Its
[`pyproject.toml`](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/pyproject.toml) requires `setuptools>=84.2.0`; pip
creates an isolated build environment and resolves that requirement
automatically. Install the `build` frontend into the free-threaded interpreter,
then build:

```bash
python3.15t -m pip install --upgrade pip build
python3.15t -m build --wheel
```

The wheel is written to `dist/`. Its name should have this shape:

```text
python_abi3t_demo-0.1.0-cp315-abi3.abi3t-<platform>.whl
```

Do not rename the wheel or edit its metadata: the filename and the internal
`*.dist-info/WHEEL` tags must agree.

### Verify the wheel

Run the repository's verifier with the same free-threaded interpreter used to
build the wheel:

```bash
python3.15t scripts/verify_wheel.py
```

The script expects exactly one wheel in `dist/`. It checks the `cp315` Python
tag, the combined `abi3.abi3t` ABI tag, the host platform tag, matching tags
inside the wheel's `WHEEL` metadata, and the presence of the compiled
`.abi3t` extension. A successful run prints the verified wheel filename.
If there are old wheels in `dist/`, remove them before rebuilding so the
script has exactly one candidate.

### Install the wheel and run the API tests

Use a virtual environment so the test exercises the installed wheel rather
than an extension left in the source tree. The following commands create an
environment, install the locally built wheel and pytest, then run the test
file from outside the checkout:

```bash
python3.15t -m venv .venv-abi3t
. .venv-abi3t/bin/activate
python -m pip install --upgrade pip
python -m pip install pytest dist/*.whl
cd /tmp
python -m pytest -q "$OLDPWD/tests/test_api.py"
```

On macOS, the virtual-environment activation command is the same. On Windows,
use the matching `Scripts\\activate` activation path and the appropriate
wheel-compatible CPython build. Running pytest from outside the repository
prevents the checkout's source package from shadowing the installed package.

The tests cover successful addition, invalid arguments, and values or results
outside the signed C `long long` range. The public API is available as:

```python
from abi3t_demo import add

assert add(20, 22) == 42
```

### Troubleshooting

**`python3.15t` is not found**

Install a CPython 3.15+ free-threaded build for your operating system, then
ensure its executable is on `PATH`. The executable name may differ by
distribution; use its actual path consistently in place of `python3.15t`.
Do not silently substitute regular `python3.15`: it will not produce the
intended `abi3.abi3t` wheel. Confirm the build with the `Py_GIL_DISABLED`
check above.

**No C compiler or compiler toolchain is available**

Install the compiler toolchain supported by your CPython distribution and
platform, then open a new shell if the installer changed `PATH`. Typical
requirements are a C compiler and linker plus platform build tools (for
example, GCC or Clang on Unix-like systems, or the Visual C++ build tools on
Windows). If Python itself was installed without the development headers or
build configuration needed for extension compilation, install a suitable
development-enabled CPython distribution. The build error normally identifies
the missing compiler or header.

**The build reports an unsupported or too-old setuptools version**

The project requires setuptools 84.2.0 or newer. Check the version in the
interpreter used for the build:

```bash
python3.15t -m pip show setuptools
```

Upgrade the build frontend and retry:

```bash
python3.15t -m pip install --upgrade pip build "setuptools>=84.2.0"
python3.15t -m build --wheel
```

The PEP 517 isolated environment should install the version declared by
`pyproject.toml`; if an older version is still selected, check whether pip is
using a custom package index or build constraints that pin setuptools below
84.2.0. Correct that constraint rather than weakening the project's minimum.

**The verifier reports multiple or no wheels**

The verifier intentionally requires exactly one `.whl` in `dist/`. Remove
stale build artifacts and run the build again:

```bash
rm -rf build dist
python3.15t -m build --wheel
python3.15t scripts/verify_wheel.py
```

**The wheel tag or platform check fails**

Build with the free-threaded interpreter and do not rename the artifact. The
verifier compares the wheel's platform tag with the current host and checks
that filename tags match the internal `WHEEL` metadata. Build and verify on
the same machine/environment; a wheel for another platform is not expected to
pass the host-platform check.

### CI cross-interpreter verification

The repository's [`CI` workflow](https://github.com/sebastiangolian/python-abi3t-demo/blob/main/.github/workflows/ci.yml) deliberately
builds the extension **once** and reuses that exact wheel in both interpreter
jobs. This avoids a misleading test in which each interpreter receives a
different binary.

The expected wheel tag is **`cp315-abi3.abi3t`**, followed by the
platform-specific tag (for example,
`python_abi3t_demo-0.1.0-cp315-abi3.abi3t-<platform>.whl`). The CI workflow
contains these four jobs, and all are required for a successful workflow:

- `build-wheel` — builds and verifies the single wheel on free-threaded
  CPython 3.15t, then uploads it with its SHA-256 manifest as `abi3t-wheel`.
- `test-cpython-315` — tests that exact downloaded wheel on GIL-enabled
  CPython 3.15.
- `test-cpython-315t` — tests the same downloaded wheel on free-threaded
  CPython 3.15t and verifies that importing the extension does not enable
  the GIL.
- `build-docs` — builds the Pages site with Jekyll and checks the generated
  `_site/index.html`.

The two interpreter-test jobs depend on `build-wheel`; they verify the
artifact checksum and install with `--only-binary=:all: --no-deps`, so they
cannot silently rebuild the extension. A failure in either interpreter test
or in `build-docs` fails the CI workflow.

#### 1. Build one wheel on free-threaded CPython 3.15t

The `build-wheel` job uses `actions/setup-python` to select `3.15t`. Before
building, it checks that the interpreter is CPython 3.15 or newer and that
`sysconfig.get_config_var("Py_GIL_DISABLED")` is `1`. It then installs the
`build` frontend, runs `python -m build --wheel`, requires exactly one wheel
in `dist/`, and executes `scripts/verify_wheel.py`.

This validates that the artifact was produced in the intended free-threaded
build environment and that its filename, platform and internal `WHEEL`
metadata advertise the expected `cp315-abi3.abi3t` compatibility.

#### 2. Record and publish the artifact checksum

After verification, CI creates a SHA-256 manifest:

```bash
sha256sum dist/*.whl > dist/abi3t-wheel.sha256
```

The workflow uploads both the wheel and `abi3t-wheel.sha256` as one Actions
artifact named `abi3t-wheel`. The checksum binds the later test jobs to the
exact bytes produced by the build job; it is not merely a check that a wheel
with the same filename exists.

#### 3. Download and install that same wheel twice

Two independent jobs depend on `build-wheel`:

- `test-cpython-315` selects regular, GIL-enabled CPython 3.15.
- `test-cpython-315t` selects free-threaded CPython 3.15t.

Each downloads the `abi3t-wheel` artifact, creates a clean virtual
environment, installs pytest, and runs `sha256sum --check` against the
downloaded manifest. Each job requires exactly one downloaded wheel and
installs it with `pip install --only-binary=:all: --no-deps`. Thus pip cannot
silently build a replacement from source or resolve project dependencies
instead of testing the uploaded binary.

Both jobs run from the runner's temporary directory, not the repository
checkout. Before running `tests/test_api.py`, they import both
`abi3t_demo` and `abi3t_demo._native` and verify that their module paths are
inside the active environment's `purelib` or `platlib`, outside the checkout,
and that Python is actually running inside the virtual environment. This
guards against accidentally testing source files from the checkout.

#### 4. Prove that importing the extension does not enable the GIL

The free-threaded job obtains `sys._is_gil_enabled` and fails if that runtime
check is unavailable. It then checks the GIL state:

1. **Before import:** the GIL must already be disabled.
2. **After importing `abi3t_demo` and `abi3t_demo._native`:** the GIL must
   still be disabled.

If importing the extension enables the GIL, the job exits with an error.
Only after these checks does it run the API test suite. This is a runtime
regression check for the module's `Py_MOD_GIL_NOT_USED` declaration and
implementation; it complements, but does not replace, code review for
thread-safety.

The result is a meaningful cross-interpreter test: both jobs verify the same
SHA-256-identified wheel, install it without rebuilding, check that imports
come from the installed artifact, and run the same API tests. The free-threaded
job additionally proves that importing the extension leaves the GIL disabled.
The uploaded `abi3t-wheel` artifact remains available on the Actions run for
inspection.

## Further reading

- [PEP 803 — Stable ABI for Free-Threaded Builds](https://peps.python.org/pep-0803/)
- [PEP 793 — Module export hooks](https://peps.python.org/pep-0793/)
- [CPython 3.15 abi3t migration guide](https://docs.python.org/3.15/howto/abi3t-migration.html)
