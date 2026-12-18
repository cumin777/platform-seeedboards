# ESP32-S31 TinyUF2 runtime

This optional ESP-IDF component requests the compatible TinyUF2 bootloader through reset hint `0x11F2`. It targets ESP-IDF 6.1.1 and the XIAO ESP32-S31 Sense 261126 with its TinyUF2 base already installed. It does not install a bootloader or register a UART driver, console, USB interface, task, or command automatically.

## Integrate

Add this directory to `EXTRA_COMPONENT_DIRS` before including ESP-IDF's `project.cmake`, then declare `REQUIRES seeed_uf2` in the component that calls it. PlatformIO exposes the installed platform directory as the CMake environment variable `SEEED_PLATFORM_DIR` during the build. See the UART example for a complete project.

```cmake
list(APPEND EXTRA_COMPONENT_DIRS "$ENV{SEEED_PLATFORM_DIR}/components/seeed_uf2")
```

Pass a complete, NUL-terminated command line to `seeed_uf2_is_command()`. It recognizes `UF2` case-insensitively, allowing surrounding whitespace. The application owns framing, length limits, command authorization, acknowledgment and UART transmit draining.

Call `seeed_uf2_enter(prepare, context)` from an application task after draining the acknowledgment. The optional preparation callback runs before the reset hint is written. A callback error cancels entry and is returned to the caller. Successful entry restarts the MCU and does not return.

An application owning an active TinyUSB device stack must disconnect that stack in its preparation callback, using `tud_disconnect()` from the application's TinyUSB context and API. The runtime then waits 20 ms before restarting. Other application resources can be quiesced in the same callback. A UART-only application with no USB stack can pass `NULL, NULL`.

The implementation follows `ports/espressif/apps/dfu_runtime/main/board_dfu_runtime.c` in Seeed's TinyUF2 tree. It relies on ESP-IDF's private reset-hint API, so an IDF upgrade requires rechecking that interface and testing actual bootloader entry.

## Safety and recovery

A remotely reachable or untrusted console should authorize this command according to the application's security model. Entering the mass-storage bootloader grants firmware replacement to a host with physical USB access.

Firmware that hangs, disables the command, or cannot restart needs manual double-RST entry. BOOT plus RST selects the ROM downloader. The runtime requires the matching installed TinyUF2 base and an unencrypted application without secure boot.
