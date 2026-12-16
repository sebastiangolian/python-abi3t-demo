#!/usr/bin/env python3
"""Ensure user-facing validation instructions match the executable workflow."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL_COMMAND = "python scripts/validate.py"
DOCS = (ROOT / "README.md", ROOT / "docs/index.md")
REQUIRED_VALIDATOR_STEPS = (
    '"-m", "build", "--wheel"',
    '"scripts/verify_wheel.py"',
    '"--only-binary=:all:"',
    '"tests/test_api.py"',
)
REQUIRED_CI_MARKERS = (
    "  build-wheel:",
    "  test-cpython-315:",
    "  test-cpython-315t:",
    "  build-docs:",
    "scripts/check_validation_docs.py",
    "scripts/validate.py",
)
REQUIRED_COMPATIBILITY_MARKERS = (
    "cp315-abi3.abi3t",
    "build-wheel",
    "test-cpython-315",
    "test-cpython-315t",
    "build-docs",
)


def documented_command(content: str) -> str | None:
    start = "<!-- abi3t-validation-command:start -->"
    end = "<!-- abi3t-validation-command:end -->"
    if start not in content or end not in content:
        return None
    block = content.split(start, 1)[1].split(end, 1)[0]
    lines = [line.strip() for line in block.splitlines() if line.strip() and not line.startswith("```")]
    return lines[0] if len(lines) == 1 else None


def main() -> None:
    failures: list[str] = []
    for path in DOCS:
        command = documented_command(path.read_text(encoding="utf-8"))
        if command != CANONICAL_COMMAND:
            failures.append(f"{path.relative_to(ROOT)}: expected canonical command '{CANONICAL_COMMAND}', got {command!r}")

    validator = (ROOT / "scripts/validate.py").read_text(encoding="utf-8")
    for fragment in REQUIRED_VALIDATOR_STEPS:
        if fragment not in validator:
            failures.append(f"scripts/validate.py: missing required validation step {fragment}")

    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    for marker in REQUIRED_CI_MARKERS:
        if marker not in workflow:
            failures.append(f".github/workflows/ci.yml: missing required CI job or entry-point marker: {marker}")

    for path in DOCS:
        content = path.read_text(encoding="utf-8")
        for marker in REQUIRED_COMPATIBILITY_MARKERS:
            if marker not in content:
                failures.append(f"{path.relative_to(ROOT)}: missing documented compatibility marker: {marker}")

    if failures:
        raise SystemExit("\n".join(failures))
    print("README and Pages validation commands match the local validator and CI jobs.")


if __name__ == "__main__":
    main()
