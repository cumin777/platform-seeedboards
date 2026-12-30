# Copyright 2019-present PlatformIO <contact@platformio.org>
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""
The Zephyr Project is a scalable real-time operating system (RTOS) supporting multiple
hardware architectures, optimized for resource constrained devices, and built with
safety and security in mind.

https://github.com/zephyrproject-rtos/zephyr
"""

from os.path import join
import subprocess
import os
import sys
from SCons.Builder import ListEmitter
from SCons.Script import Import, SConscript
try:
    import yaml
except ImportError:
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "pyyaml"],
        check=True,
    )
    import yaml

Import("env")

platform_name = env.subst("$PIOPLATFORM")
board_name = env.get("BOARD", "")
platform = env.PioPlatform()

# The dispatchers (builder/main.py router, frameworks/arduino.py) keep
# this repo's root on sys.path, so the families registry import works
# here even while PioPlatform is wrapped (get_dir() = the upstream
# package for upstream-backed families). SCons deletes __file__ in
# SConscript frames, so host paths come from family.host_dir(), never
# from __file__ or get_dir().
from families import resolve_board_family

_family = resolve_board_family(env.BoardConfig(), board_name)
platform_dir = _family.host_dir()
# Canonical Zephyr board name (build.zephyr.variant's first component) —
# module gates use this name instead of the PlatformIO board ID.
zephyr_board = platform.get_zephyr_board_name(board_name)

_zephyr_platform_override = _family.zephyr_pioplatform()
if _zephyr_platform_override:
    env.Replace(
        PIOPLATFORM=_zephyr_platform_override
    )
framework_dir = platform.get_package_dir("framework-zephyr")


def _configure_board_root(board):
    """Expose one family root alongside Zephyr's built-in boards."""
    root = join(platform_dir, "zephyr", board.get("build.chip_family"))
    source = board.get("build.zephyr.board_source", "platform")
    base = framework_dir if source == "framework" else root
    directory = join(base, "boards", "seeed", zephyr_board)
    if not os.path.isfile(join(directory, "board.yml")):
        raise RuntimeError(f"Missing Zephyr board definition in {directory}")

    # The engine splits cmake_extra_args as shell words, also on Windows.
    key = "build.zephyr.cmake_extra_args"
    arg = f'-DBOARD_ROOT="{root.replace(os.sep, "/")}"'
    board.update(key, (board.get(key, "") + " " + arg).strip())

    # The engine can reuse a CMake model from a previous platform installation
    # or an old in-tree board copy. Invalidate only that project's stale cache.
    cache = join(env.subst("$BUILD_DIR"), "CMakeCache.txt")
    if os.path.isfile(cache):
        with open(cache, encoding="utf-8") as fp:
            cached = {
                line.partition(":")[0]: os.path.normcase(line.partition("=")[2].strip())
                for line in fp if line.startswith(("BOARD_DIR:", "BOARD_ROOT:"))
            }
        if (cached.get("BOARD_DIR") != os.path.normcase(directory)
                or cached.get("BOARD_ROOT") != os.path.normcase(root)):
            os.remove(cache)


_configure_board_root(env.BoardConfig())


def _depend_on_zephyr_config(target, source, env):
    # CMake regenerates these in place. SCons can miss indirect includes
    # and -imacros, then retrieve objects built for a different board tree.
    generated = join(env.subst("$BUILD_DIR"), "zephyr", "include", "generated", "zephyr")
    env.Depends(target, [join(generated, name) for name in
                         ("devicetree_generated.h", "autoconf.h")])
    return target, source


_emitters = env["BUILDERS"]["StaticObject"].emitter
for _suffix, _original in _emitters.items():
    _emitters[_suffix] = ListEmitter([_original, _depend_on_zephyr_config])


def _ensure_minimal_west_workspace(framework_dir):
    """Create the minimum west workspace metadata expected by Zephyr 4.4.

    PlatformIO installs the selected Zephyr framework package as a plain source tree, not as a
    `west init` workspace. Newer Zephyr tooling may still call
    `Manifest.from_file()` and expect a `.west/config` file to exist.
    """
    west_dir = join(framework_dir, ".west")
    west_config = join(west_dir, "config")

    if not os.path.isdir(west_dir):
        os.makedirs(west_dir, exist_ok=True)

    expected = "[manifest]\npath = .\nfile = west.yml\n"
    current = ""
    if os.path.isfile(west_config):
        with open(west_config, "r", encoding="utf-8") as fp:
            current = fp.read()

    if current != expected:
        with open(west_config, "w", encoding="utf-8") as fp:
            fp.write(expected)


