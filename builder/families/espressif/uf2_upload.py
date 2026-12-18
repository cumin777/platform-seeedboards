#!/usr/bin/env python3
"""Upload one ESP32-S31 application UF2 through a Windows TinyUF2 volume."""
import argparse
import os
import platform
import struct
import sys
import time
from pathlib import Path

FAMILY_ID = 0x3101F7C1
BOARD_ID = "ESP32S31-XIAO-v1.0"
MAX_APP_SIZE = 2 * 1024 * 1024


def validate_uf2(path):
    """Return a validated, app-only image before opening any device."""
    size = path.stat().st_size
    if not size or size % 512 or size > MAX_APP_SIZE * 2:
        raise ValueError("Invalid UF2 length or application exceeds the 2 MiB slot")
    data = path.read_bytes()
    total = len(data) // 512
    for index in range(total):
        block = data[index * 512:(index + 1) * 512]
        h = struct.unpack_from("<8I", block)
        if (h[:2] != (0x0A324655, 0x9E5D5157)
                or struct.unpack_from("<I", block, 508)[0] != 0x0AB16F30):
            raise ValueError("Invalid UF2 block signature")
        if h[2] != 0x2000 or h[7] != FAMILY_ID:
            raise ValueError("Expected ESP32-S31 family-only UF2 blocks")
        if h[3:7] != (index * 256, 256, index, total):
            raise ValueError("Expected contiguous 256-byte blocks starting at virtual address zero")
    payload = data[32:288]
    if (payload[0] != 0xE9 or struct.unpack_from("<H", payload, 12)[0] != 0x20
            or struct.unpack_from("<I", payload, 32)[0] != 0xABCD5432):
        raise ValueError("Expected an ESP32-S31 application image with an app descriptor")
    return data


def matching_volumes(label, drive=None):
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.windll.kernel32
    info = kernel.GetVolumeInformationW
    info.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD,
                     wintypes.LPDWORD, wintypes.LPDWORD, wintypes.LPDWORD,
                     wintypes.LPWSTR, wintypes.DWORD]
    info.restype = wintypes.BOOL
    if drive:
        root = Path(drive + "\\" if len(drive) == 2 and drive[1] == ":" else drive).resolve()
        if not root.drive or root != Path(root.anchor):
            raise ValueError("--drive must identify a Windows drive root, such as E:\\")
        roots = [root]
    else:
        mask = kernel.GetLogicalDrives()
        roots = [Path("%s:\\" % chr(65 + i)) for i in range(26) if mask & (1 << i)]
    matches = []
    for root in roots:
        name = ctypes.create_unicode_buffer(261)
        if not info(str(root), name, len(name), None, None, None, None, 0):
            continue
        if name.value.casefold() != label.casefold():
            continue
        try:
            text = (root / "INFO_UF2.TXT").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        identities = [line.partition(":")[2].strip() for line in text.splitlines()
                      if line.partition(":")[0].strip() == "Board-ID"]
        if identities == [BOARD_ID]:
            matches.append(root)
    return matches


def read_until(port, marker, timeout, initial=b"", exact_line=False):
    deadline = time.monotonic() + timeout
    received = initial
    while time.monotonic() < deadline:
        received = (received + port.read(256))[-8192:]
        matched = marker in received.splitlines(keepends=True) if exact_line else marker in received
        if matched:
            return received
    raise RuntimeError("Timed out waiting for %r on the selected UART" % marker)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--port", default="", help="Explicit UART0 adapter COM port, omitted for manual bootloader entry")
    parser.add_argument("--drive", help="Explicit TinyUF2 drive root when several boards are connected")
    parser.add_argument("--label", default="XIAOS31BOOT")
    parser.add_argument("--timeout", type=float, default=45, help="Seconds to wait for the bootloader drive")
    parser.add_argument("--ready-marker", help="Optional UART text required after transfer to verify application boot")
    parser.add_argument("--boot-timeout", type=float, default=15)
    args = parser.parse_args(argv)
    port = None
    try:
        data = validate_uf2(args.image)
        if platform.system() != "Windows":
            raise RuntimeError("This uploader currently supports Windows hosts")
        if args.timeout <= 0 or args.boot_timeout <= 0:
            raise ValueError("Timeouts must be greater than zero")
        if args.ready_marker and not args.port:
            raise ValueError("--ready-marker requires an explicit --port")
        # Detect ambiguity before sending a reset command.
        existing = matching_volumes(args.label, args.drive)
        if len(existing) > 1:
            raise RuntimeError("Multiple matching boards found. Select one with --drive")
        if args.port and existing and not args.drive:
            raise RuntimeError("A matching bootloader drive is already present. Omit --port for manual entry, or select --drive explicitly")
        if args.port:
            import serial
            port = serial.Serial(port=None, baudrate=115200, timeout=0.1, write_timeout=1)
            port.dtr = False
            port.rts = False
            port.port = args.port
            port.open()
            port.reset_input_buffer()
            command = b"UF2\r\n"
            if port.write(command) != len(command):
                raise RuntimeError("Incomplete UART command write")
            port.flush()
            read_until(port, b"OK:ENTER-UF2\r\n", 4, exact_line=True)
            print("UF2 command acknowledged. Waiting for the bootloader drive...", flush=True)
        else:
            print("Waiting for TinyUF2. Double-press RST if needed...", flush=True)
        deadline = time.monotonic() + args.timeout
        while True:
            matches = matching_volumes(args.label, args.drive)
            if len(matches) > 1:
                raise RuntimeError("Multiple matching boards found. Select one with --drive")
            if matches:
                volume = matches[0]
                break
            if time.monotonic() >= deadline:
                raise RuntimeError("No TinyUF2 drive with the expected label and Board-ID appeared")
            time.sleep(0.2)
        destination = volume / args.image.name
        with destination.open("wb", buffering=0) as target:
            view = memoryview(data)
            while view:
                written = target.write(view[:65536])
                if not written:
                    raise OSError("Incomplete UF2 write")
                view = view[written:]
            os.fsync(target.fileno())
        print("Transferred %d bytes to %s" % (len(data), destination), flush=True)
        if args.ready_marker:
            read_until(port, args.ready_marker.encode("utf-8"), args.boot_timeout)
            print("Application ready marker received.")
        else:
            print("Transfer completed. Application boot has not been verified.")
        return 0
    except KeyboardInterrupt:
        print("UF2 upload cancelled", file=sys.stderr)
        return 130
    except Exception as exc:
        print("UF2 upload failed - %s" % exc, file=sys.stderr)
        return 1
    finally:
        if port is not None:
            try:
                port.close()
            except Exception as exc:
                print("Warning - UART close failed - %s" % exc, file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
