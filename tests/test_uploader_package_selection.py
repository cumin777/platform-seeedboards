"""Regression coverage for platform-wide uploader package selection."""

import pathlib
import sys

import pytest

pytest.importorskip("platformio")

REPO = pathlib.Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.append(str(REPO))

from platformio.platform.factory import PlatformFactory  # noqa: E402


def test_upload_target_keeps_only_selected_family_uploader_required():
    """Core enables every typed uploader for upload targets, so the
    platform must retain only the uploader selected by this board's family.
    Example builds do not run upload targets in CI, so they cannot cover
    package installation selection.
    """
    platform = PlatformFactory.new(str(REPO))
    platform.configure_default_packages(
        {"board": "seeed-xiao-mg24", "pioframework": ["arduino"]},
        ["upload"],
    )

    required_uploaders = {
        name for name, options in platform.packages.items()
        if options.get("type") == "uploader" and not options.get("optional", True)
    }

    assert required_uploaders == {"tool-openocd"}
