---
name: platformio-development
description: Design, implement, and review XIAO support in Seeed Studio’s PlatformIO platform. Use when adding boards or frameworks, designing interfaces across chip families and SDKs, or changing build, upload or debug behavior.
---

# Develop the XIAO PlatformIO platform

## Product purpose

Give developers one familiar way to use XIAO boards while letting each chip ecosystem evolve independently. As the platform grows, a developer working with one board should have no more to configure, install or troubleshoot because another board was added.

- **One entry point.** Selecting a board and framework in `platformio.ini` should give a working default for supported operations. Keep existing project selections stable and honor supported overrides.
- **Complete board support.** Make the board's distinctive hardware usable. Pin mappings, power sequencing and boot configuration common to applications belong in board support. Leave application policy to the project.
- **Native development.** Preserve the chosen framework's project layout, libraries, configuration model and tools. Developers should be able to apply knowledge and examples from that ecosystem.
- **Predictable operation.** Installation, building, uploading and debugging should select compatible tools, firmware and devices. When a choice is ambiguous, identify what the developer must supply before acting.

## Architecture decision criteria

Compare the current design and each proposed alternative against the same user outcome. Ask three questions.

1. **Ecosystem isolation.** Will adding a chip affect developers using other chips? Trace changes to their package requests, tool versions, build outputs and deployment commands. Check whether a failure in the new ecosystem can block an unrelated project.
2. **Upstream evolvability.** How much of a framework’s internal implementation must maintainers revisit on each upgrade? Identify which undocumented behaviors each integration relies on and what it takes to detect a change that still allows the build to succeed.
3. **User-facing complexity.** How much unrelated work must a developer do to use one board? Walk through first use and routine development. Identify extra downloads, configuration choices, manual steps and troubleshooting that the selected board and operation do not require.

Prefer a design that meets the product need while limiting all three costs. When the trade-offs differ, explain who bears each cost, how often it recurs and what benefit justifies it. For example, automating a manual setup step saves every developer time, but parsing an upstream script may make every framework upgrade harder. Check for a supported way to obtain the same information first.

## Target architecture

Resolve the user's choices once for each project environment and operation. Carry those decisions through package selection, the native build, deployment and debugging. Keep the source of each decision explicit even when different ecosystems represent it differently.

```text
Project selections and overrides + board capabilities and defaults
                             |
              Resolve the supported combination
                             |
        Hardware  +  Framework  +  BSP  +  Deployment
                             |
          Requirements for the requested operation
                             |
             Native build or compatible artifacts
                     /                   \
          Image for the loader       Executable and symbols
          or programming tool        for the debug target
```

The platform owns the user-facing choices and checks that they are compatible. Chip-family routing selects the ecosystem that can serve the target. The ecosystem translates those choices into native tools and conventions. A new chip family should be able to join through that same entry point without changing how existing families build or deploy.

| Responsibility | Decisions it owns | What other parts consume |
| --- | --- | --- |
| Hardware | Product and revision, SoC and architecture, wiring, physical memory and available interfaces | Target capabilities, constraints and board defaults |
| Framework | Programming model, SDK and native build conventions | Supported configuration, build entry and required SDK components |
| Board support package (BSP) | How a particular core or board port exposes that hardware to the framework | Compatible core, startup code, drivers, variants and toolchain requirements |
| Deployment | Bootloader constraints, application region, image format, signing, upload transport and debug probe | Link limits, image requirements, device identity and tool inputs |

**Resolve before acquiring dependencies.** Check the combination against board capabilities. Use board defaults where the project leaves a choice open. If a requested combination is unsupported, explain the conflicting choices before downloading unrelated tools. A chip can support multiple frameworks, a framework can have multiple BSPs, and two revisions can share both while booting different images.

**Let deployment constrain the build.** Derive the usable application region from physical memory and the bootloader's reservations. Feed it to linking, size checks and image generation. Have the uploader and CI consume the artifact intended for that deployment method. Preserve the matching executable and symbols for debugging. Selecting whichever file happens to exist can send a valid image to the wrong consumer.

