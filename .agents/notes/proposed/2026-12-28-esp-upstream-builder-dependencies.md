# Dependency ownership for the ESP32 upstream builders

Status: proposed

## Context

At revision `8935c2d`, the local ESP-IDF entry point already delegates to pioarduino `b58b4492`. The last local implementation can be inspected at `e04fc18^`. Comparing the release entry point with the current wrapper does not isolate a builder change.

The upstream pool deliberately skips package dependencies. Seeed selects packages by framework, MCU and upload protocol. The locked builder expects tools and Python environments prepared by its host. Its own manifest selects ESP-IDF 5.5.5 and a different GCC build from the Seeed combination of ESP-IDF 5.5.3 and GCC 14.2.0+20251107.

## Proposal

Keep the locked upstream main and framework scripts. Let the Espressif family select the minimal packages for the requested operation and let Core resolve them. Reuse upstream helpers for specific operations such as expanding a selected tools.json package. Check the installer result, the resolved package version and its usable executable before binding the path. Keep Python requirements scoped to the environment that imports them.

When changing the upstream lock, compare the package declarations and host callbacks together. Change a Seeed pin only when a representative build establishes the need and validates the replacement.

## Alternatives considered

- Running upstream configure_default_packages also runs framework cache cleanup and debugger setup. That gives a single family control over packages shared by other installations.
- Reimplementing the builder would duplicate CMake model parsing, bootloader and linker handling, image assembly and upload behavior. Reconsider a local implementation only for a demonstrated incompatibility that cannot be isolated in a host adapter.

## Consequences

Seeed owns the compatibility of its selected versions. A matching package manifest alone cannot establish which version an IDF subprocess observed. Application and bootloader configuration run independently. Application CMake trace flags do not automatically trace the bootloader.

## Validation

For XIAO ESP32-C5, compare the compiler path, working directory, return code, stdout and stderr for both -dumpmachine and --version inside the failing process. A missing tool name and a parsed version outside the supported list are different failure modes. Standalone success does not establish a successful integrated build. Require clean ESP-IDF and Arduino builds with the same lock and check both cold and conflicting caches before changing dependency policy.

## Related files

- [ESP32 family](../../../families/espressif.py)
- [Upstream pool](../../../families/upstream.py)
- [Framework dispatcher](../../../builder/frameworks/espidf.py)
- [Package selection](2026-12-28-architecture-review-dispositions.md)
