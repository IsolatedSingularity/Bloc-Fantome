# Storage cleanup, October 23, 2026

The owner approved the exact local deletion plan, then requested an updated
Naminé Clones archive and an expanded current recovery folder.

The completed laptop removals total 160,271,886,967 logical bytes
(149.265 GiB): 45.365 GiB of QA/build outputs,
48.588 GiB of reset-export payload, and
55.311 GiB in two obsolete Codex backup work
folders. The file receipts are local under `.qa/disk-audit-20261023/`.

All 16,513 retained QA manifest entries were checked after deletion. The asset
preflight reports zero missing required paths. The protected application,
owner-data and source hashes matched their pre-cleanup values. No game code,
saves, settings, installed app or Start Menu shortcuts were replaced.

The two old laptop QMB ZIPs were identical. One older snapshot was copied to
Naminé and SHA-256 checked before both laptop work folders were removed. The
other old backup ZIPs on Naminé also matched their saved complete hashes before
local deletion. Approximately 0.46 GiB of older standalone creative artifacts
was retained outside those two folders. Codex chat databases and sessions were
not selected.

A separate Shore/Documents cleanup was running concurrently. Observed drive
free-space changes therefore include that other work and must not all be
attributed to this cleanup. Exact selected-file byte totals above describe
this task's own removals.

The Naminé archive refresh completed. Other projects' compressed ZIP records
and member metadata were independently verified byte-for-byte, except installed
Python/Node dependency copies separately approved for removal. Scientific
inputs, results and QA receipts remain. The current Bloc clone replaces the
old `GitHub/Bite-Size-Minecraft/` snapshot at `Embryo/Bloc-Fantome/`.

`N:/Clones.zip` is now 111,661,306,720 bytes (103.99 GiB), down from
142,736,986,621 bytes (132.93 GiB). Its complete SSD SHA-256 matched the
independently verified laptop stage:
`38d686867f507f41219bd953cd233472a41c41c2b877748a10a48f066f997ba1`.

`N:/Restored Clones/Bloc-Fantome/` holds 108,229 files, 12,607,422,275 bytes
(11.74 GiB), including Git history, dirty/untracked work and retained original
ignored inputs. Every expanded file passed disk SHA-256 readback, Git
connectivity and expected-HEAD checks. The required-assets preflight found
zero missing paths. Manifest timestamps were checked for all files; one
timestamp from the interrupted serial copy was restored. Parallel copying
changed throughput, not preservation or validation criteria.

The superseded 17,539,076,670-byte `N:/Restored Clones/Bloc-Fantome.zip` was
deleted only after both current copies passed verification. The older QMB,
current QMB and Shore ZIPs remain. Downloads.zip is 35,745 bytes with no OS
image. Documents.zip has no large Codex cache tree. Neither was rewritten.

Naminé finished with 36,538,904,576 bytes free (34.03 GiB), compared with
10,061,488,128 bytes (9.37 GiB) initially: a net gain of 24.66 GiB after the
expanded clone and older QMB preservation. C: had 403.82 GiB free at the final
measurement; concurrent Shore/Documents work contributed to that total.
The exact own selected-file removal total remains 149.265 GiB. The task's
additional 104 GiB temporary stage was removed and is not counted as another
permanent cleanup saving.

Final receipts, inventories, dependency rebuild versions and historical records
are under `N:/Restored Clones/metadata/cleanup-20261023-01a16b38/`. Backup index,
instructions and checksum sidecars were updated. This final completion record
postdates the frozen clone snapshot and is also saved beside its verification
receipts, avoiding a recursive backup of the backup-completion log.

See [backup recovery](2026-10-23-backup-recovery.md) for retained ignored inputs,
restoration instructions and the manifest location. No source README was edited.
