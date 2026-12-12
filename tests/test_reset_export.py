"""Reset recovery must fail closed on damage, traversal, and stale sources."""
import importlib.util
import hashlib
import gzip
import json
from pathlib import Path
import subprocess

import pytest

SPEC = importlib.util.spec_from_file_location("reset_export", Path(__file__).resolve().parents[1] / "Code/tools/reset_export.py")
recovery = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recovery)


@pytest.mark.parametrize("path", ["../outside", "/absolute", "C:/outside", "C:relative", "a/../../b", "a\\b", "a:stream", "CON", "x/NUL.txt", "a./b", "a//b"])
def test_unsafe_paths_rejected(tmp_path, path):
    with pytest.raises(ValueError):
        recovery.safe_path(tmp_path, path)


def test_classification_preserves_media_and_unknowns():
    for name in ("Assets/Opening/Creature/Thorn/rig.npz", "Code/ui/audio/voice.wav", "night.png",
                 ".qa/tutorial-294/original.webm",
                 "Code/saves/personal.json", "References/old.gif"):
        assert recovery.classify("repository", name)[2]
    assert recovery.classify("repository", "nested/.env")[0::2] == ("review_required", False)
    assert recovery.classify("repository", "nested/.venv/cache.bin")[0::2] == ("regenerable", False)


def test_cached_ancestry_still_rejects_file_links(tmp_path, monkeypatch):
    cache = set()
    recovery.safe_path(tmp_path, "safe.txt", cache)
    original = recovery.linked
    monkeypatch.setattr(recovery, "linked", lambda p: p.name == "linked.txt" or original(p))
    with pytest.raises(ValueError, match="Link"):
        recovery.safe_path(tmp_path, "linked.txt", cache)
    with pytest.raises(ValueError, match="Unsafe"):
        recovery.safe_path(tmp_path, "../outside", cache)


@pytest.fixture
def source(tmp_path):
    repo = tmp_path / "original"
    repo.mkdir()
    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
    git("init", "-b", "development")
    (repo / "source.txt").write_text("accepted source")
    (repo / ".gitignore").write_text("private/\n")
    git("add", ".")
    git("-c", "user.name=Recovery Test", "-c", "user.email=test@example.invalid", "commit", "-m", "baseline")
    (repo / "private").mkdir()
    (repo / "private/media.bin").write_bytes(b"private original")
    (repo / "owner.bin").write_bytes(b"private original")
    return repo


def test_real_bundle_round_trip_and_corruption(source, tmp_path):
    original = source / ".qa/tutorial-294/original.webm"
    original.parent.mkdir(parents=True)
    original.write_bytes(b"unique original recording")
    plan = recovery.inventory(source, {"repository": source})
    assert next(r for r in plan["files"] if r["path"] == "private/media.bin")["tracking"] == "ignored"
    export = tmp_path / "export"
    approved_export(plan, export, tmp_path)
    result = recovery.verify(export)
    assert result["verified_files"] > result["verified_objects"]
    target = tmp_path / "restored"
    recovery.restore(export, target, storage_receipt=budget_receipt(tmp_path))
    assert (target / "repository/private/media.bin").read_bytes() == b"private original"
    assert (target / "repository/source.txt").read_text() == "accepted source"
    assert (target / "repository/.qa/tutorial-294/original.webm").read_bytes() == original.read_bytes()
    assert not (target / "repository/.git/objects/info/alternates").exists()
    with pytest.raises(ValueError, match="must not exist"):
        recovery.restore(export, target, storage_receipt=budget_receipt(tmp_path))
    blob = recovery.blob_path(export, recovery.digest(source / "owner.bin"))
    blob.write_bytes(b"damaged")
    with pytest.raises(ValueError, match="digest mismatch"):
        recovery.verify(export)


def test_nested_ignore_and_read_errors_are_explicit(source):
    (source / "nested").mkdir()
    (source / "nested/.gitignore").write_text("hidden.dat\n")
    (source / "nested/hidden.dat").write_bytes(b"unique")
    plan = recovery.inventory(source, {"repository": source, "missing": source / "absent"})
    row = next(r for r in plan["files"] if r["path"] == "nested/hidden.dat")
    assert row["tracking"] == "ignored" and row["include"]
    assert plan["errors"]


def test_export_rejects_changed_source(source, tmp_path):
    plan = recovery.inventory(source, {"repository": source})
    (source / "owner.bin").write_bytes(b"changed after inventory")
    with pytest.raises(ValueError, match="Inventory stale"):
        approved_export(plan, tmp_path / "export", tmp_path)
    assert not (tmp_path / "export/LATEST").exists()


def test_export_rejects_recursive_destination(source, tmp_path):
    plan = recovery.inventory(source, {"repository": source})
    with pytest.raises(ValueError, match="outside"):
        approved_export(plan, source / "export", tmp_path)


def test_detects_credential_without_printing_value(source):
    (source / "config.json").write_text(json.dumps({"token": "ghp_" + "a" * 30}))
    plan = recovery.inventory(source, {"repository": source})
    row = next(r for r in plan["files"] if r["path"] == "config.json")
    assert row["category"] == "review_required" and not row["include"]
    assert "ghp_" not in json.dumps(plan)


def budget_receipt(tmp_path):
    receipt = tmp_path / "budget.json"
    recovery.write_json(receipt, {"scratch_roots": [str(tmp_path)], "protected_roots": []})
    return receipt


