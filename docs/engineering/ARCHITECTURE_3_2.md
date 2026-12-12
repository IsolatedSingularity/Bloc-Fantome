# 3.2 architecture, recovery and performance

## Release delivery contract

3.2 covers both measured performance and moderate
monolithic-app refactoring. 3.1 is owner-accepted. Preserve its source, root EXE,
complete installation, settings and private inputs as the next rollback baseline.
An accepted 3.2 release must update main, its version tag, version resources,
changelog and relevant documentation, then rebuild the root `BlocFantome.exe`,
upgrade the installed executable and verify the actual Start Menu application,
running identity, basic gameplay and matching release source. A package only
under `.qa` is a review build, not a completed release.

Status: implementation authorized, 23 October 2026, from accepted 3.1 commit
`fea9070af391a36ac64b5fbca13722b7f450dfd9` on `development`. Keep main, root EXE
and the installation at accepted 3.1 pending final candidate approval.
No 3.2 extraction or renderer optimization is implemented in 3.1. Accepted behavior
comes from 3.0 commit `46324ef4`, current regression contracts and actual renders.
`References/REFACTOR_IMPLEMENTATION_PLAN.md` is historical research, not a spec.

## Current ownership and coupling

An AST inventory of the accepted composition root finds 22,684 lines, 1,121,036
working-file bytes, 339 application methods and 437 distinct directly assigned
`self` fields. These are descriptive counts, not reduction targets.

| Area | Current owner and dependency | Proposed boundary |
| --- | --- | --- |
| Stable identities | `domain/blocks.py`, `domain/block_catalog.py`, `domain/dimensions.py`, `domain/structures.py`; compatibility exports in `blocFantome.py` and `constants.py` | Retain canonical enum/class identities and constructor-injected `WorldCatalog`; move catalog data only after import contracts pass |
| World state | `engine/world.py`, `world_snapshot.py`, `undo.py`, lighting/redstone/fluid modules | Retain; a document session owns world, revision, generation, path and dirty state together |
| Persistence | `build_io.py`, `save_job.py`, `settings_io.py`; application owns dialogs, save executor and completion | Small save coordinator taking immutable snapshot and explicit document token; no UI imports in serializer |
| Loading | `WorldLoadingAppMixin`, `_stageBiomeScene`, `_readBuildFile`, `_applyStagedBuild`; one world executor | Load coordinator owns cancellation/generation, staged results and pending work; main-thread adapter owns application and SDL mutations |
| Rendering | `engine/renderer.py` owns projection; application `_renderWorld` owns visible traversal, composition, surfaces and invalidation | World-view composer with explicit world revision, camera and view options; retain renderer and global painter order |
| Assets | 4,279-line `AssetManager`, 82 methods, 113 assigned fields; sprite recipes and sound loading share lifetime | Extract texture/sprite service first, then audio assets separately; explicit byte budgets and invalidation rules |
| Audio | `engine/audio.py`, `audio_decode.py`, channel router, `ui/feedback.py`, `opening_audio.py`; app orchestrates dimension/session policies | Keep existing controllers; one session owner for channels, queued preparation and shutdown |
| UI/input | `ui/workshop*`, library/preview/browser/settings/chrome/lifecycle modules; app keyboard/mouse dispatch retains legacy paths | Explicit action adapter and modal/input owner; preserve hitboxes, priorities, focus and release consumption |
| Tutorial/opening/map/lab | Existing `ui/tutorial.py`, opening modules, map preparation/transition, engine map/lab | Session adapters for capture/restore of editor state; no cross-session mutation of the live document |
| Paths/build | `runtime_paths.py`, build scripts and native receipt | Retain single source/frozen path authority; explicit private-input manifest |

`_handleKeyDown` is 513 lines, `_renderWorld` 452, `_onTutorialStepChange` 345,
`_renderPanel` 543 and initialization 665. World, document state, camera, lighting
and transient UI fields cross these boundaries. `tooltipText`/`tooltipTimer` have
81/77 assignment sites. Avoid moving these methods into mixins that continue to
read the entire application object; that changes location without ownership.

