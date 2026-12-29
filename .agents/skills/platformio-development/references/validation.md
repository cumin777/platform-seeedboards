# Verify the product behavior

## Check the architectural trade-offs

- **Ecosystem isolation.** Compare an unrelated project's final dependencies and commands before and after the change. If a new vendor dependency can fail during setup, check whether the unrelated project still works when that dependency is unavailable.
- **Upstream evolvability.** Compare the old and candidate versions wherever the integration relies on undocumented behavior. Identify which consumers would fail or silently produce different output. Exercise the observable result, such as the expanded command or the image layout. If upstream now provides the capability, verify the affected project without the workaround.
- **User-facing complexity.** Compare the same board before and after the change, both on a clean setup and on a repeat build. Record any new downloads, settings, manual actions or persistent environment changes and identify which requested capability needs each one.

## Compare the affected project with a control

Choose a project that exercises the requested capability and one that should remain unchanged. Vary one relevant choice at a time. For shared code, include independent consumers in different ecosystems. Hold the host, PlatformIO Core version and unrelated inputs constant.

- **Board or BSP.** Inspect the resolved target, core, configuration, linker layout and firmware. Use an example that actually exercises the peripheral. A generic example can establish build compatibility while leaving the feature unverified.
- **Dependencies.** Compare the names, versions and sources the package manager finally requests for plain build and upload separately. Include supported overrides. A warm cache can hide new downloads. If using a simulation, distinguish requested packages from successful installations.
- **Deployment.** Trace the generated image to the expanded upload command and selected device. Check ambiguous device selection and the behavior of explicit overrides. For debugging verify the executable, symbols, server, probe and target.
- **Shared environment.** Compare installed SDK content before and after the build process exits. Build another project against the same cache. When changing recovery or locking, exercise interruption or concurrent use in isolation.
- **CI.** Compare declared board and framework combinations with effective example environments, workflow triggers and jobs that ran. Check the collected image against its intended installation method, including when several formats coexist.

## Reproduce the build from the intended source

For implementation that changes platform behavior, establish the fork URL, stable feature branch, local checkout, sample directory and PlatformIO environment before editing. Record the starting revision and effective project settings. Reproduce a defect under the original conditions.

Temporarily select the fork in the target environment, for example `platform = https://github.com/<owner>/platform-seeedboards.git#<branch>`. Keep this reference stable during iteration to avoid creating additional platform cache entries. Preserve inherited options and project overrides.

Use the same PlatformIO installation as the build. Set `SAMPLE` to the project directory and `PIOENV` to the environment name. If the platform is missing, bootstrap it once with `pio pkg install -d "$SAMPLE" -e "$PIOENV"`.

```sh
pio system info
pio pkg list -d "$SAMPLE" -e "$PIOENV" --only-platforms -v
```

Record the exact selected platform directory. Make changes in the checkout. For local iteration, synchronize the changed platform files to that one verified development copy before building. Include additions, removals and renames. Preserve unrelated files, package metadata, installed SDKs and other platform copies. Avoid `pio pkg update` during comparisons because it changes the baseline.

```sh
pio run -d "$SAMPLE" -e "$PIOENV" -t clean
pio run -d "$SAMPLE" -e "$PIOENV" -v
```

Check which sources and tools ran. For an incremental build defect, also reproduce the original sequence without cleaning between the relevant steps.

For fork acceptance, build from a fresh resolution of the intended fork revision without local synchronization. Confirm the resolved revision. If unavailable, report the local result and leave fork acceptance unverified. Restore temporary project overrides after verification, including after a failed check.
