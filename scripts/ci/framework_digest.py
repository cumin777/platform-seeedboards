#!/usr/bin/env python3
"""List the installed files of a PlatformIO package with their digests.

The Zephyr CI job runs this before and after building the examples and
expects identical output, including the framework's built-in boards.
Exclude west modules, workspace metadata, the workspace lock and caches.

Usage:
    python scripts/ci/framework_digest.py <package dir> > before.txt
    python scripts/ci/framework_digest.py <package dir> | diff before.txt -
"""

from __future__ import annotations

import hashlib
import os
import sys

NOT_INSTALLED = ("_pio", ".west", ".cache")


def installed_files(package_dir: str):
    """Yield (path, relative path with forward slashes) for each installed file."""
    for dirpath, dirnames, filenames in os.walk(package_dir):
        prefix = os.path.relpath(dirpath, package_dir).replace(os.sep, "/")
        top_level = prefix == "."
        prefix = "" if top_level else prefix + "/"
        dirnames[:] = sorted(
            name
            for name in dirnames
            if name != "__pycache__" and (not top_level or name not in NOT_INSTALLED)
        )
        for name in sorted(filenames):
            if prefix + name == ".seeed/zephyr.lock":
                continue
            yield os.path.join(dirpath, name), prefix + name


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    for path, relative in installed_files(argv[1]):
        with open(path, "rb") as fp:
            digest = hashlib.sha256()
            for chunk in iter(lambda: fp.read(1 << 16), b""):
                digest.update(chunk)
        print(f"{digest.hexdigest()}  {relative}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
