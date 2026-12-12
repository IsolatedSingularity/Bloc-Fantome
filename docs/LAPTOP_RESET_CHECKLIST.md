# Bloc Fantôme laptop-reset recovery

The accepted application is **3.1.0**, with baseline source
`fea9070af391a36ac64b5fbca13722b7f450dfd9`. Development also contains newer
safeguards and unfinished 3.2 changes. Preserve both the accepted application
and the exact dirty development state; do not reset or install a 3.2 candidate.

The October 23 cleanup replaced the obsolete local reset export with the
[cleaned recovery archive and expanded clone](archives/2026-10-23-backup-recovery.md).
Recheck their existence and hashes before relying on them. A copy on C: alone
is not an independent machine-reset backup. Do not recreate a full export when
verified existing content can be reused.

## Required coverage

| Class | Recovery requirement |
| --- | --- |
| Unique inputs | Private/ignored Assets, licensed fonts, original media and archives, Sounds, reference collections, authoring material, local workflow files, `night.png`, and unfinished/untracked source. Preserve canonical bytes once. |
| Git source and history | Accepted 3.1 source, current development refs and working changes. Reuse verified history, supplement only missing objects/refs, and overlay dirty files. Do not copy both raw history and a full bundle. |
| Personal data | Root and `Code/saves`, autosaves and rolling personal backups, hidden settings, installed saves/screenshots/configuration, and any external Save As destinations. Personal save backups are not disposable QA archives. |
| Installed application | Preserve the accepted 3.1 executable, its runtime inputs, user data and Start Menu configuration; retain one useful accepted installer. Deduplicate matching bytes against canonical inputs. |
| Original inputs under QA | Preserve reviewed original capture worlds, tutorial recordings, opening audio/rig inputs and any unique user data. A `.qa` location does not make originals disposable. |
| QA evidence | Retain necessary acceptance measurements and receipts. Omit redundant renders, verification extractions and historical package copies from a new export. |
| Regenerable output | Exclude environments, dependency/interpreter caches, derived world caches, prepared tutorials and build intermediates. Retain dependency versions and rebuild instructions. |
| Previous backups and other projects | Leave existing archives intact; do not back them up again. Horror Audio and other neighboring repositories are separate scope unless particular indispensable files are explicitly identified. |

Record junction targets without traversing repeated asset links. Verify that
canonical targets are actually covered. Inspect any unresolved links, unclassified
owner files and possible secrets before claiming complete recovery. Credentials,
if present, need the owner's private secure backup route.

## Gates before a reset

1. Close the application, inventory current inputs and compare them to the existing
   independent recovery manifest. Record changed/missing files and required bytes.
2. Measure all project disposable QA, including external scratch, worktrees and
   caches, before and after work. The aggregate limit is **5 GiB**; unique inputs
   and saves are not disposable. Read errors are HOLD. No automatic deletion.
3. Obtain owner approval of the exact export/supplement, destination, extra space
   and any cleanup. Never silently replace an existing backup or create another
   full verification extraction. See [the recovery workflow](engineering/RESET_RECOVERY.md).
4. Hash-verify the independent copy and perform an isolated restoration rehearsal.
   Check Git connectivity/refs, private assets, settings and every personal save.
   Use isolated test configuration and save copies, preserving current originals.
5. On the new machine, restore matching 3.1 inputs and user data without overwriting
   newer files. If installing, use the accepted complete 3.1 installer, then verify
   Start Menu target, icon, working directory and launch version. Open a personal
   build and save a separate copy. Check opening, tutorial, Dimensions and World Map.
6. Rebuild Python 3.12 dependencies from the requirement files when source development
   is needed. Distinguish source tests, frozen runtime, visual inspection and actual
   human audio/keyboard/Snap checks. A passing source suite alone is insufficient.

Do not reset while recovery coverage, independent readback or restoration remains
HOLD. The 3.2 performance/refactoring pass resumes only after its recovery gate.
That gate has passed for the pre-development snapshot. Later candidate edits on
C: require a verified refresh of the same approved N: supplement before a reset;
the prior recovery verification does not automatically cover newer changes.
