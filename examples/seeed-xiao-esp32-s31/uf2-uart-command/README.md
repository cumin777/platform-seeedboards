# XIAO ESP32-S31 UART-triggered UF2 upload

This example targets the XIAO ESP32-S31 Sense 261126 using ESP-IDF 6.1.1. It accepts `UF2` on UART0 at 115200 baud, replies `OK:ENTER-UF2`, drains the UART and requests the installed TinyUF2 bootloader. After startup it prints `READY:UF2-UART-1`. The LED blinks at approximately 1 Hz. UART0 prints an `INFO blink_uart` heartbeat with an increasing counter and uptime once per second. The command loop owns UART writes so heartbeat lines cannot split the UF2 acknowledgment.

## Requirements

Use Python 3.10 or newer and pioarduino Core 6.2.0 or newer. Install the core in the normal `<core_dir>/penv` layout. This platform pins the upstream builder separately from the framework package. Pure ESP-IDF uses 6.1.1. Arduino projects retain Arduino 3.3.7 and its existing prebuilt libraries. Mixed Arduino/ESP-IDF projects retain Arduino 3.3.7 with the IDF 5.5.3 framework package.

The board must already contain the matching TinyUF2 base with bootloader at `0x2000`, partition table at `0x8000`, OTA data at `0xe000`, and TinyUF2 at `0x410000`. This example and its upload command do not install that base.

Connect a 3.3 V UART adapter with adapter RX to D6, adapter TX to D7, and common ground. UART0 uses the new-board BSP macros for GPIO58/GPIO59. The native USB-C connector carries the TinyUF2 mass-storage device. UART0 provides command access across native USB re-enumeration.

## Build and upload

Run builds in WSL for the S31 development environment. Run uploads on Windows, where the native USB drive and UART adapter are visible.

```shell
pio run -e xiao-esp32-s31
```

The generated `.pio/build/xiao-esp32-s31/firmware.uf2` contains the application only, with virtual base zero and ESP32-S31 family ID `0x3101F7C1`. The builder checks the installed-base partition layout, partition-table offset and 2 MiB application limit. Every rebuild regenerates the UF2 when needed.

From a Windows PlatformIO installation with this platform available, select the external UART adapter explicitly.

```powershell
pio run -e xiao-esp32-s31 -t upload --upload-port COM7
```

For a WSL-built image, run the Windows host script directly from the platform checkout. Install `pyserial` in the selected Windows Python environment first if necessary.

```powershell
py -3 builder\families\espressif\uf2_upload.py examples\seeed-xiao-esp32-s31\uf2-uart-command\.pio\build\xiao-esp32-s31\firmware.uf2 --port COM7 --ready-marker READY:UF2-UART-1
```

The uploader validates the image before opening a device, requires the UART acknowledgment, waits for volume `XIAOS31BOOT` with exact Board-ID `ESP32S31-XIAO-v1.0`, and copies the UF2. `--ready-marker` additionally verifies the application startup text after transfer. Without that option, success confirms the transfer only.

To enter manually, double-press RST and omit `--port`. If multiple bootloader volumes are present, select one with `--drive E:\`. Automatic entry refuses an already present matching bootloader volume unless a drive is explicitly selected. Close other programs using the selected UART. Ctrl+C cancels the standalone upload process.

An explicit `upload_protocol = esptool` uses ROM download mode and uploads the app at `0x10000` while preserving the installed base. BOOT plus RST enters ROM download mode. OpenOCD application upload and the default debugger load commands also omit the base images. The USB-C connector is wired to USB OTG-HS. USB Serial/JTAG requires separate access to GPIO33/GPIO34 at TP13/TP15, and external JTAG uses GPIO54 through GPIO57 at TP4/TP3/TP2/TP1. The board declares no onboard or default debugger. Hardware JTAG debugging has not been validated. Explicit esptool erase operations erase the installed base and require restoring it separately. Filesystem operations also require separate care. The upstream-generated `firmware.factory.bin` omits TinyUF2 and is unsuitable for installing or restoring this board's base.

## Components and acceptance

`CMakeLists.txt` includes platform-owned `seeed_uf2` and `xiao_esp32_s31_bsp` components. This example has no active USB stack. Applications using TinyUSB must detach it in the runtime preparation callback. See `components/seeed_uf2/README.md` for the opt-in API and ownership rules.

A hardware pass requires the new-board LED heartbeat, increasing `INFO blink_uart heartbeat=<n> uptime_ms=<ms>` lines once per second, `READY:UF2-UART-1` on UART0, `OK:ENTER-UF2` after the command, appearance of the expected drive, and return of the ready marker after transferring a newly built application. Manual entry remains the recovery path if the running application cannot process commands.