`_LegacyTutorialScreen` is still inherited by `TutorialScreen`, and is not dead.
Definition-only `_legacy_createEndPortalBlock`, `_legacy_createFireBlock`,
`_legacy_createMatrixBlock`, `_legacyUpdateHoveredCell`, `_legacyLoadBuilding` and
`_legacyLoadBuildingFromPath` are removal candidates. Before removing each, check
dynamic dispatch, public imports, diagnostic hooks and source/frozen behavior.
The earlier duplicate enum, World and renderer definitions were already removed;
do not redo that completed work.

## Stages and rollback points

Execution order superseding the original extraction-first sequence below:

0. Complete the [private reset export and isolated restoration rehearsal](RESET_RECOVERY.md).
   Inventory all ignored/untracked and relevant external inputs, retain private
   originals, verify copied bytes and fresh-clone runtime recovery. Explicitly
   retain off-device transfer as an owner acceptance requirement.
1. Freeze 3.1 contracts and measure complete final-frame latency first. Profile
   the four prescribed scenes before changing production code, then address
   demonstrated low-risk traversal, allocation, invalidation or preparation costs.
   Alternate baseline/candidate runs and require deterministic image equivalence.
2. Use measured ownership boundaries to extract document/save coordination,
   asynchronous load/session ownership and world-view composition. Asset services
   follow only where they improve ownership; avoid whole-app-dependent mixins.
3. Complete source/frozen, persistence/concurrency, rendered and sustained resource
   validation. Publish a review candidate with explicit missed targets and holds.
   Promotion, tagging, root replacement and installation require final acceptance.

The original boundary descriptions below remain design guidance, not a requirement
to postpone performance until all preceding extractions are finished.

1. **Freeze contracts and measurement.** Record the accepted 3.1 source/package
   hashes, native/fallback identity, deterministic images, source/cache semantics,
   save v1-v5 corpus and input/action traces. No production behavior changes.
2. **Document/save ownership.** Introduce one document token and a narrow save
   coordinator, retaining application compatibility methods. Test edits during
   save, Save As, cancelled dialogs, autosave/manual interleaving, failure/retry,
   backup rotation, dirty exit and shutdown. Roll back this adapter independently.
3. **Load/session ownership.** Extract generation/cancellation ownership using the
   existing immutable staging layer. Reproduce stale completions after edits,
   resize, dimension change and tutorial/map/lab entry/exit. Verify worker drain
   before SDL teardown and restore exact camera/world/undo/sky state. Keep one
   scheduler per workload, not an executor per scene.
4. **Texture/sprite ownership.** Move a coherent asset family behind a narrow
   interface; retain names used by the app and tests. Compare exact sprite RGBA,
   animated frames, lighting, transparency, cube projection and bounded caches.
   Keep original textures and native-size fonts unchanged. Roll back by family.
5. **World composition and measured performance.** Extract composition only after
   camera/edit/load profiles locate costs. Preserve global painter order and
   atomic visible updates. Integrate one optimization at a time with randomized
   execution order and alternating baseline/candidate measurements.
6. **Input/UI adapters and dead paths.** Remove verified unreachable implementations
   after new owners are stable. Keep public `blocFantome` exports, data identities,
   CLI diagnostics, save format and source/frozen paths compatible. Run rendered
   comparisons and real Windows interaction checks before accepting each removal.

Each stage is a separately reviewable change on development with a recoverable
source snapshot and isolated executable. Failed equivalence or owner-visible
regressions revert that stage; do not rewrite history or relax the acceptance
criteria. Full tests and the two visual scripts gate rendering/geometry changes.

## Performance protocol

Existing accepted measurements identify complete camera repaints, exact zoom,
large-world editing, loading and snapshot capture as targets. The final 3.0
matched profile measured Ocean Monument pan near 378 ms and edits near 122 ms,
with Trial Chamber pan reaching 759 ms. These are historical machine-specific
observations. Current 3.1 evidence distinguishes clean measurements from runs
contending with QA/archive work; do not call contention a regression.

