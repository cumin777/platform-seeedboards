"""Regression coverage for platform-wide uploader package selection."""

import pathlib
import sys
from types import SimpleNamespace

import pytest

pytest.importorskip("platformio")

REPO = pathlib.Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.append(str(REPO))

from families import ChipFamily  # noqa: E402
from platformio.package.manager.platform import PlatformPackageManager  # noqa: E402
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


@pytest.mark.parametrize("board,framework,protocol,targets,expected", [
    ("nrf54l15", "zephyr", None, ["upload"], {"tool-openocd"}),
    ("nrf54l15", "zephyr", None, [], set()),
    ("nrf54lm20b", "zephyr", None, ["upload"], set()),
    ("nrf54lm20b", "zephyr", "cmsis-dap", ["program"], {"tool-openocd"}),
    ("afruitnrf52-nrf52840", "arduino", "sam-ba", ["upload"],
     {"tool-bossac-nordicnrf52"}),
    ("afruitnrf52-nrf52840", "arduino", "sam-ba", [], set()),
])
def test_nordic_upload_dependencies(tmp_path, monkeypatch, board, framework,
                                    protocol, targets, expected):
    """Build-only CI cannot detect missing tools on a clean upload host."""
    monkeypatch.setenv("PLATFORMIO_CORE_DIR", str(tmp_path))
    revision = ChipFamily.get("nrf").upstream_version.rsplit("#", 1)[-1]
    (tmp_path / ".upstream-lock").write_text(revision, encoding="utf-8")
    monkeypatch.setattr(PlatformPackageManager, "get_package",
                        lambda self, spec: SimpleNamespace(path=str(tmp_path)))
    platform = PlatformFactory.new(str(REPO))
    options = {"board": "seeed-xiao-" + board, "framework": [framework],
               "pioframework": [framework]}
    if protocol:
        options["upload_protocol"] = protocol
    platform.configure_default_packages(options, targets)
    assert {
        name for name, pkg in platform.packages.items()
        if pkg.get("type") == "uploader" and not pkg.get("optional", True)
    } == expected
