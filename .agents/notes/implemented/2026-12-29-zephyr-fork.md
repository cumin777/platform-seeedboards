# Zephyr 4.4.0 framework source and compatibility ownership

Status: implemented

## Context

The release of `platformio/framework-zephyr@3.40400.260428` contains
Zephyr 4.4.0. Its exact packaging commit is unknown. The comparison base
is the dereferenced upstream tag `v4.4.0` at
`684c9e8f32e4373a21098559f748f06915f950c9`. The published tarball had
SHA-256 `0c883bbff44f19ed919446e8185fdac93b8a933eb228743bacf9475ab1e11a15`.
After normalizing line endings, two files changed and four were added.
The 15,010 files omitted during packaging remain in the fork. The
installed package manager metadata is generated locally.

The migration uses platform `dev` at `aafbc9a`, including the module and
board changes from PR #130. This supersedes the framework and module
fixes in the [builder refactor](../proposed/2026-10-29-zephyr-builder-refactor.md).
The [shared workspace lock](2026-12-10-zephyr-shared-package.md) protects
west modules. Zephyr loads [family board roots](2026-10-08-zephyr-family-board-roots.md)
directly and supplies the upstream XIAO nRF54L15 definition.

## Decision

[Seeed-Studio/seeed-zephyr](https://github.com/Seeed-Studio/seeed-zephyr/tree/platformio/3.40400.260428)
is a public fork of `zephyrproject-rtos/zephyr`. Use the
`platformio/3.40400.260428` maintenance branch for this package line.
The platform pins the archive of commit
`b2aefe550497af268ccca7c402a03e3e0b4b2466`. The archive lets PlatformIO install a
specific source tree without fetching the Git history. The fork retains
that history for review and upstream contributions.

| Fork commit | Source and behavior |
| --- | --- |
| `d650112d1b3` | Registry delta. Preserve Python 3.10 minimum, relocation lookup for `.o`, root package manifest and the three PlatformIO entry scripts. |
| `a69908cf49d` | Engine patch 01. Keep the host PATH and existing pip flags. |
| `b4a632bd48c` | Engine patch 02. Disambiguate duplicate object basenames such as LVGL sources. |
| `2a3b7b743f1` | Engine patch 03. Sign normal MCUboot builds, resolve bundled keys and pass the board's pure-signature setting. |
| `f5f96f2d0a6` | Engine patch 04. Link prebuilt archives by library name and search path. |
| `da877220b1a` | Both LM20 VREGUSB entries, based on upstream `f72c0cd1ee54`. Limit the undocumented status read and changed IRQ sequence to XIAO LM20A/B. |
| `511028ed96d` | STM32 ADC PCSEL mask and reset on XIAO STM32C5. Preserve the original path for other boards. |
| `840652f4145` | STM32 UDC HAL2 backport from the board override based on upstream PR #105957. |
| `4f0fd589b72` | STM32 XSPI implementation and matching header together. HAL2 configuration selects the new paths. |
| `3cbdbe2b3c2` | Use stderr when GNU ld returns empty stdout on Windows. Quote the version input. |
| `b2aefe55049` | Manage the Zephyr virtual environment and reuse the existing dependency digest. |

Three other behaviors from the original audit need no fork commit.

- The platform already registers selected modules via
  `ZEPHYR_EXTRA_MODULES`. Reintroducing the older cache scan would expose
  modules from previously selected projects.
- The refreshed LM20B board already sets CDC VID/PID `2886:8013` in
  `Kconfig.defconfig`.
- The generic `edgeimpulse/edge-impulse-sdk-zephyr` module remains pinned
  at `69a6b8fcc23515b9d148c9a1459cb53d5efe4801`. Its ARM assembly exclusion
  and Windows path normalization were deliberately retired. Windows ARM
  projects that opt in can pick up Xtensa assembly. The LM20B Axon
  example gets its SDK from the model archive in `nrfconnect/sdk-edge-ai`
  at `3733b1b87c41fb560be1f2a2de646b4e405f156d`.

## Alternatives considered

A snapshot repository loses the upstream ancestry. Runtime edits make
every install depend on matching text and file baselines. Maintaining
both the fork changes and their runtime equivalents creates two sources
of truth. The full archive costs more download and disk space than the
trimmed registry package.

## Consequences

Platform commit `56a8e87` removes the framework, board and external
module fix directories, the three executors in `builder/frameworks/zephyr/`,
per-file lease writes, obsolete baseline validation and the registry
updater. Board routing, west workspace preparation, module pins,
toolchain selection and deployment remain platform responsibilities.

The fork manages the Zephyr virtual environment. Maintaining the
same dependency list and marker version in two repositories allowed one
layer to discard the other's environment. The engine now installs
`requirements-base.txt` first and applies its own constraints last. It
clears cached docopt wheels on Windows before a full install and records
`deps_sha` only after both steps succeed. A matching digest still allows
the engine to repair missing or incompatible PlatformIO dependencies.

On upgrades, test both a fresh environment and one created by the former
platform builder. Check that an unchanged marker survives a rebuild and
that a failed second install retries on the next run.

PlatformIO Core 6.2.0 treats `name=URL` as a forced directory name. An
isolated install replaced a registry package with the same name and
version. The platform identifies the fork by URI so Core can allocate a
separate directory when needed. CI resolves that URI before taking its
digest. Never assume that the active framework is in the unsuffixed
directory. Explicit project package overrides can bypass the pin.

## Validation

Windows acceptance used PlatformIO Core 6.2.0 and Python 3.11.7. A fresh
checkout of platform commit `56a8e87` built eight examples with the pinned
archive. The toolchain and 38 west checkouts were reused in an isolated
package directory. Each module HEAD matched the manifest before and after
the builds. The Nordic SDK used the revision above.

| Example | Evidence to preserve on future pin changes |
| --- | --- |
| LM20B and LM20A v2 blink | Both images passed MCUboot verification with a 0x800 header and pure Ed25519 signatures. The upload commands selected `zephyr.signed.bin` and application IDs `2886:8013` and `2886:8068` respectively. LM20B unsigned and signed images matched the registry baseline byte for byte. |
| STM32C5 ADC, USB blink and external flash | The builds used the HAL2 ADC, UDC and XSPI drivers. UF2 images used address `0x08008000` and family `0x00C5C5C5`. The flash example's upload command selected `firmware.uf2`. |
| L15 blink | The OpenOCD CMSIS-DAP command selected the unsigned HEX image. |
| LM20B OLED LVGL | Both `vg_lite_matrix.c` sources produced separate objects. |
| LM20B Edge AI hello_ei | The linker map contained objects from `libnrf-axon-driver-internal-fpu.a`. |

A second fresh platform checkout at `807ad4b` built LM20B alongside a
simulated registry installation. The original marker survived, the build
used the separate fork directory, and both images matched the baseline.
SAMD Arduino build and upload package selection stayed unchanged. Both
runs predate the switch to native board roots and verified restoration
of all 59,501 installed files.

These checks cover builds and upload command selection. They leave
hardware behavior, actual uploads, hosted CI and the generic Edge Impulse
SDK unverified. In particular, check warm-reboot USB enumeration on both
LM20 boards and exercise ADC, USB and external flash on STM32C5.

## Related files

- [Framework pin](../../../platform.json) and [package selection](../../../platform.py)
- [Board and module integration](../../../zephyr/README.md)
- [Installed file digest](../../../scripts/ci/framework_digest.py) and [Zephyr workflow](../../../.github/workflows/build-zephyr-examples.yml)