**Keep costs local.** Derive packages from the chosen combination and operation. A converter can be required for a normal build even when the transport tool is only needed for upload. Check the final package requests after all platform-wide rules run. Keep generated files in the project build directory, reusable downloads in versioned caches and installed SDKs usable by other projects.

## Object-oriented design

Model behaviors that change independently. Prefer composition over a subclass for every combination of chip, SDK and upload tool. Keep differences in values such as pin assignments, flash offsets and USB identities in board data. Introduce an abstraction only when it isolates a real difference in behavior.

| Design question | Pattern | Application |
| --- | --- | --- |
| Which implementation should handle this request? | Factory | Use the resolved target and operation to select and assemble compatible components. A registry can map identifiers to constructors as implementations grow. Keep selection free of downloads, device access and build execution. |
| How can one operation support different algorithms or protocols? | Strategy | Give interchangeable upload strategies a narrow contract. Each declares its tool and image requirements and handles its own transfer and failure behavior. |
| How can a vendor API or SDK change independently? | Adapter | Translate stable platform inputs into native SDK calls, flags and paths. Keep version-specific assumptions and error translation inside the adapter. |
| Which parts can vary separately? | Composition and dependency injection | Pass the selected components to the operation that uses them. Keep mutable project and device state local to that operation, outside shared registries. |

Define each interface from the caller's needs. Make required inputs, outputs, side effects and failure conditions explicit. Use a function for a simple stateless operation. Use inheritance when every implementation can honor the same contract without empty methods or caller-side type checks.

For example, a board supports both USB bootloader upload and probe programming. The factory selects a strategy using the project’s explicit protocol or, if omitted, the board default. Reject an unsupported override before acquiring tools. The strategy’s image requirements guide the native build through the SDK adapter. The selected strategy receives the matching artifact and target device. Adding a programmer should leave the SDK adapter unchanged if it already produces the required artifact. A new USB identity alone should require only board data.

## Decide what to reuse

Prefer the native build and documented extension points. For each remaining XIAO requirement, compare the upgrade work of a local adaptation with the cost of maintaining a separate implementation. A small hook can depend on the order of build steps, the shape of upstream source, a linker symbol or a binary offset. A separate implementation makes Seeed responsible for keeping the duplicated behavior current.

If integration requires an undocumented behavior, isolate it in the integration that needs it. State what must remain true, how to detect an incompatible change before producing or deploying firmware, and when the workaround can be removed.

Share a capability across ecosystems when real consumers agree on its inputs, outputs and failure behavior. For example, a UF2 converter can take a binary, application address and family ID from two unrelated toolchains. USB discovery and volume selection have separate inputs. Sharing conversion leaves each ecosystem free to produce its binary and select its transport independently.

## Evolve the platform one user outcome at a time

Start from a real project or representative example. State what the developer should be able to do and which existing configurations should behave exactly as before. Trace the actual path to the first decision that prevents that outcome.

| Proposed change | Intended reach | Evidence that the boundary holds |
| --- | --- | --- |
| Add a chip family | Its target support, native integration and board definitions | Build and deploy a representative project. Unrelated families retain their tools and can still build if the new vendor’s packages are unavailable. |
| Add a board with a different peripheral | Board definition and any missing driver support | Exercise the peripheral without application workarounds. A sibling board keeps its wiring and defaults. |
| Upgrade a framework | Projects that select it and integrations that depend on its behavior | Recheck assumptions about framework internals against the new version. Exercise the affected operations and compare a project using a different framework. |
| Upgrade one BSP | Projects using that BSP and its compatible dependencies | Build an affected project. Compare another BSP on the same chip or another framework on the same board. |
| Introduce a new bootloader revision | That revision's layout, image generation and deployment | Check image bounds and upload input. The previous revision still produces its original format. |
| Add a vendor programmer | Operations that select that programmer | Compare build and upload requests for the selected protocol, an alternative protocol and an unrelated chip family. |

When the current design mixes responsibilities, separate the decision that needs to vary first. For example, if a new bootloader would require a second copy of a working build flow, supply its layout and image requirements to the existing flow. Check the original board before adding the new revision.

Before implementing a behavior change, use the [validation guidance](references/validation.md) to establish a baseline and choose checks. Distinguish declared support, example coverage, dependency selection, successful builds, uploads and observed device behavior.