def approved_export(plan, output, tmp_path):
    sha = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
    return recovery.export_plan(plan, output, approved_plan_sha256=sha,
                                storage_receipt=budget_receipt(tmp_path))


def test_legacy_and_unapproved_export_never_create_destination(source, tmp_path):
    plan = recovery.inventory(source, {"repository": source})
    output = tmp_path / "no-export"
    with pytest.raises(ValueError, match="approval required"):
        recovery.export_plan(plan, output)
    plan["schema"] = 1
    with pytest.raises(ValueError, match="legacy"):
        approved_export(plan, output, tmp_path)
    assert not output.exists()


def test_scope_excludes_backups_and_other_repositories():
    for label, path, category in [
        ("original_audio", "original.wav", "other_repository"),
        ("repository", ".qa/release-3.1/rollback/source.bundle", "previous_backup"),
        ("repository", ".git/objects/pack/history.pack", "git_history"),
        ("repository", ".qa/old/verified-extraction/image.png", "qa_evidence"),
        ("repository", "Code/build/result.exe", "regenerable"),
    ]:
        assert recovery.classify(label, path)[0::2] == (category, False)
    assert recovery.classify("repository", "saves/_backups/personal.json")[2]
    assert recovery.classify("repository", ".qa/old/userdata/personal.json")[2]
    assert recovery.classify("installed", "saves/personal.json")[0] == "user_data"


def test_budget_counts_overlaps_once_and_protects_only_declared_inputs(tmp_path, monkeypatch):
    scratch = tmp_path / "scratch"
    (scratch / "assets").mkdir(parents=True)
    (scratch / "assets/unique").write_bytes(b"x" * 100)
    (scratch / "qa").write_bytes(b"x" * 12)
    monkeypatch.setattr(recovery, "QA_LIMIT", 20)
    result = recovery.storage_budget([scratch, scratch / "assets"], [scratch / "assets"], 8)
    assert result["qa_bytes"] == 12 and result["protected_bytes"] == 100 and result["allowed"]
    assert not recovery.storage_budget([scratch], [scratch / "assets"], 9)["allowed"]
    assert (scratch / "assets/unique").read_bytes() == b"x" * 100


def test_budget_unreadable_tree_fails_closed(tmp_path, monkeypatch):
    def unreadable(root, onerror):
        onerror(PermissionError("unreadable QA"))
        return iter(())
    monkeypatch.setattr(recovery.os, "walk", unreadable)
    assert not recovery.storage_budget([tmp_path])["allowed"]


def test_budget_requires_canonical_link_target_accounting(tmp_path, monkeypatch):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    alias = scratch / "Assets"
    alias.mkdir()
    canonical = tmp_path / "originals"
    canonical.mkdir()
    (canonical / "owner.bin").write_bytes(b"unique")
    original_resolve = Path.resolve
    monkeypatch.setattr(Path, "resolve", lambda p: canonical if p == alias else original_resolve(p))
    monkeypatch.setattr(recovery, "linked", lambda p: p == alias)
    assert not recovery.storage_budget([scratch])["allowed"]
    result = recovery.storage_budget([scratch], [canonical])
    assert result["allowed"] and result["qa_bytes"] == 0
    assert (canonical / "owner.bin").read_bytes() == b"unique"


def test_export_forecasts_storage_before_creating_any_output(source, tmp_path, monkeypatch):
    monkeypatch.setattr(recovery, "QA_LIMIT", 1024 * 1024)
    plan = recovery.inventory(source, {"repository": source})
    output = tmp_path / "over-budget"
    with pytest.raises(ValueError, match="Storage budget HOLD"):
        approved_export(plan, output, tmp_path)
    assert not output.exists()


def test_qa_snapshot_exclusion_requires_content_identity():
    def row(path, sha):
        return dict(root="repository", path=path, sha256=sha, category="user_data", include=True)
    rows = [row("saves/owner.json", "canonical"),
            row(".qa/rollback/user-data/owner.json", "canonical"),
            row(".qa/rollback/user-data/older.json", "distinct")]
    recovery.reconcile_duplicate_snapshots({"files": rows})
    assert rows[0]["include"] and rows[2]["include"]
    assert not rows[1]["include"] and rows[1]["category"] == "previous_backup"


def test_dry_run_reuses_verified_contents_at_different_paths(source, tmp_path):
    base = tmp_path / "base"
    base.mkdir()
    data = b"private original"
    (base / "canonical.bin").write_bytes(data)
    archived = base / ".qa/rollback/copy.bin"
    archived.parent.mkdir(parents=True)
    archived.write_bytes(data)
    manifest = tmp_path / "files.jsonl.gz"
    with gzip.open(manifest, "wt", encoding="utf8") as f:
        f.write(json.dumps({"path": ".qa/rollback/copy.bin", "bytes": len(data),
                            "sha256": hashlib.sha256(data).hexdigest()}) + "\n")
        f.write(json.dumps({"path": "canonical.bin", "bytes": len(data),
                            "sha256": hashlib.sha256(data).hexdigest()}) + "\n")
    plan = recovery.inventory(source, {"repository": source})
    result = recovery.compare_recovery(plan, base, manifest)
    assert result["covered_logical_bytes"] == 2 * len(data)
    assert next(r for r in plan["files"] if r["path"] == "owner.bin")["existing_path"] == "canonical.bin"
    (base / "canonical.bin").write_bytes(b"broken")
    with pytest.raises(ValueError, match="mismatch"):
        recovery.compare_recovery(plan, base, manifest)
