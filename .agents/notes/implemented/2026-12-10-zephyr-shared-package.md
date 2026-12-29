# Zephyr board copies are leased for one build

Status: implemented

## Context

The [Zephyr fork decision](2026-12-29-zephyr-fork.md) supersedes the
registry source, runtime patches, full-file overrides and patch timestamps
described in the original decision. The lock, board backup and restoration
rules below remain in effect.

Several projects can use one framework checkout. The framework already
ships a board named `xiao_nrf54l15`. PlatformIO builds need the platform's
current board definitions, including files shared by the XIAO boards.

## Decision

- Hold the framework lock for the build process. The operating system
  releases the lock if the process dies.
- Save installed board files under `.seeed/saved/` before replacing board
  directories. Mark each replaced tree so restoration also removes files
  that did not exist before the build.
- Restore at process exit. A new lease recovers an interrupted build
  before copying any boards. Keep files that cannot be restored in the
  journal and warn so a later build can retry.
- Keep west modules and workspace metadata under `_pio/` and `.west/`.
  The fork owns all framework source changes. No per-file edit or
  timestamp reconciliation API is needed.

## Alternatives considered

Leaving the platform boards installed lets later projects see the wrong
revision. Restoring at the end of script evaluation is too early because
SCons still has to execute the build actions.

## Consequences

Builds using the same package serialize. The board copy and recovery
journal remain necessary even when no driver or script is edited.
A source change in the framework requires a new fork commit and pin.

## Validation

Compare the installed-file digest before and after switching board
families. A two-process check in an isolated directory confirmed that the
second process waited, restored the original board after the first process
exited without cleanup, and left no backup after normal exit.

## Related files

- `builder/frameworks/zephyr/lease.py`, `builder/frameworks/zephyr/boards.py`
- `scripts/ci/framework_digest.py`, `.github/workflows/build-zephyr-examples.yml`
- [Family board roots](2026-10-08-zephyr-family-board-roots.md)
