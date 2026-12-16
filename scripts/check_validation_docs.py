#!/usr/bin/env python3
"""Ensure user-facing validation instructions match the executable workflow."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL_COMMAND = "python scripts/validate.py"
DOCS = (ROOT / "README.md", ROOT / "docs/index.md")
REQUIRED_VALIDATION_STEPS = (
    '"-m", "build", "--wheel"',
    '"scripts/verify_wheel.py"',
    '"--only-binary=:all:"',
    '"tests/test_api.py"',
    '"test-cpython-315"',
    '"test-cpython-315t"',
)


def main() -> None:
    failures: list[str] = []
    for path in DOCS:
        content = path.read_text(encoding="utf-8")
        match = re.search(
            r"<!-- abi3t-validation-command:start -->\\s*"
            r"\`\`\`bash\\s*\\n([^\\n]+)\\n\`\`\`\\s*"
            r"<!-- abi3t-validation-command:end -->",
            content,
        )
        if not match:
            failures.append(f"{path.relative_to(ROOT)}: missing canonical validation command block")
        elif match.group(1).strip() != CANONICAL_COMMAND:
            failures.append(
                f"{path.relative_to(ROOT)}: expected '{CANONICAL_COMMAND}', got '{match.group(1).strip()}'"
            )

    validator = (ROOT / "scripts/validate.py").read_text(encoding="utf-8")
    for fragment in REQUIRED_VALIDATION_STEPS:
        if fragment not in validator:
            failures.append(f"scripts/validate.py: missing required workflow step {fragment}")

    if failures:
        raise SystemExit("\\n".join(failures))
    print("Documentation validation commands match scripts/validate.py")


if __name__ == "__main__":
    main()
