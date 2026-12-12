# Private Windows reset recovery

The earlier large C: export was removed during owner-approved cleanup. It must
not be restarted from `inventory-v2.json`: that historical inventory selected
redundant QA, raw history plus full bundles, backups and an unrelated audio repo.
The current tool rejects those legacy plans. No existing material is deleted by
this workflow. The [reset checklist](../LAPTOP_RESET_CHECKLIST.md) defines coverage
and the accepted 3.1 baseline.

## Reuse the existing recovery copy

The [October 23 recovery record](../archives/2026-10-23-backup-recovery.md) identifies
`N:/Clones.zip`, `N:/Restored Clones/Bloc-Fantome/`, and the compressed SHA-256 file
manifest under `N:/Restored Clones/metadata/cleanup-20261023-01a16b38/`.
These are existing independent recovery artifacts, not authority to overwrite
or duplicate them. The frozen clone predates the latest safeguards and recovery
corrections, and repository-only coverage does not establish installed user-data
coverage. Revalidate actual bytes and plan a small supplement before any write.

`Code/tools/reset_export.py` inventories explicit roots, classifies recovery scope,
checks aggregate storage and compares selected file hashes with an existing clone.
It records asset junctions without copying their targets repeatedly. Its dry-run
manifest maps each selected file either to existing verified content or a new
unique payload hash. Unknown owner files are retained for review; possible
credential files are withheld explicitly. No whole sibling repository is implied.

Use the existing private task receipt `.qa/recovery-3.2/storage-recovery.json`.
It declares one active scratch root and enumerates external exceptions and reviewed
original inputs. Keep its roots current when adding a scratch location or worktree.
Measure before and after every substantial pass, reserving planned output first:

```powershell
.venv/Scripts/python.exe Code/tools/reset_export.py budget --receipt .qa/recovery-3.2/storage-recovery.json --additional-bytes 0
```

Exit status 2 means HOLD: unreadable paths or projected disposable QA over 5 GiB.
Do not interpret missing measurements as free headroom. Escalating filesystem
access may still leave old ACL-protected directories unreadable. The check never
changes permissions or deletes files. Permanent independent recovery copies are
separate from disposable rehearsal/extraction copies; additional rehearsals count.

Inventory the checkout, installed application, Start Menu folder and app-data root
using explicit paths. Save only one compact private dry-run manifest for review.
Never follow historical `Assets` junctions or copy the entire Horror Audio repo.
The existing `dry-run` command reads back every file listed in the supplied
compressed clone manifest and hashes current selected inputs; a mismatch aborts.
It does not rewrite the independent backup.

## Approval and completion

Present required unique bytes, Git history coverage, metadata/temporary allowance,
expected additional disk usage, exclusions and unresolved coverage. Owner approval
must name the destination and exact scope. A proposed supplement should reuse
verified existing bytes, retain all current dirty files, and add only missing
content plus missing Git objects/refs. A Git bundle preserves committed objects
and refs, not working files or local settings. Preserve those explicitly.

The legacy full-export command now requires a current schema, exact plan digest
and fresh storage check. It is not the recommended route when a current recovery
copy already exists. Do not use it to duplicate the Naminé clone. An isolated
full restore also requires enough aggregate QA headroom; do not create one merely
to repeat the already verified expanded clone. Approval is not implied by a CLI
flag or an available disk.

After approval, hash-verify the supplement and its existing dependencies on the
independent disk. Rehearse from the existing recovered source/runtime using small
isolated settings/save copies where practical. Check Git connectivity and refs,
required assets, personal build parsing and exact saved state, configuration
coverage, and actual source/frozen runtime separately. Preserve original backups
and installed files throughout. Record results in the existing task receipt.

Accepted 3.1 executable SHA-256:
`72b94c1f66086636e857a96b9c2ab60568e264c9e61acececdb7f3bb163e4dc5`.
No 3.2 installation, release or promotion is authorized before acceptance.
A verified backup on the same C: device is still not machine-reset protection.

## Validated recovery, 23 October 2026

The independent N: base remains unchanged. Its bounded supplement contains the
missing inputs and incremental Git history, with hash readback and connectivity
verified. The isolated rehearsal copied 340 files (17,887,190 bytes), used the
verified N: private resources through junctions, and launched both restored source
and the accepted packaged executable with isolated writes. Native and fallback
diagnostics passed; asset preflight found no missing inputs. Seven settings files
were checked, six preferences applied, and 37 saves loaded directly. Personal
and recovered legacy worlds were rendered and inspected.

Seven historical backups have four distinct contents and omit canvas bounds.
Owner-approved enclosing bounds preserved every block and coordinate through v5
round trips. Original empty canvas margins remain unknown. One output path was
reused for conversion, with the writer's temporary atomic staging file; no
converted saves were retained. The measured rehearsal peak was 433,190,180 bytes,
below the approved 512 MiB. Details and bounds are in the existing private receipt
and `recovery-verification.json` beside the supplement.

The twelve external pytest directories were measured using an actual elevated
Windows administrator token. Their ACLs and contents were not changed. An ordinary
unsandboxed token still cannot account for them; run the budget check elevated
until their owner resolves access. The root list also includes the disposable
prepared tutorial bundle and Python caches. Historical totals before that
correction understated QA by 114,047,927 bytes; the corrected rehearsal peak
remained below 5 GiB. Only the specifically approved obsolete local inventory
was removed (103,361,294 bytes). No original saves or backup payloads were deleted.

References: [Git bundle semantics](https://git-scm.com/docs/git-bundle),
[Python 3.12 filesystem traversal](https://docs.python.org/3.12/library/os.html#os.walk).
