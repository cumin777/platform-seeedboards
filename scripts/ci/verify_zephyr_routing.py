#!/usr/bin/env python3
"""Offline integrity gate for Zephyr board routing.

Fast, standalone, no package cache, no network, stdlib-only:

    python scripts/ci/verify_zephyr_routing.py

Checks:
  1. every board declaring the zephyr framework derives a valid Zephyr
     board name from build.zephyr.variant (first component, before any
     '/' and '@');
  2. each platform board has a board.yml in its family root, and boards
     supplied by the framework have no duplicate definition there.

Exit code 0 = all checks pass, 1 = any violation.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def load_zephyr_boards(boards_dir: Path) -> dict:
    """Read the board name, family and source from each Zephyr manifest."""
    result = {}
    if not boards_dir.is_dir():
        return result
    for path in sorted(boards_dir.glob("*.json")):
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue  # verify_board_manifests.py reports manifest corruption
        if "zephyr" not in (manifest.get("frameworks") or []):
            continue
        build = manifest.get("build") or {}
        variant = (build.get("zephyr") or {}).get("variant") or ""
        result[path.stem] = {
            "source": (build.get("zephyr") or {}).get("board_source", "platform"),
            "board_name": variant.split("/")[0].split("@")[0] if variant else "",
            "chip_family": build.get("chip_family"),
            "variant": variant,
        }
    return result


def verify_zephyr_routing(zephyr_boards: dict, zephyr_root: Path) -> list:
    """All checks. zephyr_root is the repo's zephyr/ directory."""
    errors = []

    for board_id, routing in sorted(zephyr_boards.items()):
        board_name = routing.get("board_name")
        if not board_name:
            errors.append(
                "board %r declares zephyr but has no usable "
                "build.zephyr.variant" % board_id
            )
            continue

        family = routing.get("chip_family")
        if not family:
            errors.append(
                "board %r declares zephyr but has no build.chip_family"
                % board_id
            )
            continue
        board_dir = zephyr_root / family / "boards" / "seeed" / board_name
        source = routing.get("source", "platform")
        if source == "framework":
            if board_dir.exists():
                errors.append(f"{board_id}: duplicate framework board in {board_dir}")
        elif source != "platform":
            errors.append(f"{board_id}: unknown build.zephyr.board_source {source!r}")
        elif not (board_dir / "board.yml").is_file():
            errors.append(f"{board_id}: missing {board_dir / 'board.yml'}")

    return errors


def main() -> int:
    root = repo_root()

    zephyr_boards = load_zephyr_boards(root / "boards")
    if not zephyr_boards:
        print("verify_zephyr_routing: no zephyr boards found", file=sys.stderr)
        return 1

    errors = verify_zephyr_routing(zephyr_boards, root / "zephyr")
    if errors:
        for error in errors:
            print("verify_zephyr_routing: %s" % error, file=sys.stderr)
        print(
            "verify_zephyr_routing: FAILED (%d error(s))" % len(errors),
            file=sys.stderr,
        )
        return 1
    print("verify_zephyr_routing: OK (%d zephyr boards)" % len(zephyr_boards))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