The isolated 3.1 matched-method trace at 1200x800 confirms equal final RGBA on
four worlds. Current complete repaint medians include Trial Chamber pan 191 ms
and zoom 288 ms; Ocean Monument pan 136 ms and edit repaint 44 ms. A settled Fit
view and shared current dependencies make these different from historical 3.0
traces, not evidence of acceleration. Visible-plan traversal/rounding remains a
measured profile cost. See the [3.1 report](CONSOLIDATION_3_1.md) for methodology,
resource trace and limitations; preserve full OS-input-to-visible timing as a
separate 3.2 acceptance measurement.

Use Ancient City, Trial Chamber, Ocean Monument and a small ordinary scene at
1200x800, plus 960x640 and 1920x1080 checks. Record Python/Pygame, CPU/GPU, native
backend, display driver/DPI, cache state, scene hashes, block counts and memory.
Warm each path, alternate order, collect at least five repetitions. Measure:

- Load: disk/hash/decode/staging, main-thread apply, first complete visible frame.
- Camera: event receipt to final correct frame for pan, zoom, rotation and Fit;
  include all incremental frames, not only a cached overview or first batch.
- Edit: real input hit test, changed cell, undo bookkeeping, invalidation, final
  RGBA and persisted result. Handler-only latency is insufficient.
- Caches: retained surface/sprite/previews, source versus derived world data,
  invalidation reason, disk eviction, decoded audio bytes and working set.
- Sustained behavior: repeated scene/session changes, full music transitions and
  ten-minute-or-longer RSS/thread/handle traces after warmup; report spikes and
  retained allocations separately from leaks.

Retain the existing targets: cached load <=1,000 ms, stable full-frame p95 <16.7 ms,
cold rebuild <100 ms, Fit plus exact frame <250 ms. Report failing targets as HOLD;
do not substitute lower-fidelity frames, smaller worlds or weaker tolerances.
Potential experiments include revision-scoped visible plans, reducing repeated
Python traversal/allocation, separating camera versus sprite invalidation and
bounded cache admission. Chunk composition requires a painter-order equivalence
proof. No GPU rewrite or speculative renderer replacement is implied.

## Candidate implementation, 23 October 2026

The recovery gate passed before development. The independent N: base and bounded
supplement preserve that pre-development state. The owner may disconnect N:;
ongoing validation uses C: only. Refreshing the same supplement with the final
candidate source requires reconnecting N:. Do not describe newer local edits as
independently backed up until that refresh is hash-verified.

`engine/world_view.py` owns revision-scoped coordinate arrays and one fixed
projection batch, sharing an 8 MiB retention budget. Vectorized visibility keeps
nearest-even pixel rounding and global painter order, with scalar fallback for
unsafe coordinates. Selection traverses segmented draw orders once. Incremental
camera rendering reuses the remainder of a projected batch rather than projecting
overlapping 8,192-cell ranges each frame. Keys include the actual camera offsets,
not just the broader culling anchor. Rasterization and atomic final-frame
presentation remain in the established renderer.

Connected-glass lookup uses the world's canonical glass-position index. Repaint
sprite reuse includes neighbor mask, original material and terrain transparency;
lighting and horror paths retain per-cell evaluation. Shell glass still respects
the original material's X-Ray alpha. An attempted change to the batch coordinate
extraction slowed Ocean Monument and was reverted after isolated comparison.

`SaveCoordinator` in `engine/save_job.py` owns the existing single worker and one
pending immutable save transaction. Document identity/generation checks prevent
stale completion from claiming a replacement document. The application retains
capture, dialogs, policy and presentation; compatibility accessors delegate to
the coordinator without duplicate state. Broader load/session and asset-service
extractions remain proposals, not changes bundled into this candidate.