def _preinstall_west_deps(framework_dir, platform_name_hint):
    """Pre-install west.yml dependencies with retry so that install-deps.py
    can skip them later. This avoids the clean_up() wiping everything on
    a single clone failure."""
    west_yml = join(framework_dir, "west.yml")
    if not os.path.isfile(west_yml):
        return

    pio_dir = join(framework_dir, "_pio")

    with open(west_yml, "r", encoding="utf-8") as f:
        west_data = yaml.safe_load(f)
    manifest = west_data.get("manifest", {})
    remotes = {r["name"]: r for r in manifest.get("remotes", [])}
    default_remote = manifest.get("defaults", {}).get("remote", "")

    hal_modules_by_platform = {
        # hal_nordic ships complete in the framework package, hal_st does
        # not: the package carries only its Kconfig shim, and install-deps.py
        # clones the real sources only for platforms listed in its
        # PLATFORMS_WITH_EXTERNAL_HAL map. Our platform name is not there, so
        # the STmemc/STdC-based drivers (lsm6dsv16x et al.) find no module on
        # a fresh machine: ZEPHYR_HAL_ST_MODULE stays undefined, their Kconfig
        # deps silently disable the symbol, and the link fails with undefined
        # __device_dts_ord_<n>. Clone hal_st here, at the west.yml revision,
        # for the same reason hal_nordic is pre-installed.
        "nordicnrf52": {"hal_nordic", "hal_st"},
        "nordicnrf51": {"hal_nordic", "hal_st"},
        "ststm32": {"hal_st", "hal_stm32"},
    }
    required_hal_modules = hal_modules_by_platform.get(platform_name_hint)
    if not required_hal_modules:
        return

    print("Pre-installing Zephyr west dependencies (with retry)...")

    for proj in manifest.get("projects", []):
        name = proj.get("name", "")
        proj_path = proj.get("path", name)

        # Skip tool packages
        if proj_path.startswith("tool") or name.startswith("nrf_hw_"):
            continue

        # Only install HAL packages needed by the selected platform. Core
        # west modules, including cmsis and cmsis_6, are installed normally.
        if name.startswith("hal_") and name not in required_hal_modules:
            continue

        dst = join(pio_dir, proj_path)
        if os.path.isdir(dst):
            continue

        # Build URL
        if "url" in proj:
            proj_url = proj["url"]
            if not proj_url.startswith("http"):
                url_base = remotes.get(
                    proj.get("remote", default_remote), {}
                ).get("url-base", "")
                proj_url = url_base.rstrip("/") + "/" + proj_url.lstrip("/")
        else:
            url_base = remotes.get(
                proj.get("remote", default_remote), {}
            ).get("url-base", "")
            repo_path = proj.get("repo-path", name)
            proj_url = url_base.rstrip("/") + "/" + repo_path + ".git"

        revision = proj.get("revision")
        print(f"Pre-installing: {name}")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        git_clone_with_retry(proj_url, dst, revision)

    print("Pre-install complete.")


# Pre-install west dependencies with retry before platformio-build.py runs
# This ensures they exist when install-deps.py checks, avoiding its
# destructive clean_up() on any single failure.
sys.path.insert(0, join(platform_dir, "builder", "frameworks", "zephyr"))
from modules import git_clone_with_retry, lock_workspace  # noqa: E402

lock_workspace(framework_dir)


# Environment preparation, as data: ordered, one (name, step) row each.
# Adding a step is a one-line diff; the printed [zephyr-prep] tags make
# build logs addressable per step, and each step stays independently
# testable. Steps take no arguments -- everything they need is already in
# module scope (env, framework_dir, ...).
PREP_STEPS = [
    ("west-workspace", lambda: _ensure_minimal_west_workspace(framework_dir)),
    ("west-deps", lambda: _preinstall_west_deps(
        framework_dir, env.subst("$PIOPLATFORM"))),
]

for step_name, step in PREP_STEPS:
    print("[zephyr-prep] %s" % step_name)
    step()


# Modules: every directory under zephyr/modules/ is provisioned through one
# generic path (vendored copy or pinned external clone, gated by its
# pin.yml) and registered via ZEPHYR_EXTRA_MODULES — Zephyr's official
# channel, which reaches sysbuild child images (mcuboot) as well. Adding a
# module = dropping a directory; nothing here changes.
from modules import provision  # noqa: E402

provision(platform_dir, framework_dir, zephyr_board,
          family_id=_family.family_ids[0] if _family.family_ids else "",
          project_dir=env.subst("$PROJECT_DIR"))

SConscript(
    join(framework_dir, "scripts", "platformio", "platformio-build.py"), exports="env")

if _zephyr_platform_override:
    env.Replace(
        PIOPLATFORM=platform_name
    )
