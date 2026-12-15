from __future__ import annotations

import itertools
import sysconfig
import zipfile
from email.parser import Parser
from pathlib import Path


def main() -> None:
    wheels = list(Path("dist").glob("*.whl"))
    if len(wheels) != 1:
        raise SystemExit(f"Expected exactly one wheel, found: {wheels}")
    wheel = wheels[0]
    parts = wheel.name[:-4].rsplit("-", 3)
    if len(parts) != 4:
        raise SystemExit(f"Invalid wheel filename: {wheel.name}")
    py_tag, abi_tag, platform_tag = parts[1:]
    if py_tag != "cp315" or abi_tag != "abi3.abi3t":
        raise SystemExit(f"Expected cp315-abi3.abi3t, got {py_tag}-{abi_tag}")

    host = sysconfig.get_platform().replace("-", "_").replace(".", "_")
    platforms = platform_tag.split(".")
    if "any" in platforms or host not in platforms:
        raise SystemExit(f"Platform {platform_tag!r} does not include runner platform {host!r}")

    with zipfile.ZipFile(wheel) as archive:
        metadata_paths = [p for p in archive.namelist() if p.endswith(".dist-info/WHEEL")]
        if len(metadata_paths) != 1:
            raise SystemExit(f"Expected one WHEEL metadata file, found: {metadata_paths}")
        metadata = Parser().parsestr(archive.read(metadata_paths[0]).decode("utf-8"))
        actual = set(metadata.get_all("Tag", []))
        expected = {
            f"{py}-{abi}-{platform}"
            for py, abi, platform in itertools.product(
                py_tag.split("."), abi_tag.split("."), platforms
            )
        }
        if actual != expected:
            raise SystemExit(f"Filename tags {sorted(expected)} != WHEEL tags {sorted(actual)}")
        extensions = [
            p for p in archive.namelist()
            if p.endswith(".so") and ".abi3t-" in p
        ]
        if not extensions:
            raise SystemExit("Wheel does not contain an abi3t native extension")
    print(f"Verified {wheel.name}; filename tags match WHEEL metadata")


if __name__ == "__main__":
    main()