Measurements use alternating accepted 3.1 renderer methods and candidate methods
with shared unchanged dependencies, assets and event handlers. Each variant must
produce its own world surface. Synthetic SDL events exercise real application
handlers through the final complete SDL presentation. This is not physical-input
or display-scanout latency, independent-process memory comparison, or an OS-cold
disk benchmark. Profiling changes the number of 8 ms incremental frames, so
profiled wall times are not used for speedup claims.

### Measured rendering results

Five measured alternating pairs after warmup at 1200x800, median milliseconds
(accepted 3.1 method to candidate). Small-world interaction medians remain within
about 1 ms of baseline. All paired world-surface RGBA comparisons passed across
the four scenes at 960x640, 1200x800 and 1920x1080.

| World | Pan | Zoom | Rotation | Placement |
| --- | ---: | ---: | ---: | ---: |
| Trial Chamber, 181,697 cells | 294.0 to 204.6 | 715.1 to 418.3 | 827.9 to 477.4 | 297.8 to 206.2 |
| Ocean Monument, 989,663 cells | 231.7 to 272.6 | 687.2 to 638.8 | 749.3 to 683.8 | 83.5 to 86.9 |
| Ancient City, 153,520 cells | 161.1 to 154.1 | 374.3 to 330.0 | 407.3 to 362.2 | 160.1 to 169.6 |

The Ocean pan regression in the long primary load sequence remains recorded.
It did not reproduce at the other sizes or in a fresh eight-pair isolation:
175.1 to 176.9 ms, equal pixels; swapping visibility or raster paths did not
identify a clear cause. This is uncertainty, not proof that the negative result
was invalid. Ancient City placement/removal/undo medians regressed about 6-7%.
Trial undo median improved, but its primary p95 rose from 314.8 to 326.8 ms.
The five-sample action p95 is the observed maximum, not a precise population tail.

Settled full-render/presentation p95 spans 2.47-13.43 ms across the matrix. These
figures exclude simulation/update work. Warm return-to-Fit medians at 1200x800
are 11-30 ms. Large-world cold rebuilds remain 153-210 ms and cached loads
2.6-10.3 seconds: the existing 100 ms and 1 second targets remain **HOLD**.
Application-cold loads are 5.4-10.0 seconds; OS file caches were not flushed.
A separate Ocean profile made seven projection calls for 41 incremental batch
requests, confirming reuse without treating profiled wall time as a speedup.

Environment: Ryzen AI 7 350, Radeon 860M driver 32.0.22032.3003, Balanced power
scheme, Windows SDL driver at 120 DPI, Python 3.12.10, Pygame 2.6.1 and NumPy
2.4.6. Exact source/harness/scene hashes, samples, resource observations and
before/after storage measurements are in the existing private
`.qa/recovery-3.2/performance-*/results.json` and `ocean-pan/results.json`.

### Source and visual validation

691 distinct source tests passed across the complete run and targeted reruns.
The private harness needed SDL/mixer reinitialization and real settings writes
inside isolated paths; the new projection test also needed to restore its shared
camera fixture. No production behavior or acceptance tolerance was changed to
resolve these validation failures. The original failed reports and subsequent
passing XML are retained under `candidate-validation`, with coverage reconciled
in `storage-recovery.json`. The prepared tutorial bundle was regenerated once
and validated against its source fingerprint.

Both visual scripts completed. Nine selected images were inspected, including
large-world detail, the editor/library, 150% text at 960x640, the minimized tutorial,
World Map and Redstone Lab. The Lab heading is partly covered by the existing
native title bar at FHD. Its UI and window-chrome source match accepted 3.1;
this remains a documented baseline limitation, not a silently approved visual fix.

