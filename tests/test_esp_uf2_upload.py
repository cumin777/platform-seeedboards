"""Exercise the standalone upload CLI with fake UART/Win32 device boundaries.

Example builds cannot exercise host-side reset, volume selection or copy failures.
All uploader code and UF2 conversion run unchanged in child processes.
"""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
UPLOADER = ROOT / "builder/families/espressif/uf2_upload.py"
CONVERTER = ROOT / "builder/tools/uf2conv.py"


@pytest.fixture
def image(tmp_path):
    app = bytearray(1024)
    app[0] = 0xE9
    struct.pack_into("<H", app, 12, 0x20)
    struct.pack_into("<I", app, 32, 0xABCD5432)
    binary = tmp_path / "firmware.bin"
    binary.write_bytes(app)
    output = tmp_path / "firmware.uf2"
    subprocess.run([sys.executable, str(CONVERTER), "-b", "0", "--family-id", "0x3101F7C1",
                    "-o", str(output), "-i", str(binary)], check=True, capture_output=True)
    return output


def invoke(image, *args, env=None):
    return subprocess.run([sys.executable, str(UPLOADER), str(image), *args],
                          cwd=image.parent, env=env, capture_output=True, text=True, timeout=15)


def test_invalid_image_is_rejected_before_device_access(image, tmp_path, windows_host):
    # Accessing a port or accepting this corrupt family must fail the test.
    raw = bytearray(image.read_bytes())
    struct.pack_into("<I", raw, 28, 0x12345678)
    image.write_bytes(raw)
    result = invoke(image, "--port", "INVALID-PORT", env=windows_host)
    assert result.returncode == 1
    assert not (tmp_path / "events.jsonl").exists()


@pytest.fixture
def windows_host(tmp_path):
    if os.name == "nt":
        pytest.skip("The simulated drive uses a POSIX directory named as a Windows drive")
    # Only OS APIs and the external serial module are replaced.
    (tmp_path / "sitecustomize.py").write_text(r'''
import ctypes, json, os, platform, types
from pathlib import Path
platform.system = lambda: "Windows"
def event(value):
    with open("events.jsonl", "a") as f:
        f.write(json.dumps(value) + "\n")
class VolumeInfo:
    def __call__(self, root, name, *args):
        name.value = "XIAOS31BOOT"
        return 1
kernel = types.SimpleNamespace(GetVolumeInformationW=VolumeInfo())
count = 0
def drives():
    global count
    count += 1
    if count == 1 and os.environ.get("SCENARIO") != "preexisting":
        return 0
    return (1 << 25) | ((1 << 24) if os.environ.get("SCENARIO") == "multiple" else 0)
kernel.GetLogicalDrives = drives
ctypes.windll = types.SimpleNamespace(kernel32=kernel)
if os.environ.get("SCENARIO") == "fsync":
    def fsync(fd):
        raise OSError("simulated removable disk failure")
    os.fsync = fsync
''', encoding="utf-8")
    (tmp_path / "serial.py").write_text(r'''
import os
from pathlib import Path
from sitecustomize import event
class Serial:
    def __init__(self, **kwargs):
        self.ack = False
        event(["construct", kwargs])
    def open(self):
        event(["open", self.port, self.dtr, self.rts])
    def reset_input_buffer(self):
        pass
    def write(self, data):
        event(["write", data.decode()])
        return len(data)
    def flush(self):
        pass
    def read(self, size):
        if os.environ.get("SCENARIO") == "interrupt":
            raise KeyboardInterrupt()
        if not self.ack:
            self.ack = True
            if os.environ.get("SCENARIO") == "wrong_ack":
                return b"NOTOK:ENTER-UF2\r\n"
            return b"OK:ENTER-UF2\r\n"
        return b"READY:UF2-UART-1\r\n" if Path("Z:\\/firmware.uf2").exists() else b""
    def close(self):
        event(["close"])
''', encoding="utf-8")
    for drive in ("Z:\\", "Y:\\"):
        root = tmp_path / drive
        root.mkdir()
        (root / "INFO_UF2.TXT").write_text("Board-ID: ESP32S31-XIAO-v1.0\n", encoding="utf-8")
    return dict(os.environ, PYTHONPATH=str(tmp_path))


def test_windows_command_copy_and_ready_marker(image, windows_host):
    result = invoke(image, "--port", "COM7", "--ready-marker", "READY:UF2-UART-1", env=windows_host)
    assert result.returncode == 0, result.stderr
    assert (image.parent / "Z:\\" / image.name).read_bytes() == image.read_bytes()
    events = [json.loads(line) for line in (image.parent / "events.jsonl").read_text().splitlines()]
    assert ["open", "COM7", False, False] in events
    assert ["write", "UF2\r\n"] in events
    assert events[-1] == ["close"]


@pytest.mark.parametrize("scenario,exit_code", [("multiple", 1), ("fsync", 1), ("interrupt", 130)])
def test_windows_failures_propagate_to_exit_status(image, windows_host, scenario, exit_code):
    windows_host["SCENARIO"] = scenario
    result = invoke(image, "--port", "COM7", env=windows_host)
    assert result.returncode == exit_code, result.stdout + result.stderr
    if scenario in ("multiple", "interrupt"):
        assert not (image.parent / "Z:\\" / image.name).exists()


def test_wrong_board_id_is_never_written(image, windows_host):
    (image.parent / "Z:\\" / "INFO_UF2.TXT").write_text("Board-ID: OTHER\n", encoding="utf-8")
    result = invoke(image, "--timeout", "0.01", env=windows_host)
    assert result.returncode == 1
    assert not (image.parent / "Z:\\" / image.name).exists()

def test_manual_entry_does_not_open_a_uart(image, windows_host):
    windows_host["SCENARIO"] = "preexisting"
    result = invoke(image, env=windows_host)
    assert result.returncode == 0, result.stderr
    assert not (image.parent / "events.jsonl").exists()
    assert (image.parent / "Z:\\" / image.name).read_bytes() == image.read_bytes()


def test_automatic_entry_refuses_an_unselected_existing_loader(image, windows_host):
    windows_host["SCENARIO"] = "preexisting"
    result = invoke(image, "--port", "COM7", env=windows_host)
    assert result.returncode == 1
    assert not (image.parent / "events.jsonl").exists()
    assert not (image.parent / "Z:\\" / image.name).exists()

def test_uart_ack_must_be_a_complete_line(image, windows_host):
    windows_host["SCENARIO"] = "wrong_ack"
    result = invoke(image, "--port", "COM7", env=windows_host)
    assert result.returncode == 1
    assert not (image.parent / "Z:\\" / image.name).exists()
