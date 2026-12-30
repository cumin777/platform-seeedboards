# Zephyr integration

## Framework source

[platform.json](../platform.json) selects an archive of a specific commit in
[Seeed-Studio/seeed-zephyr](https://github.com/Seeed-Studio/seeed-zephyr/tree/platformio/3.40400.260428).
The repository is a public fork of Zephyr. The maintenance branch
`platformio/3.40400.260428` starts at upstream `v4.4.0`. Its root
`package.json` identifies the PlatformIO package as
`framework-zephyr` version `3.40400.260428`.

Use the platform's default framework selection. A project-level
`platform_packages` entry for `framework-zephyr` can replace the fork and
lose required behavior, including MCUboot signing. The archive includes
the upstream source tree, so its size differs from the registry tarball.
The fork and a registry installation can coexist in separate package
directories. Resolve the package by its source URL when checking a build.

The fork owns the PlatformIO scripts under `scripts/platformio/`, Windows
linker detection, nRF54LM20 VREGUSB handling and STM32C5 driver support.
Make framework changes on a branch of that repository, review the source
diff, push it, then update the full commit ID in the platform manifest.
The platform runs the framework's build script directly. There is no
runtime patch or file override step for the engine, drivers or SDKs.

See the [migration record](../.agents/notes/implemented/2026-12-29-zephyr-fork.md)
for the source revisions and upgrade checks.

## Board roots

Each `zephyr/<family>/boards/seeed/<board>/` directory contains a Zephyr
board definition. The first component of `build.zephyr.variant`, stripped
of any revision, selects its board name. For example,
`xiao_nrf54lm20a@2.0.0/nrf54lm20a/cpuapp` shares the `xiao_nrf54lm20a`
directory with the original revision.

For nRF Connect SDK, add **only** `zephyr/nrf` as the Board Root. All boards
visible there require SoCs and drivers available in the target SDK.
Keep STM32C5 in `zephyr/stm32`. Its PlatformIO builds rely on the fork's
HAL2 support, and exposing its SoC to the nRF Connect extension breaks
board discovery.

[main.py](../builder/frameworks/zephyr/main.py) passes the selected family's
absolute path to CMake as `BOARD_ROOT`. Zephyr searches this root alongside
its built-in boards. Keep each board name in one place. The default source
is the platform. Set `build.zephyr.board_source` to `framework` for a board
supplied by the pinned fork. The builder checks for the expected `board.yml`
and invalidates the project's CMake cache when the board location changes.

XIAO nRF54L15 uses Zephyr v4.4.0's built-in definition. NCS 3.2.1 and
3.3.0 also include this board. No additional root is needed for L15 in NCS.
Compared with the former platform definition, P0.01 uses standard drive
for the IMU and microphone supply. The default storage partition moves
from `0x15c000` to `0x174000`. Check bootloader slots and migrate persistent
data before upgrading devices that depend on the previous layout.

## Modules

The fork's `scripts/platformio/platformio-build.py` manages the Zephyr
Python environment. It installs `scripts/requirements-base.txt` before
applying the PlatformIO package constraints.

[main.py](../builder/frameworks/zephyr/main.py) prepares the west workspace
and dependencies specified by `west.yml`.
The workspace metadata in `.west/` and modules in `_pio/` persist between
builds. A process lock protects these shared modules while SCons uses them.
The framework archive pin does not verify local changes inside
an existing west checkout.

[modules.py](../builder/frameworks/zephyr/modules.py) discovers the
directories in [modules/](modules/). Each optional `pin.yml` declares
where to obtain a module and which projects need it. All specified
gate fields must match. Any listed value within a field can match.

| Module | Selection | Source |
| --- | --- | --- |
| CANnectivity | XIAO STM32C5 | [Vendored source](modules/cannectivity/) refreshed on each selected build |
| Nordic Edge AI | nRF projects enabling a [listed option](modules/sdk-edge-ai/pin.yml) | Pinned clone or `XIAO_EDGE_AI_DIR` |
| Generic Edge Impulse SDK | nRF projects with `CONFIG_EDGE_IMPULSE_SDK=y` | [Pinned clone](modules/edge-impulse-sdk-zephyr/pin.yml) or `XIAO_EDGE_IMPULSE_DIR` |

The builder registers selected modules through `ZEPHYR_EXTRA_MODULES`.
An explicit SDK directory with `zephyr/module.yml` takes precedence. A
managed clone is reused while its recorded remote and revision match the
pin. The builder leaves SDK source files unchanged.

**Windows limitation.** The generic Edge Impulse SDK at v1.88.1 may select
Espressif assembly for ARM on case-insensitive filesystems. Its directory
exclusion can also miss backslash paths. The platform no longer rewrites
the upstream CMake files. The LM20B `edgeai-hello-ei` example uses the
model archive supplied by Nordic Edge AI, so it does not exercise the
generic SDK.

## Verification

Run `python scripts/ci/verify_zephyr_routing.py` from the platform root to
check board names and directories. The Zephyr examples workflow snapshots
the installed framework before and after the builds using
[framework_digest.py](../scripts/ci/framework_digest.py). The installed
board definitions must stay unchanged. Persistent west modules are excluded from this
digest and require a separate revision check.

For LM20B and LM20A v2, check the pure Ed25519 signature and the expanded
upload command's `--firmware` argument. Both boards use
`zephyr/zephyr.signed.bin`. L15 uses its ordinary probe programming path.
Check STM32C5 ADC, USB CDC and external flash, then repeat a Nordic build
against the same framework.
