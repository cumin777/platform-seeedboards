"""Seeed adaptation around the locked pioarduino build graph."""
import importlib.util
import json
import os
import sys
from os.path import join
from SCons.Script import COMMAND_LINE_TARGETS, Import

Import("env")
from families import resolve_board_family
from families.upstream import upstream_dir

board = env.BoardConfig()
family = resolve_board_family(board, board.id)
host = family.host_dir()
env["ENV"]["SEEED_PLATFORM_DIR"] = host
uf2_config = board.get("upload.uf2", {})
upload_protocol = env.subst("$UPLOAD_PROTOCOL")
uf2_upload = upload_protocol == "uf2"
uf2_build = bool(uf2_config) and (uf2_upload or "uf2" in COMMAND_LINE_TARGETS)
if uf2_config:
    default_partitions = join(host, uf2_config["partition_table"])
    board.manifest["build"].setdefault("partitions", default_partitions)
if uf2_upload:
    # Keep the UART adapter explicitly selected by the user.
    env.Replace(UPLOAD_PROTOCOL="custom", UPLOADCMD=(
        '"$PYTHONEXE" "%s" "$BUILD_DIR/${PROGNAME}.uf2" --port "${UPLOAD_PORT}" $UPLOAD_FLAGS'
        % join(host, "builder", "families", "espressif", "uf2_upload.py")))
    if any(t in COMMAND_LINE_TARGETS for t in
           ("erase", "erase_upload", "uploadfs", "uploadfsota", "download_fs")):
        raise ValueError("UF2 supports application upload only")

env.SConscript(join(upstream_dir(family), "builder", "main.py"), exports="env")
# Preserve the installed TinyUF2 base for ROM and OpenOCD app uploads.
if uf2_config:
    extra_images = env.get("FLASH_EXTRA_IMAGES", [])
    if upload_protocol == "esptool" and "uploadfs" not in COMMAND_LINE_TARGETS:
        if extra_images:
            env.Replace(UPLOADERFLAGS=env["UPLOADERFLAGS"][:-2 * len(extra_images)])
    elif upload_protocol in board.get("debug.tools", {}) and "uploadfs" not in COMMAND_LINE_TARGETS:
        base_commands = {
            "program_esp {%s} %s verify" % (str(path).replace("\\", "/"), offset)
            for offset, path in extra_images
        }
        flags = env.get("UPLOADERFLAGS", [])
        filtered = []
        index = 0
        while index < len(flags):
            if (flags[index] == "-c" and index + 1 < len(flags)
                    and flags[index + 1] in base_commands):
                index += 2
            else:
                filtered.append(flags[index])
                index += 1
        env.Replace(UPLOADERFLAGS=filtered)
    env["INTEGRATION_EXTRA_DATA"].update(flash_images=[], uf2_app_only=True)
if uf2_build:
    sys.path.insert(0, join(host, "builder", "tools"))
    import uf2_targets
    binary = env.File(join("$BUILD_DIR", "${PROGNAME}.bin"))
    partitions = env.File(join("$BUILD_DIR", "partitions.bin"))

    def check_application(source, target, env):
        if os.path.getsize(str(binary)) > int(board.get("upload.maximum_size")):
            raise ValueError("Application exceeds the TinyUF2 slot size")
        framework = env.PioPlatform().get_package_dir("framework-espidf")
        spec = importlib.util.spec_from_file_location(
            "seeed_partition_check", join(framework, "components", "partition_table", "gen_esp32part.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with open(default_partitions, encoding="utf-8") as stream:
            expected = module.PartitionTable.from_csv(stream.read()).to_binary()
        with open(str(partitions), "rb") as stream:
            actual = stream.read()
        if actual != expected:
            raise ValueError("UF2 requires the partition layout of the installed TinyUF2 base")
        with open(env.subst("$BUILD_DIR/config/sdkconfig.json"), encoding="utf-8") as stream:
            config = json.load(stream)
        if int(str(config["PARTITION_TABLE_OFFSET"]), 0) != 0x8000:
            raise ValueError("UF2 requires the installed partition table at 0x8000")
        if config.get("SECURE_BOOT") or config.get("SECURE_FLASH_ENC_ENABLED"):
            raise ValueError("This TinyUF2 path requires an unencrypted application without secure boot")

    image = uf2_targets.add_image(env, board, binary, host)
    env.Depends(image, partitions)
    env.AddPreAction(image, check_application)
    env.Depends(env.Alias("buildprog"), image)
    if uf2_upload:
        env.Depends(env.Alias("upload"), image)
