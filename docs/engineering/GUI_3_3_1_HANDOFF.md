# GUI 3.3.1 handoff

Local release completed on 2026-11-04. Changes remain unstaged and uncommitted.

The Library opens directly into Biomes, Structures, and Saved Builds. Biomes and
Structures filter by dimension and show actual game captures. Structure scenes
open their bundled world data; placeable pieces remain explicitly labeled.
The World controls have continuous matte faces and finite state transitions.
Skyboxes default off, shrink precedes grow, the tutorial question mark sits
beside Settings, Save lives in Menu, and Menu/Settings show 3.3.1. The existing
opening and closing artwork remains; closing retains its window controls.

## Verification and delivery

- Full suite: **713 passed**. Focused final checks: **61 passed**.
- Source and Windows packaged visual matrices cover 960×640 at 150% text,
  1200×800 at 100%, and 1920×1080 at 125%.
- Packaged and root EXE probes opened the actual End City scene, 99,237 blocks.
- Live Start Menu launch showed 3.3.1 in Menu and Settings, direct real-content
  galleries, and a title bar throughout the actual closing animation. Exit: 0.
- Root and installed EXEs match SHA-256
  `f71295846cdcf298ebe35a314c40fc8da6dd1ee35fb04372e487583eb4cacf9f`.
  Executable size: 282,087,751 bytes. Shortcut target, working directory, and
  icon were checked. The verified 3.3.0 installer remains available for rollback.
- Evidence: `.qa/gui-3.3.1/release-tests.txt`, `source/result.json`,
  `packaged/result.json`, `root-smoke/result.json`, `installed.json`,
  `native-smoke.json`, and `storage-final.json` under the same QA directory.

## Separate GUI Lab

The sibling `../Bloc-Fantome-GUI-Lab` contains three BAT launchers: Workbench,
Studio, and Field Console. These are interactive UI skeletons with distinct
layouts, materials, typography, and original locally generated sound cues.
They read existing game assets and are excluded from the application archive.
Six layouts and all category/dimension combinations passed automated interaction,
focus, preview, menu, and sound-envelope checks. All three BAT launchers opened
the intended native windows; all three cues completed playback on the Windows
default device. Native manual prototype interaction was not completed because
Computer Use's app-access approval timed out. No subjective listening verdict
is claimed. Screenshots and design records are in the Lab folder.

## Preservation and cleanup

Cleanup removed 1,470,374,383 bytes of disposable QA/build output. The final
storage receipt includes the existing historical unreadable-file allowance.
All six pre-existing modified owner files remain unchanged. Seven settings
files were checked; only the requested skyboxes-off preference changed.
Forty-five recorded save files match their original hashes. QA autosave rotation
removed two old backups, which were restored byte-for-byte from the existing
recovery archive. The installed autosave was recovered from its retained paired
18:14 backup, written from the same world snapshot. Its original compressed
bytes are not preserved. Details and the retained QA copies are in
`preservation-final.json` and `qa-save-rotation-recovery.zip`.
