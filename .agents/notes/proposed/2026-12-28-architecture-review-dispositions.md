# Architecture Review Issue Dispositions

Status: proposed

## Context

The architecture review provided for this task identified five concerns across package selection, family-specific configuration, upstream adaptation, development-environment ownership, and validation coverage. This note records the current disposition so follow-up changes stay tied to concrete behavior and do not introduce cross-family abstractions without multiple real consumers.

## Proposal

1. **Uploader dependency isolation — accept and implement locally.** PlatformIO Core marks every package declared with `type: uploader` as required for upload targets. Keep Core's behavior, then restore the family-selected uploader set after Core's final configuration pass. This is a small platform-level compatibility adjustment, preserves existing family selection, and has a regression test for the final package declarations.

2. **ESP32 framework dependency selection — fix in the Espressif family.** Do not add a platform-wide framework/BSP/tool model. The Espressif family will require Arduino framework packages for Arduino builds, while pure ESP-IDF builds leave them optional. Preserve the Arduino framework package for the `espota` upload path because the locked upstream generic builder locates `espota.py` there. Require the Arduino libraries and C2/C61 Arduino skeleton packages only for Arduino builds. This addresses an observed unnecessary dependency without changing upstream ownership or framework routing.

3. **BSP representation — defer a cross-family abstraction.** The current consumers are family-specific. Nordic reads `build.bsp.name` to choose its nRF52840 Arduino BSP, while other families follow their upstream platform's own fields and build flow. A second PlatformIO-owned BSP field would duplicate upstream metadata without a shared consumer. Revisit only when at least two families need the same BSP decision and can use one common behavior.

4. **Tool, bootloader, and deployment layers — keep family-owned for now.** The nRF54LM20A bootloader/upload distinction is currently a single family-specific case. Keep its selection with the Nordic family and board metadata. Do not create a general deployment abstraction until another real board needs the same semantics and behavior.

5. **Upstream coupling and validation coverage — track concrete failures separately.** The review identifies different coupling risks, including argument adaptation, binary rewriting, and SDK changes. These do not yet establish one common mechanism to replace. Address each when an upstream change or reproducible failure requires it, with a family-level regression check. ESP-IDF example/CI coverage remains a follow-up because it is declared product support without current example coverage, but it is not required to correct this package-selection defect.

## Alternatives considered

- **One normalized framework/BSP/tool schema across all chip families.** Declined for now because the fields do not feed a common compiler or package-selection path. Each family hands off to its upstream build flow or local family implementation, so a shared schema would add translation and maintenance without shared behavior.
- **Generalize every observed upstream adaptation into a common compatibility layer.** Deferred because the reported cases have distinct causes and consumers. A common layer should follow demonstrated reuse rather than precede it.
- **Remove the Arduino framework package from all ESP-IDF configurations.** Not selected because the locked upstream `espota` upload route still uses the Arduino framework directory. The narrower rule retains that case and avoids requiring Arduino libraries for pure ESP-IDF builds.

## Consequences

- For upload and program targets, keep the selected probe's uploader from `debug.tools` alongside family requirements. A plain upload also needs that server package on a fresh host. Protocols without a debug server stay family-owned, including Nordic SAM-BA and its BOSSA package.
- Existing upstream board fields remain authoritative where a family already consumes them.
- New shared abstractions need multiple real consumers with matching semantics, not merely similarly named fields.
- A future ESP-IDF CI/example addition can validate product coverage independently from the local dependency-selection fix.

## Validation

- For uploader isolation, verify the final package declarations after `configure_default_packages()` for upload targets. Compile-target declarations remain unchanged because Core only performs the global uploader sweep for upload/program targets.
- For the Espressif change, verify pure ESP-IDF leaves Arduino-only packages optional, Arduino keeps its framework packages required, and ESP OTA retains the Arduino framework package.
- Do not claim hardware validation unless an actual board upload is performed.

## Related files

- `platform.py`
- `families/espressif.py`
- `families/nordic.py`
- `platform.json`
- `tests/test_uploader_package_selection.py`
