# Shared Zephyr workspace and board discovery

Status: implemented

## Context

Projects using the same installed framework share west checkouts in
`_pio/` and workspace metadata in `.west/`. Module provisioning can refresh
a checkout or the vendored CANnectivity source while another build reads
it. The [framework pin](2026-12-29-zephyr-fork.md) determines the source
tree, and [family board roots](2026-10-08-zephyr-family-board-roots.md)
supply additional boards.

## Decision

Hold the per-framework process lock from workspace preparation until SCons
finishes. Keep the lock path stable across platform revisions. The OS
releases it even if the build process is killed.

Use Zephyr's `BOARD_ROOT` to read platform boards in place. The framework
supplies XIAO nRF54L15. This replaces the earlier board copy, backup and
recovery procedure. Check the project's cached board root and directory
before reusing the CMake model. A build from the former copy scheme can
point at the same L15 directory but have different generated data.

Declare the generated devicetree and Kconfig headers as SCons object
dependencies. Reconfiguring CMake alone regenerated the correct DTS but
left the shared compilation cache free to return a regulator object with
the former P0.01 drive flags. The dependencies keep cache hits valid when
the generated content is unchanged.

## Alternatives considered

Copying boards into the installed framework requires restoring files after
every process and recovering interrupted writes. Registering two L15
definitions also fails because Zephyr rejects duplicate board names.

## Consequences

Builds sharing one workspace still serialize. Board discovery leaves
framework files untouched. An installed package with an interrupted copy
from an older platform needs a clean installation before reuse.

## Validation

Compare installed-file digests before and after alternating families.
Include framework board files and exclude only generated caches, workspace
state and the lock file. Check that a second process can acquire the lock
after the first process exits abruptly.
When changing board sources, rebuild an existing project with a shared
compilation cache and compare its image to a clean build. Check the
regulator configuration in the compiled object as well as the DTS.

## Related files

- `builder/frameworks/zephyr/main.py` and `builder/frameworks/zephyr/modules.py`
- `scripts/ci/framework_digest.py` and `.github/workflows/build-zephyr-examples.yml`
