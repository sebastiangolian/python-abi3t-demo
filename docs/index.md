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

- [`src/native.c`](../src/native.c) — the native implementation and module export.
- [`abi3t_demo/__init__.py`](../abi3t_demo/__init__.py) — the small public Python API.
- [`setup.py`](../setup.py) — extension and Limited API build configuration.
- [`pyproject.toml`](../pyproject.toml) — PEP 517 build-system requirements and project metadata.
- [`tests/test_api.py`](../tests/test_api.py) — API behavior and error handling tests.
- [`scripts/verify_wheel.py`](../scripts/verify_wheel.py) — wheel filename, platform, and internal metadata validation.
- [`README.md`](../README.md) — copy-pasteable local build and test commands, plus the CI artifact verification flow.

The extension exports a native `add(left, right)` function. It accepts values
that can be parsed as signed C `long long` integers, checks addition overflow
before performing the operation, and returns a Python integer. The deliberately
small API keeps the example focused on ABI and packaging mechanics.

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

## Build and test

Use the repository's [README build instructions](../README.md) for the exact
commands and prerequisites. In brief, the project requires a free-threaded
CPython 3.15+ build interpreter and setuptools 84.2.0 or newer. The CI workflow
builds one wheel on CPython 3.15t, verifies its tags, and tests that same wheel
on both CPython 3.15 (GIL-enabled) and CPython 3.15t (free-threaded).

The free-threaded CI job checks `sys._is_gil_enabled()` before and after
importing the extension. This helps verify that importing the module does not
silently enable the GIL. The two interpreter jobs also verify the downloaded
wheel's SHA-256 checksum, ensuring they test the same build artifact.

## Further reading

- [PEP 803 — Stable ABI for Free-Threaded Builds](https://peps.python.org/pep-0803/)
- [PEP 793 — Module export hooks](https://peps.python.org/pep-0793/)
- [CPython 3.15 abi3t migration guide](https://docs.python.org/3.15/howto/abi3t-migration.html)