The real application loop completed an 803.5-second soak, including 600 seconds
after warmup, four repeated scenes, 16 World Map returns and 11 observed music
tracks. Event/update/render p95 was 9.47 ms for the small world, 3.73 ms for Trial,
6.19 ms for Ocean and 4.07 ms for Ancient City. These exclude the 60 Hz limiter;
transition/action outliers reached 5.26 seconds and remain a responsiveness limit.
Post-warmup RSS varied from 1.76 to 2.71 GiB with scene changes, handles from
459 to 466, and Python threads stayed at four. Like-scene observations across
three cycles showed no sustained growth; this short run does not prove absence
of leaks. The bounded geometry cache stayed below 1.76 MiB in this sequence.
SDL closed on shutdown. Music activity was observed through the system-default
audio driver, without claiming human listening or physical-input verification.
Evidence: `candidate-soak/results.json` under the existing private QA directory.

### Isolated review executable

One review executable is retained at
`.qa/recovery-3.2/candidate/BlocFantome-3.2-review.exe` (282,018,028 bytes,
SHA-256 `a083fd7ac15a440668c5c62c02c8636bb115f7c1b69405cffd5cc4a5721e6695`).
It contains the candidate code but deliberately retains accepted 3.1 version
metadata until release authorization. It uses the existing local private Assets
through a junction; this is not a standalone distribution or installed release.

Source/native, source/Python, packaged/native and packaged/Python probes passed
boot, save/reload with exact blocks and bounds, error/cancel behavior, World Map,
encounter Escape/WGL cleanup, Trial Chamber load/Fit/zoom and shutdown. All four
Trial world-surface hashes matched. The archive contains both extracted services;
native DLL provenance and prepared tutorial fingerprints were checked. Four
selected packaged captures were inspected; the map capture records its transition
cover, while the separate visual matrix covers the settled World Map. The probes
are hidden and synthetic, not manual keyboard/mouse or listening acceptance.

Recovery on N: passed before development, including private inputs, settings,
saves, executable launch and Git history. Its supplement is 78,463,397 bytes,
within the approved 80 MiB. Seven historical backups were tested using one reused
conversion output; no seven-copy backup set or converted saves were retained.
N: dependencies were detached for safe ejection. Newer candidate edits remain on
C: and need a refresh of that same supplement before machine-reset protection
can be claimed for this candidate. Duplicate QA, caches, verification extractions,
backups-of-backups and unrelated repositories remain excluded from recovery.

No additional owner cleanup is authorized or needed for this review. Historical
QA is preserved except the exact approved obsolete inventory. Any later removal
needs its own reviewed scope. Source remains unstaged on `development`; root and
installed 3.1, owner saves/settings and `night.png` remain hash-identical. No
installation, release, branch, commit or publication was performed.

Storage checkpoints for the final performance/validation/build sequence: aggregate
disposable QA rose from 4,567,999,932 to 4,862,005,210 bytes (4.254 to 4.528 GiB),
including the one review executable. C: free space changed from 432,546,553,856
to 431,742,410,752 bytes (402.840 to 402.091 GiB); unrelated system activity also
affects drive free space. Every substantial stage passed a fresh elevated budget
check with zero unreadable paths. The highest before/after checkpoint was
4.795 GiB during build; stage-baseline plus monitored temporary growth peaked at
4.915 GiB during packaged launch. Temporary build work and one-file extractions
were removed. Final report/receipt edits add only a few KiB. Exact checkpoints,
reservations and monitored growth are in `candidate/receipt.json`.

## Reference collections

Keep `Game Reference`, `WorldBuilder Reference` and `Redstone Reference` physically
unchanged in 3.1. `export_biome_catalog.py`, `capture_biome_world.py` and
`capture_scene_regions.py` depend on the Java corpus; map template/sprite builders
depend on WorldBuilder. The biome catalog stores Java source provenance strings.
`test_biomes.py` and `test_redstone_lab.py` have optional local-reference checks;
`check_local_assets.py` inventories all three. Runtime reads exported Assets/Code
data, not a consolidated reference folder.

A future migration first inventories path consumers and hashes every source,
then introduces configurable roots with current defaults, tests both layouts,
copies and verifies a separate destination, and proves regeneration equivalence.
Only then switch defaults. Keep old paths and a rollback mapping through an
accepted release; never treat a same-disk copy as an independent backup.
