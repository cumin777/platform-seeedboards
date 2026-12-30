# Zephyr board definitions live in per-family board roots

Status: implemented

## Context

The wiki (e.g. xiao_nrf54lm20a_ncs and sibling NCS pages) instructs nRF Connect
SDK users to add a path inside this repository as an nRF Connect **Board Root**.
Board-root discovery scans `<root>/boards/*/*/board.yml` and resolves each
board's SoC against the SDK's SoC list. While all boards shared
`zephyr/boards/arm/`, `xiao_stm32c5` was scanned too: its `stm32c5a3xx` SoC does
not exist in NCS v3.3.0 (STM32C5 SoC/driver support is carried inside the
pinned Seeed Zephyr fork), and the extension aborted
with "The SoC stm32c5a3xx was not found in the SDK", blocking nRF development
for those users.

Irreducible constraint: a board whose SoC is missing from the target SDK must
never sit at `<board-root>/boards/*/*/board.yml`. No choice of wiki path can
hide a board that is two levels under a shared `boards/` directory.

## Decision

Board definitions live in per-family board roots:
`zephyr/<family>/boards/seeed/<board>/`.

- `zephyr/nrf` (xiao_nrf54lm20a, xiao_nrf54lm20b) is the root
  the wiki adds as nRF Connect Board Root. Only boards whose SoC and drivers
  exist unpatched in the target SDK may live under it.
- `zephyr/stm32` (xiao_stm32c5) holds boards whose build depends on
  drivers in the pinned fork. PlatformIO passes only the selected family's
  root to Zephyr via `BOARD_ROOT`.
- XIAO nRF54L15 sets `build.zephyr.board_source` to `framework`. Both
  Zephyr v4.4.0 and NCS 3.3.0 already define it. A second definition in
  the platform root makes Zephyr reject the duplicate board name.
  Keep the upstream IMU binding, standard P0.01 drive and Nordic partition
  layout together. The former platform board used high drive and stored
  data at 0x15c000. Upstream defaults to 0x174000 for storage.

## Alternatives considered

- Filter boards at copy time and keep one `zephyr/boards/` tree: does not help
  — the nRF Connect extension scans the repository directory directly, not the
  PlatformIO package copy.
- `zephyr/boards/<family>/<board>` (one level shallower): any family under a
  shared `boards/` is scanned when the Board Root is `zephyr`, so the STM32C5
  board re-poisons the SoC cache. Only workable by moving that board outside
  `boards/`, an asymmetric layout.
- A dedicated NCS board-root repository (cleanest PlatformIO vs SDK audience
  separation): rejected as exceeding the intended small refactor; revisit if
  maintaining wiki-visible board paths becomes a burden.

## Consequences

- Wiki NCS pages must point Board Roots at `...\platform-seeedboards\zephyr\nrf`
  (was `...\platform-seeedboards\zephyr`). Users who `git pull` see an empty
  board list until they update the path; the wiki FAQ needs one line.
- The unreferenced overlay `zephyr/boards/xiao_nrf54l15_nrf54l15_cpuapp.overlay`
  was removed with the old layout.
- If a family's SoC support lands in the SDK later (e.g. STM32C5 in NCS), its
  root can be exposed to SDK users as-is.

## Validation

- Inspect CMake's `BOARD_DIR` for STM32C5 and LM20B under their platform
  roots and L15 under the framework. Check the L15 IMU and DMIC examples,
  the selected storage address and the LM20B signed image.
- In nRF Connect for VS Code with Board Root `zephyr\nrf`, the board list shows
  only XIAO nRF54 boards and the "SoC not found" error is gone.

## Related files

- `builder/frameworks/zephyr/main.py` (CMake board root)
- `zephyr/README.md` (directory layout and rules)
- [Framework source](2026-12-29-zephyr-fork.md)
