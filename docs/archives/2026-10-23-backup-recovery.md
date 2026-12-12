# Cleaned Bloc Fantôme backup

The owner approved the storage cleanup and current-clone backup on October 23,
2026. The source is the active `Embryo/Bloc-Fantome` working clone, including its
unfinished 3.2 work. The accepted executable is still 3.1.0. README is unchanged.

The refreshed `Clones.zip` on Naminé stores this clone at
`Embryo/Bloc-Fantome/`. The expanded recovery folder uses the same files. The
archive's `__backup_metadata/updates/20261023-01a16b38/` directory contains the
complete relative-path/SHA-256 inventory, source revision and dirty state,
junction records and dependency rebuild information. It also contains a copy
of these instructions. Separate verification receipts record the final ZIP hash.

## What GitHub cannot restore

The backup includes retained ignored inputs and local files, not just tracked
source: licensed/extracted assets and textures, Zekton and other local fonts,
skyboxes, original opening rigs and recordings, Sounds, reference/research
collections, personal saves and settings, screenshots, accepted installers and
the selected source-capture worlds under `.qa`. Preserve these bytes and the
private file inventory with the backup. A fresh Git clone alone is insufficient.

The `.git` directory, branches, tags, working source, and uncommitted/untracked
development files are included. Source revision and working-tree state are
recorded separately; this backup does not promote or release 3.2.

## What was intentionally removed or omitted

The cleanup removed obsolete QA renders and recording frames, intermediate
packages/installers, repeated history bundles, duplicate extraction trees and
the oversized reset-export staging copy. Retained QA has a 5 GiB budget.
Deletion manifests and the storage-cleanup record explain the selected paths.

Installed Python environments, Node dependencies and interpreter caches are
rebuildable and are omitted from the refreshed backup. Their package/version
records and project lockfiles are retained. The working laptop environments
are not removed by this archive cleanup. Preserve custom source and scientific
results independently of these installed dependency directories.

Old QA `Assets` junctions are recorded, not followed into additional copies.
Canonical asset files are included at their actual locations. Obsolete QA
package links are not required to run the current app.

## Restore

Extract only `Embryo/Bloc-Fantome/` into a new empty destination, or use the
verified expanded folder. Compare every file to `current-clone-files.jsonl.gz`.
Do not overlay its `.git` directory or saves onto a newer working clone.

Use Python 3.12 and recreate `.venv` from `requirements-dev.txt` and
`requirements-build.txt` when developing from source. Rebuild other archived
tool environments using their recorded package versions. The bundled current
EXE does not require recreating the development environment.

Run `Code/tools/check_local_assets.py` against the restored root and check Git
connectivity before continuing development. Preserve existing saves/settings
when choosing to install the accepted build. No new installation is part of
this storage cleanup.
