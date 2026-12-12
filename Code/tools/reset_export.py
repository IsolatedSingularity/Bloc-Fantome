"""Private, content-addressed reset export. Standard library only; never deletes inputs.

Inventory first, then export, verify, and restore into an EMPTY rehearsal directory.
Unknown files are retained, not silently treated as caches. Manifests are PRIVATE.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import gzip
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import re
import shutil
import subprocess
import sys
import time

SCHEMA = 2
QA_LIMIT = 5 * 1024**3
# Reviewed original inputs retained by the October 23 cleanup, not rendered QA.
QA_INPUTS = (".qa/natural-292", ".qa/biome-capture-281", ".qa/void-capture-281",
             ".qa/worldmap-vanilla", ".qa/kh-assets", ".qa/tutorial-294",
             ".qa/encounter/audio", ".qa/engineering-audit/original-encounter")
QA_ORIGINALS = (".qa/consolidation-3.1/archive/private-source-media.zip",
                ".qa/pass-b/selected-audio-originals.zip",
                ".qa/final-review-3.1/link-originals.zip",
                ".qa/release-3.1/release-doc-originals.zip",
                ".qa/release-3.1/public-doc-originals.zip")
CACHES = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
          ".venv", "venv", "node_modules"}
PRIVATE_ROOTS = {"Assets", "Sounds", "References", "Game Reference",
                 "WorldBuilder Reference", "Redstone Reference", "saves", "screenshots"}


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".partial")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, path)


def run(args, cwd=None):
    return subprocess.check_output(args, cwd=cwd, stderr=subprocess.STDOUT).decode("utf-8", "replace").strip()


def linked(path):
    return path.is_symlink() or path.is_junction()


def validate_relative(relative):
    """Validate manifest paths without consulting a live source filesystem."""
    parts = relative.split("/")
    if (not relative or "\\" in relative or PureWindowsPath(relative).is_absolute()
            or any(p in ("", ".", "..") or ":" in p or p.endswith((".", " "))
                   or PureWindowsPath(p).is_reserved() for p in parts)):
        raise ValueError(f"Unsafe relative path: {relative!r}")
    return parts


def safe_path(root, relative, checked_dirs=None):
    """Reject traversal and links. A batch may reuse its checked directory ancestry.

    The cache belongs to one operation on a quiescent local tree; destination
    files are checked every time. Never reuse it between commands/snapshots.
    """
    parts = validate_relative(relative)
    root = Path(root).absolute()
    target = root.joinpath(*parts)
    for p in (root, *target.parents):
        if checked_dirs is not None and p in checked_dirs:
            continue
        if linked(p):
            raise ValueError(f"Link in destination: {p}")
        if checked_dirs is not None and p.is_dir():
            checked_dirs.add(p)
    if linked(target):
        raise ValueError(f"Link in destination: {target}")
    if checked_dirs is None and not target.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Path escapes destination: {relative}")
    return target


def classify(label, relative, tracked=False):
    parts = relative.split("/")
    lower = [p.lower() for p in parts]
    name = lower[-1]
    if label not in ("repository", "installed", "shortcuts", "appdata", "selected_input"):
        return "other_repository", "not an explicitly selected project input", False
    if label == "appdata" and relative.startswith("Cache/worlds/"):
        return "regenerable", "derived world cache; authoritative saves retained elsewhere", False
    if any(p in CACHES for p in parts) or name.endswith((".pyc", ".pyo")):
        return "regenerable", "interpreter/package cache or virtual environment", False
    if any(p in ("secrets", "credentials", ".ssh", ".aws") or p == ".env"
           or p.startswith(".env.") for p in lower) or (
               name.endswith((".key", ".pem", ".pfx", ".p12")) and name != "cacert.pem"):
        return "review_required", "possible credential: preserve separately in encrypted storage", False
    if label == "repository" and relative.startswith("Code/build/"):
        return "regenerable", "build intermediate", False
    if parts[0] == ".git" or ".git" in parts:
        return "git_history", "history preserved once, separately from working overlay", False
    if label == "repository" and parts[0] == ".qa":
        if any(relative == p or relative.startswith(p + "/") for p in QA_INPUTS) or relative in QA_ORIGINALS:
            return "unique_input", "reviewed original capture/media/authoring input", True
        if any(p in ("saves", "userdata", "user-data", "private-inputs") or p.endswith("-userdata") for p in lower):
            return "user_data", "preserve personal data even inside historical QA", True
        if relative == ".qa/release-3.1/installer/BlocFantome_Setup_3.1.0.exe":
            return "accepted_rollback", "one accepted 3.1 installer", True
        if name.endswith((".zip", ".7z", ".bundle")):
            return "previous_backup", "no backups of backups; retain existing original in place", False
        return "qa_evidence", "not selected for bulk recovery; receipts remain in existing backup", False
    if label == "repository" and relative.startswith(("visual-checks/", "docs/reviews/")) and not tracked:
        return "qa_evidence", "rendered review evidence; retain existing copy", False
    if label == "installed":
        return ("user_data" if "saves" in lower or "screenshots" in lower or "config" in name
                else "installed_runtime"), "installed data/runtime; deduplicate against canonical recovery inputs", True
    if label == "shortcuts":
        return "user_data", "installed shortcut configuration", True
    if tracked:
        return "git_source", "Git-recoverable baseline plus exact working file overlay", True
    if label == "repository" and parts[0] in ("Code", "tests", "docs") and name.endswith((".py", ".md", ".ps1", ".sh")):
        return "working_source", "unfinished or local source/documentation absent from Git", True
    if label == "repository" and relative == "BlocFantome.exe":
        return "accepted_runtime", "accepted root executable; reuse matching installed bytes", True
    if (parts[0] in PRIVATE_ROOTS or label == "selected_input" or "/saves/" in relative
            or "config" in name or relative.startswith("Code/ui/audio/") or relative == "night.png"):
        return "unique_input", "private input, reference, save or preferences", True
    if relative.startswith("Code/tutorial_prepared/"):
        return "regenerable", "prepared scenes can be rebuilt", False
    return "review_required", "unfamiliar owner file retained intact pending owner review", True


def inventory(repo, roots):
    repo = Path(repo).resolve()
    status = run(["git", "status", "--short"], repo)
    tracked = set(subprocess.check_output(["git", "ls-files", "-z"], cwd=repo).decode("utf-8").split("\0"))
    ignored = set(subprocess.check_output(["git", "ls-files", "--others", "--ignored", "--exclude-standard", "-z"], cwd=repo).decode("utf-8").split("\0"))
    rows, links, errors = [], [], []
    for label, base in roots.items():
        base = Path(base).absolute()
        if not base.is_dir() or linked(base):
            errors.append(f"Missing or linked inventory root: {label}: {base}")
            continue
        for folder, dirs, files in os.walk(base, followlinks=False, onerror=lambda e: errors.append(str(e))):
            for name in list(dirs) + files:
                path = Path(folder) / name
                relative = path.relative_to(base).as_posix()
                try:
                    if linked(path):
                        target = path.resolve()
                        mapping = next(({"root": k, "path": target.relative_to(Path(v).resolve()).as_posix()}
                                        for k, v in roots.items() if target.is_relative_to(Path(v).resolve())), None)
                        links.append(dict(root=label, path=relative, target=str(target),
                                          exists=path.exists(), covered_by=mapping))
                        if name in dirs:
                            dirs.remove(name)
                        continue
                    if name in dirs:
                        continue
                    stat = path.stat()
                    tracked_file = label == "repository" and relative in tracked
                    category, reason, include = classify(label, relative, tracked_file)
                    # Config files can contain credentials without a sensitive filename.
                    if include and name in ("config", "config.json", "settings.json") and stat.st_size < 2_000_000:
                        content = path.read_text(encoding="utf-8", errors="replace")
                        if re.search(r"(?:gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|https?://[^\s/@:]+:[^\s/@]+@|BEGIN .*PRIVATE KEY)", content):
                            category, reason, include = "review_required", "possible credential content; separate encrypted recovery required", False
                    rows.append(dict(root=label, path=relative, size=stat.st_size, mtime_ns=stat.st_mtime_ns,
                                     tracking="tracked" if tracked_file else "ignored" if label == "repository" and relative in ignored else "untracked",
                                     category=category, reason=reason, include=include))
                except OSError as exc:
                    errors.append(f"{path}: {exc}")
    return dict(schema=SCHEMA, created=time.time(), repository=str(repo),
                roots={k:str(Path(v).absolute()) for k,v in roots.items()},
                revision=run(["git", "rev-parse", "HEAD"], repo),
                branch=run(["git", "branch", "--show-current"], repo),
                status=status,
                files=rows, links=links, errors=errors)


def summary(plan):
    counts = Counter()
    sizes = Counter()
    for row in plan["files"]:
        counts[row["category"]] += 1
        sizes[row["category"]] += row["size"]
    return dict(files=len(plan["files"]), bytes=sum(sizes.values()), categories=dict(counts),
                category_bytes=dict(sizes), included_bytes=sum(r["size"] for r in plan["files"] if r["include"]),
                withheld=[r for r in plan["files"] if not r["include"] and r["category"] == "review_required"],
                errors=plan["errors"], links=len(plan["links"]))


def storage_budget(roots, protected=(), additional_bytes=0):
    """Read-only aggregate check. Overlaps/links never multiply target bytes.

    Protected paths are reviewed unique inputs, not a deletion allowlist.
    Missing scratch roots are recorded; unreadable roots fail closed.
    """
    if additional_bytes < 0:
        raise ValueError("Additional bytes must be nonnegative")
    bases = sorted({Path(p).absolute() for p in roots}, key=lambda p: len(p.parts))
    bases = [p for i, p in enumerate(bases) if not any(p.is_relative_to(q) for q in bases[:i])]
    protected = [Path(p).absolute() for p in protected]
    rows, errors, links, drives = [], [], [], {}
    for base in bases:
        row = dict(path=str(base), exists=base.exists(), bytes=0, protected_bytes=0, files=0)
        rows.append(row)
        if linked(base):
            errors.append(f"Scratch root is a link; register canonical target: {base}")
            continue
        if not base.exists():
            continue
        drives[base.anchor] = shutil.disk_usage(base).free
        for folder, dirs, files in os.walk(base, onerror=lambda e: errors.append(str(e))):
            for name in list(dirs) + files:
                path = Path(folder) / name
                if linked(path):
                    target = path.resolve()
                    links.append(dict(path=str(path), target=str(target)))
                    if not target.exists() or not any(target.is_relative_to(p) for p in [*bases, *protected]):
                        errors.append(f"Unaccounted scratch link target: {path} -> {target}")
                    if name in dirs:
                        dirs.remove(name)
                    continue
                if name in dirs:
                    continue
                try:
                    size = path.stat().st_size
                    key = "protected_bytes" if any(path.is_relative_to(p) for p in protected) else "bytes"
                    row[key] += size
                    row["files"] += 1
                except OSError as exc:
                    errors.append(str(exc))
    total = sum(r["bytes"] for r in rows)
    return dict(measured=time.time(), metric="logical file bytes, excluding reviewed unique inputs; not allocated disk bytes",
                roots=rows, protected=[str(p) for p in protected], skipped_links=links,
                errors=errors, drive_free_bytes=drives, qa_bytes=total,
                protected_bytes=sum(r["protected_bytes"] for r in rows), limit_bytes=QA_LIMIT,
                additional_bytes=additional_bytes, remaining_bytes=QA_LIMIT-total,
                allowed=not errors and total + additional_bytes <= QA_LIMIT)


def require_budget(receipt, additional_bytes):
    config = json.loads(Path(receipt).read_text(encoding="utf-8"))
    measured = storage_budget(config["scratch_roots"], config.get("protected_roots", []), additional_bytes)
    if not measured["allowed"]:
        raise ValueError(f"Storage budget HOLD: {measured['qa_bytes']} + {additional_bytes} bytes; errors={measured['errors']}")
    return measured


def reconcile_duplicate_snapshots(plan):
    """Omit QA snapshots proven identical to current canonical owner inputs.

    This changes selection only, never files. Distinct historical owner data is
    retained conservatively. Never infer redundancy from names or sizes alone.
    """
    canonical = {r.get("sha256") for r in plan["files"] if r["include"] and
                 (r["root"] != "repository" or not r["path"].startswith(".qa/"))}
    canonical.discard(None)
    for row in plan["files"]:
        if (row["root"] == "repository" and row["path"].startswith(".qa/")
                and row["category"] == "user_data" and row.get("sha256") in canonical):
            row.update(category="previous_backup", include=False,
                       reason="QA snapshot SHA-256 matches selected canonical owner input; do not back up twice")


def compare_recovery(plan, existing_root, existing_manifest):
    """Hash dry-run against an existing independent clone; writes no payload.

    All manifest files are read back once. Content reuse includes files at other
    paths (e.g. installed Assets versus canonical Assets). Invalid bases fail.
    """
    existing_root = Path(existing_root)
    index, by_path, base_files, base_bytes = {}, {}, 0, 0
    checked_dirs = set()
    last_progress = time.monotonic()
    with gzip.open(existing_manifest, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            path = safe_path(existing_root, row["path"], checked_dirs)
            if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
                raise ValueError(f"Existing recovery mismatch: {row['path']}")
            by_path[row["path"]] = row["sha256"]
            prior = index.get(row["sha256"])
            if prior is None or (prior.startswith((".qa/", ".git/")) and
                                 not row["path"].startswith((".qa/", ".git/"))):
                index[row["sha256"]] = row["path"]
            base_files += 1
            base_bytes += row["bytes"]
            if time.monotonic() - last_progress >= 30:
                print(f"Verified existing recovery: {base_files} files", flush=True)
                last_progress = time.monotonic()
    additions, covered_bytes, selected_bytes = {}, 0, 0
    for row in plan["files"]:
        if not row["include"]:
            continue
        path = safe_path(Path(plan["roots"][row["root"]]), row["path"], checked_dirs)
        before = path.stat()
        if (before.st_size, before.st_mtime_ns) != (row["size"], row["mtime_ns"]):
            raise ValueError(f"Inventory stale: {path}")
        sha = digest(path)
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError(f"Source changed during hashing: {path}")
        row["sha256"] = sha
        row["existing_path"] = row["path"] if by_path.get(row["path"]) == sha else index.get(sha)
        selected_bytes += row["size"]
        if sha in index:
            covered_bytes += row["size"]
        else:
            additions[sha] = row["size"]
    reconcile_duplicate_snapshots(plan)
    selected_bytes = sum(r["size"] for r in plan["files"] if r["include"])
    covered_bytes = sum(r["size"] for r in plan["files"] if r["include"] and r["existing_path"])
    additions = {r["sha256"]: r["size"] for r in plan["files"] if r["include"] and not r["existing_path"]}
    return dict(existing_root=str(existing_root), existing_manifest=str(existing_manifest),
                manifest_sha256=digest(existing_manifest), verified_existing_files=base_files,
                verified_existing_bytes=base_bytes, selected_logical_bytes=selected_bytes,
                covered_logical_bytes=covered_bytes, additional_unique_payload_bytes=sum(additions.values()),
                additional_unique_objects=len(additions),
                note="Dry-run only. Git history supplement and metadata allowance are separate. No backup modified.")


def blob_path(export, sha, checked_dirs=None):
    if not re.fullmatch("[0-9a-f]{64}", sha):
        raise ValueError("Invalid SHA-256")
    return safe_path(export, f"objects/{sha[:2]}/{sha}", checked_dirs)


def store_file(source, export, checked_dirs=None, verified=None):
    before = source.stat()
    sha = digest(source)
    dest = blob_path(export, sha, checked_dirs)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        temp = dest.with_suffix(".partial")
        shutil.copyfile(source, temp)
        if digest(temp) != sha:
            raise ValueError(f"Copy digest changed: {source}")
        os.replace(temp, dest)
    elif (verified is None or sha not in verified) and digest(dest) != sha:
        raise ValueError(f"Damaged existing object: {dest}")
    if verified is not None:
        verified.add(sha)
    after = source.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError(f"Source changed during export: {source}")
    return sha


def export_plan(plan, output, *, approved_plan_sha256=None, storage_receipt=None):
    identity = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
    if plan.get("schema") != SCHEMA or approved_plan_sha256 != identity:
        raise ValueError("Exact current inventory approval required; legacy bulk inventories are disabled")
    if storage_receipt is None:
        raise ValueError("Storage receipt required before bulk export")
    output = Path(output).absolute()
    for root in plan["roots"].values():
        if output.resolve().is_relative_to(Path(root).resolve()):
            raise ValueError("Export must be outside every inventory root")
    if linked(output) or linked(output.parent):
        raise ValueError("Export cannot use junctions")
    if plan["errors"]:
        raise ValueError("Inventory errors must be resolved first")
    history_bytes = sum(r["size"] for r in plan["files"]
                        if r["root"] == "repository" and r["path"].startswith(".git/"))
    required = summary(plan)["included_bytes"] + history_bytes + 2 * 1024**3
    # A full export/rehearsal is conservatively counted as scratch until a
    # separately approved independent-recovery workflow takes ownership of it.
    require_budget(storage_receipt, required)
    if shutil.disk_usage(output if output.exists() else output.parent).free < required:
        raise ValueError(f"Insufficient space for conservative estimate {required} bytes")
    output.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    snapshot = safe_path(output, "snapshots/" + stamp)
    snapshot.mkdir(parents=True, exist_ok=False)
    write_json(snapshot / "inventory.json", plan)
    write_json(snapshot / "exclusions.json", [r for r in plan["files"] if not r["include"]])
    write_json(snapshot / "review-required.json", [r for r in plan["files"] if r["category"] == "review_required"])
    manifest = {k:v for k,v in plan.items() if k != "files"}
    manifest.update(files=[], complete=False, independent_backup_verified=False)
    repo = Path(plan["repository"])
    if run(["git", "rev-parse", "HEAD"], repo) != plan["revision"]:
        raise ValueError("HEAD changed since inventory")
    bundle = snapshot / "source.bundle"
    subprocess.run(["git", "bundle", "create", str(bundle), "--all"], cwd=repo, check=True)
    run(["git", "bundle", "verify", str(bundle)], repo)
    manifest["bundle_sha256"] = digest(bundle)
    versions = {"python":sys.version, "platform":platform.platform()}
    for name, args in (("git",["git","--version"]), ("cargo",["cargo","--version"]),
                       ("rustc",["rustc","--version"]), ("packages",[sys.executable,"-m","pip","freeze"])):
        try:
            versions[name] = run(args)
        except (OSError, subprocess.CalledProcessError) as exc:
            versions[name] = str(exc)
    write_json(snapshot / "environment.json", versions)
    checked_dirs, verified = set(), set()
    last_progress = time.monotonic()
    for row in plan["files"]:
        if not row["include"]:
            continue
        source = safe_path(Path(plan["roots"][row["root"]]), row["path"], checked_dirs)
        stat = source.stat()
        if (stat.st_size, stat.st_mtime_ns) != (row["size"], row["mtime_ns"]):
            raise ValueError(f"Inventory stale; rescan: {source}")
        sha = store_file(source, output, checked_dirs, verified)
        manifest["files"].append(dict(row, sha256=sha, source=str(source),
                                      restore=f"{row['root']}/{row['path']}"))
        if time.monotonic() - last_progress >= 30:
            print(f"Exported {len(manifest['files'])} files", flush=True)
            last_progress = time.monotonic()
    # All link targets must be recoverable without consulting the old machine.
    def covered(link):
        mapping = link["covered_by"]
        if not link["exists"] or not mapping:
            return False
        prefix = mapping["path"].rstrip("/") + "/"
        return any(r["root"] == mapping["root"] and
                   (r["path"] == mapping["path"] or r["path"].startswith(prefix))
                   for r in manifest["files"])
    unresolved = [link for link in plan["links"] if not covered(link)]
    withheld = summary(plan)["withheld"]
    manifest.update(complete=True, holds=dict(links=unresolved, withheld=withheld),
                    file_count=len(manifest["files"]),
                    logical_bytes=sum(r["size"] for r in manifest["files"]),
                    unique_objects=len({r["sha256"] for r in manifest["files"]}))
    write_json(snapshot / "manifest.json", manifest)
    shutil.copyfile(__file__, output / "reset_export.py")
    restore_doc = Path(__file__).resolve().parents[2] / "docs/engineering/RESET_RECOVERY.md"
    if restore_doc.exists():
        shutil.copyfile(restore_doc, output / "RESTORE.md")
    write_json(snapshot / "metadata-sha256.json", {p.name:digest(p) for p in snapshot.iterdir() if p.is_file()})
    (output / "LATEST").write_text(stamp, encoding="ascii")
    print(json.dumps({k:manifest[k] for k in ("file_count","logical_bytes","unique_objects","holds")}), flush=True)
    return snapshot


def load_manifest(export, snapshot=None):
    export = Path(export).absolute()
    stamp = snapshot or (export / "LATEST").read_text(encoding="ascii").strip()
    directory = safe_path(export, "snapshots/" + stamp)
    for name, sha in json.loads((directory / "metadata-sha256.json").read_text(encoding="utf-8")).items():
        if digest(safe_path(directory, name)) != sha:
            raise ValueError(f"Metadata digest mismatch: {name}")
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest["schema"] != SCHEMA or not manifest["complete"]:
        raise ValueError("Incomplete or unsupported export")
    seen = set()
    for row in manifest["files"]:
        key = (row["root"] + "/" + row["path"]).casefold()
        if key in seen:
            raise ValueError(f"Duplicate Windows restoration path: {key}")
        seen.add(key)
        validate_relative(row["root"] + "/" + row["path"])
        if row["restore"] != row["root"] + "/" + row["path"]:
            raise ValueError("Restoration mapping differs from inventory")
        if not re.fullmatch("[0-9a-f]{64}", row["sha256"]):
            raise ValueError("Invalid object identity")
    return directory, manifest


def verify(export, snapshot=None):
    directory, manifest = load_manifest(export, snapshot)
    if digest(directory / "source.bundle") != manifest["bundle_sha256"]:
        raise ValueError("Source bundle digest mismatch")
    checked, checked_dirs = {}, set()
    for row in manifest["files"]:
        sha = row["sha256"]
        if sha not in checked:
            blob = blob_path(export, sha, checked_dirs)
            if digest(blob) != sha:
                raise ValueError(f"Payload digest mismatch: {sha}")
            checked[sha] = blob.stat().st_size
        if checked[sha] != row["size"]:
            raise ValueError(f"Payload size mismatch: {row['restore']}")
    result = dict(snapshot=directory.name, verified_files=len(manifest["files"]),
                  verified_objects=len(checked), object_bytes=sum(checked.values()), holds=manifest["holds"],
                  independent_backup_verified=False)
    print(json.dumps(result), flush=True)
    return result


def restore(export, destination, snapshot=None, archives=False, *, storage_receipt=None):
    if storage_receipt is None:
        raise ValueError("Storage receipt required before restoration rehearsal")
    verify(export, snapshot)
    directory, manifest = load_manifest(export, snapshot)
    destination = Path(destination).absolute()
    if destination.exists():
        raise ValueError("Restoration destination must not exist")
    safe_path(destination.parent, destination.name)
    # Schema 2 selects original QA inputs explicitly. Skipping all .qa here
    # would lose capture worlds and original media during an ordinary restore.
    selected = manifest["files"]
    needed = sum(r["size"] for r in selected) + (directory / "source.bundle").stat().st_size + 1024**3
    require_budget(storage_receipt, needed)
    if shutil.disk_usage(destination.parent).free < needed:
        raise ValueError("Insufficient restoration space")
    destination.mkdir()
    repository = destination / "repository"
    subprocess.run(["git", "clone", "--no-hardlinks", str(directory / "source.bundle"), str(repository)], check=True)
    subprocess.run(["git", "checkout", "--detach", manifest["revision"]], cwd=repository, check=True)
    # This clone was created by us and is the only place overlays may replace files.
    restored = 0
    checked_dirs = set()
    for row in selected:
        relative = row["restore"]
        if ".git" in row["path"].split("/"):
            relative = "raw-history/" + relative
        target = safe_path(destination, relative, checked_dirs)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(blob_path(export, row["sha256"], checked_dirs), target)
        if digest(target) != row["sha256"]:
            raise ValueError(f"Restored digest mismatch: {relative}")
        restored += 1
    receipt = dict(snapshot=directory.name, revision=manifest["revision"], restored_files=restored,
                   archives_restored=archives, links_recreated=False,
                   note="Historical QA junctions remain recorded; Assets target restored once. No live installation modified.")
    write_json(destination / "restoration-receipt.json", receipt)
    print(json.dumps(receipt), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("inventory")
    scan.add_argument("--repository", type=Path, required=True)
    scan.add_argument("--root", action="append", default=[], help="label=absolute-directory")
    scan.add_argument("--output", type=Path, required=True)
    budget = commands.add_parser("budget", help="Read-only aggregate QA check; never deletes")
    budget.add_argument("--receipt", type=Path, required=True)
    budget.add_argument("--additional-bytes", type=int, default=0)
    compare = commands.add_parser("dry-run", help="Hash current selection against existing recovery")
    compare.add_argument("--inventory", type=Path, required=True)
    compare.add_argument("--existing-root", type=Path, required=True)
    compare.add_argument("--existing-manifest", type=Path, required=True)
    compare.add_argument("--output", type=Path, required=True)
    copy = commands.add_parser("export")
    copy.add_argument("--inventory", type=Path, required=True)
    copy.add_argument("--output", type=Path, required=True)
    copy.add_argument("--approved-plan-sha256", required=True)
    copy.add_argument("--storage-receipt", type=Path, required=True)
    for command in ("verify", "restore"):
        sub = commands.add_parser(command)
        sub.add_argument("--export", type=Path, required=True)
        sub.add_argument("--snapshot")
        if command == "restore":
            sub.add_argument("--destination", type=Path, required=True)
            sub.add_argument("--archives", action="store_true")
            sub.add_argument("--storage-receipt", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "budget":
        config = json.loads(args.receipt.read_text(encoding="utf-8"))
        measured = storage_budget(config["scratch_roots"], config.get("protected_roots", []), args.additional_bytes)
        config["before"] = config.get("before", measured)
        config["after"] = measured
        write_json(args.receipt, config)
        print(json.dumps(measured, indent=2))
        return 0 if measured["allowed"] else 2
    if args.command == "dry-run":
        plan = json.loads(args.inventory.read_text(encoding="utf-8"))
        if plan.get("schema") != SCHEMA or plan["errors"]:
            raise ValueError("Rescan with current inventory rules before comparing recovery")
        result = compare_recovery(plan, args.existing_root, args.existing_manifest)
        plan["dry_run"] = result
        with gzip.open(args.output, "wt", encoding="utf-8") as stream:
            json.dump(plan, stream, separators=(",", ":"))
        print(json.dumps(result, indent=2))
        return 0
    if args.command == "inventory":
        roots = {"repository": str(args.repository)}
        for entry in args.root:
            key, value = entry.split("=", 1)
            if not re.fullmatch("[a-z][a-z0-9_-]*", key) or key in roots:
                parser.error("Root labels must be unique simple identifiers")
            roots[key] = value
        plan = inventory(args.repository, roots)
        write_json(args.output, plan)
        print(json.dumps(summary(plan), indent=2))
        return 1 if plan["errors"] else 0
    if args.command == "export":
        export_plan(json.loads(args.inventory.read_text(encoding="utf-8")), args.output,
                    approved_plan_sha256=args.approved_plan_sha256, storage_receipt=args.storage_receipt)
    elif args.command == "verify":
        verify(args.export, args.snapshot)
    else:
        restore(args.export, args.destination, args.snapshot, args.archives, storage_receipt=args.storage_receipt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
