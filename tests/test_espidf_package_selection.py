"""ESP-IDF package selection that Arduino example builds cannot exercise."""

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


def test_espidf_only_needs_the_arduino_core_for_espota(tmp_path, monkeypatch):
    """A successful build alone cannot detect unnecessary Arduino downloads."""
    monkeypatch.setenv("PLATFORMIO_CORE_DIR", str(tmp_path))
    monkeypatch.setattr("platformio.proc.get_pythonexe_path", lambda: None)
    revision = ChipFamily.get("esp32").upstream_version.rsplit("#", 1)[-1]
    (tmp_path / ".upstream-lock").write_text(revision, encoding="utf-8")
    monkeypatch.setattr(PlatformPackageManager, "get_package",
                        lambda self, spec: SimpleNamespace(path=str(tmp_path)))

    for protocol, targets in (("esptool", []), ("espota", ["upload"])):
        platform = PlatformFactory.new(str(REPO))
        platform.configure_default_packages(
            {"board": "seeed-xiao-esp32-c5", "framework": ["espidf"],
             "pioframework": ["espidf"], "upload_protocol": protocol},
            targets,
        )
        packages = platform.packages
        core_required = not packages["framework-arduinoespressif32"]["optional"]
        assert core_required == (protocol == "espota")
        assert packages["framework-arduinoespressif32-libs"]["optional"]
