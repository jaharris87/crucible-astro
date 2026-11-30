"""D-041 synthetic host lineage; no private inputs or native execution.

The lower-level fixture substitutes fake process/environment boundaries as in
D-040. Public literal checkpoint guards are separately tested, never bypassed
by a runtime flag or rewritten executable source.
"""

import copy
import io
import json
import shutil
import struct
import tarfile
from pathlib import Path

import pytest
from test_correction_campaign import fake_processes, save
from test_correction_report import identity_fixture, load_report

pytest_plugins = ["test_correction_campaign"]


@pytest.fixture
def paused(campaign, runner, monkeypatch):
    root, prepared = campaign
    c = runner.continuation
    prepared.update(source_commit=c.PHYSICAL_COMMIT, source_tree=c.PHYSICAL_TREE)
    save(root / "prepared.json", prepared)
    driver = root / "bundle/trajectory_driver"
    driver.parent.mkdir()
    driver.write_bytes(b"synthetic-native-not-executable")
    build = {"executables": {"trajectory_driver": runner.digest(driver)}}
    monkeypatch.setattr(runner, "build_identities", lambda root: copy.deepcopy(build))
    fake_processes(runner, monkeypatch, interrupt_at=4)
    with pytest.raises(KeyboardInterrupt):
        runner.execute(root)
    manifest = json.loads((root / "campaign.json").read_text())
    manifest.pop("stop_kind")
    manifest.pop("exception")
    manifest["attempts"][3] = {
        **prepared["attempts"][3],
        "status": "STARTING",
        "completed": False,
    }
    work = root / "attempts" / c.ACTIVE
    save(
        work / "attempt.json",
        {"name": c.ACTIVE, "status": "RUNNING", "completed": False},
    )
    (work / "status.txt").write_text("RUNNING\n")
    counts = dict.fromkeys(c.COUNTERS, 0)
    counts.update(rhs=5, probe=7, newton=2, accepted=1)
    (work / "counter-events.bin").write_bytes(
        struct.pack("<14q", *counts.values()) + b"tail"
    )
    for item in manifest["attempts"][:3]:
        active = root / "attempts" / item["name"]
        (active / "loaded-maps.txt").write_text(
            "0000-1111 r-xp 0000 00:00 1 /old-host/A/bundle/trajectory_driver\n"
        )
        record = json.loads((active / "attempt.json").read_text())
        record["files"] = runner.common.snapshot(active)
        save(active / "attempt.json", record)
        item["files"] = record["files"]
    manifest["call_accounting_complete"] = True  # Real killed-controller stale value.
    save(root / "synthetic.json", manifest["synthetic"])
    save(root / "campaign.json", manifest)
    originals = root / "continuation-original"
    originals.mkdir()
    for name in ("prepared.json", "campaign.json"):
        shutil.copy2(root / name, originals / name)
    save(root / "host-extension.json", {"synthetic_fixture": True})
    receipt = {
        "authority": c.AUTHORITY,
        "pause_receipt": c.PAUSE,
        "original_prepared_sha256": runner.digest(root / "prepared.json"),
        "original_campaign_sha256": runner.digest(root / "campaign.json"),
        "original_root": "/old-host/A",
        "original_executable": "/old-host/A/bundle/trajectory_driver",
        "executable_sha256": runner.digest(driver),
        "original_files": c.inventory(originals),
        "partial_files": c.inventory(work),
        "extension_sha256": runner.digest(root / "host-extension.json"),
        "completed_attempt_receipts": {
            a["name"]: runner.digest(root / "attempts" / a["name"] / "attempt.json")
            for a in manifest["attempts"]
            if a.get("completed")
        },
    }
    save(root / "human-pause.json", receipt)
    return root, prepared, manifest, receipt


def test_human_recovery_runner_to_real_verifier_preserves_raw_and_reuses_completed(
    paused, runner, monkeypatch
):
    root, prepared, before, receipt = paused
    c = runner.continuation
    old_partial = c.inventory(root / "attempts" / c.ACTIVE)
    completed = {
        a["name"]: c.inventory(root / "attempts" / a["name"])
        for a in before["attempts"]
        if a.get("completed")
    }
    launched, _ = fake_processes(runner, monkeypatch)

    def forbidden(*args):
        pytest.fail("A compiled fixtures must not execute again")

    monkeypatch.setattr(runner, "synthetic_checks", forbidden)
    result = runner._execute(root, human_pause=receipt)
    assert launched == [a["name"] for a in prepared["attempts"]][3:]
    assert len(launched) == 17 and result["qualification_pass"]
    assert (
        result["attempt_accounting_complete"] and not result["call_accounting_complete"]
    )
    assert result["interrupted_native_rhs_lower_bound"] == 5
    assert c.inventory(root / c.RETAINED) == old_partial
    assert all(
        c.inventory(root / "attempts" / name) == hashes
        for name, hashes in completed.items()
    )
    assert (
        json.loads((root / c.RETAINED / "attempt.json").read_text())["status"]
        == "RUNNING"
    )
    assert json.loads((root / "continuation-original/campaign.json").read_text())[
        "call_accounting_complete"
    ]
    c.verify_pause_lineage(root, prepared, receipt, result)
    report = load_report()
    verified = report.verify_interrupted_records(root, prepared, result, runner)
    assert verified[0]["counter_checkpoint"]["native"]["rhs"] == 5
    assert verified[0]["counter_checkpoint"]["trailing_bytes"] == 4
    assert verified[0]["counter_checkpoint"]["guarded_fresh_requests_lower_bound"] == 7
    assert not verified[0]["counters"]["complete"]
    assert verified[0]["counters"]["unavailable"]["unflushed_calls"] is None
    assert not (root / c.RETAINED / "counters.json").exists()
    replacement = next(a for a in result["attempts"] if a["name"] == c.ACTIVE)
    assert replacement["restart_of"] == c.RETAINED
    with pytest.raises(ValueError, match="exhausted"):
        runner._execute(root, human_pause=receipt)
    with pytest.raises(ValueError, match="exhausted"):
        runner._resume(root, result, prepared, "cannot relabel another A interruption")

    # Recompute the real lineage/raw verifier twice across the serialization
    # boundary; no executable source or public authority guard is replaced.
    def recompute():
        c.verify_pause_lineage(root, prepared, receipt, result)
        return {
            "schema": "synthetic.human-recovery.analysis",
            "qualification_pass": result["qualification_pass"],
            "artifact_identity_pass": True,
            "prepared_sha256": c.digest(root / "prepared.json"),
            "campaign_sha256": c.digest(root / "campaign.json"),
            "build_label": "A",
            "source_commit": prepared["source_commit"],
            "source_tree": prepared["source_tree"],
            "protocol_sha256": runner.PROTOCOL_SHA256,
            "host_identity_sha256": "a" * 64,
            "host_extension": {"synthetic": True},
            "interrupted": report.verify_interrupted_records(
                root, prepared, result, runner
            ),
        }

    output = root / "synthetic-human-analysis.json"
    report.write_report(output, recompute())
    report.reload_analysis(output, "a" * 64, recompute())
    release = json.loads(output.with_suffix(".release.json").read_text())
    assert release["qualification_pass"] and release["reload_pass"]
    assert release["host_extension"] == {"synthetic": True}
    replacement.pop("restart_of")
    with pytest.raises(ValueError, match="predecessor"):
        report.verify_interrupted_records(root, prepared, result, runner)


@pytest.mark.parametrize(
    "status", ["SUCCESS", "FAILURE ten native step attempts exhausted"]
)
def test_terminal_native_result_cannot_be_reclassified(paused, runner, status):
    root, prepared, manifest, receipt = paused
    c = runner.continuation
    work = root / "attempts" / c.ACTIVE
    (work / "status.txt").write_text(status + "\n")
    with pytest.raises(ValueError, match="completed/numerical failure"):
        c.recover_human(root, manifest, prepared, receipt, runner)
    assert work.exists() and not (root / c.RETAINED).exists()


@pytest.mark.parametrize(
    "target",
    [
        "prepared.json",
        "continuation-original/campaign.json",
        "attempts/development-control/attempt.json",
        "attempts/validation-L0-standard/input.bin",
        "host-extension.json",
        "bundle/trajectory_driver",
    ],
)
def test_lineage_rejects_changed_original_bytes(paused, runner, target):
    root, prepared, _, receipt = paused
    path = root / target
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        runner.continuation.verify_pause_lineage(root, prepared, receipt)


def test_public_human_boundary_refuses_absent_or_changed_authorization(paused, runner):
    root, prepared, _, receipt = paused
    c = runner.continuation
    with pytest.raises(ValueError, match="authority/checkpoint"):
        c.verify_human(root, prepared)
    receipt["authority"] = "https://example.invalid/not-approval"
    save(root / "human-pause.json", receipt)
    with pytest.raises(ValueError, match="authority/checkpoint"):
        c.verify_human(root, prepared)
    (root / "human-pause.json").unlink()
    with pytest.raises(FileNotFoundError):
        c.verify_human(root, prepared)
    with pytest.raises(ValueError, match="approved paused checkpoint"):
        # The synthetic fixture is deliberately not an alternative approved A.
        c.check_start(root, prepared, {}, runner)


def test_real_failed_analysis_reload_cannot_release_build_b(paused, runner, tmp_path):
    root, _, _, _ = paused
    report = load_report()
    result = report.analyze(root, "0" * 64)
    assert not result["qualification_pass"]
    output = tmp_path / "failed-analysis.json"
    report.write_report(output, result)
    recomputed = report.reload_report(root, output, "0" * 64)
    assert not recomputed["qualification_pass"]
    release = json.loads(output.with_suffix(".release.json").read_text())
    assert release["reload_pass"] and not release["qualification_pass"]


def extension_fixture(runner, root):
    """Stage actual source bytes, never dynamically generated/rewritten code."""
    c = runner.continuation
    source = Path(runner.__file__).resolve().parents[2]
    extension = root / "host-extension"
    for name in c.EXTENSION_FILES:
        target = extension / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, target)
    (extension / "source-diff.patch").write_bytes(b"synthetic fixture committed diff")
    receipt = {
        "schema": "crucible.correction.host-extension.v1",
        "authority": c.AUTHORITY,
        "addendum_sha256": c.ADDENDUM,
        "physical_commit": c.PHYSICAL_COMMIT,
        "physical_tree": c.PHYSICAL_TREE,
        "commit": "c" * 40,
        "tree": "d" * 40,
        "files": {n: c.digest(extension / n) for n in c.EXTENSION_FILES},
        "diff_sha256": c.digest(extension / "source-diff.patch"),
    }
    save(root / "host-extension.json", receipt)
    prepared = {
        "source_commit": c.PHYSICAL_COMMIT,
        "source_tree": c.PHYSICAL_TREE,
        "immutable_files": {
            n: c.digest(extension / "experiments/trajectory_reference" / n)
            for n in c.HOST_NAMES
            if n not in c.OVERRIDES
            and n not in {"correction_continuation.py", "PAUSE_RESUMPTION.md"}
        },
    }
    prepared["immutable_files"].update(
        {
            "rhs_reference/" + n: c.digest(extension / "experiments/rhs_reference" / n)
            for n in ("arithmetic.py", "reference.py")
        }
    )
    staged = c.load(
        "_synthetic_staged_continuation",
        extension / "experiments/trajectory_reference/correction_continuation.py",
    )
    return staged, prepared, receipt


@pytest.mark.parametrize(
    "changed", [None, "code", "extra", "symlink", "dependency", "source", "authority"]
)
def test_exact_external_closure_and_explicit_overrides_only(runner, tmp_path, changed):
    root = tmp_path
    staged, prepared, receipt = extension_fixture(runner, root)
    checked = staged.validate_extension(root, prepared)
    assert checked["commit"] == "c" * 40
    if changed is None:
        with pytest.raises(ValueError, match="separately staged"):
            runner.continuation.validate_extension(root, prepared)
        return
    if changed == "code":
        path = (
            root
            / "host-extension/experiments/trajectory_reference/correction_campaign.py"
        )
        path.write_bytes(path.read_bytes() + b"\n")
    elif changed == "extra":
        (root / "host-extension/undeclared.py").write_text("# forbidden extra source\n")
    elif changed == "symlink":
        (root / "host-extension/undeclared.py").symlink_to(root / "host-extension.json")
    elif changed == "dependency":
        prepared["immutable_files"]["correction_checks.py"] = "0" * 64
    elif changed == "source":
        prepared["source_commit"] = "f" * 40
    else:
        receipt["authority"] = "unapproved"
        save(root / "host-extension.json", receipt)
    with pytest.raises(ValueError):
        staged.validate_extension(root, prepared)


def test_b_release_retains_exact_native_closure_and_host_receipt(runner, tmp_path):
    root = tmp_path
    c, prepared, _ = extension_fixture(runner, root)
    public = root / "host-extension/experiments/trajectory_reference"
    staged_runner = c.load(
        "_synthetic_staged_campaign", public / "correction_campaign.py"
    )
    prepared.update(
        build_label="B",
        inputs={},
        reference_baselines={},
        source_diff={},
        protocol_sha256=runner.PROTOCOL_SHA256,
    )
    aprep = {**prepared, "build_label": "A"}
    apath = root / "reference-records/build-a-prepared.json"
    save(apath, aprep)
    extension = c.validate_extension(root, prepared)
    acampaign = {
        "complete": True,
        "qualification_pass": True,
        "prepared_sha256": c.digest(apath),
        "host_extension": extension,
        "human_pause": {"sha256": "e" * 64},
    }
    campaign_path = root / "reference-records/build-a-campaign.json"
    save(campaign_path, acampaign)
    proof = {
        "schema": "crucible.correction.verification.v1",
        "qualification_pass": True,
        "artifact_identity_pass": True,
        "reload_pass": True,
        "prepared_sha256": c.digest(apath),
        "campaign_sha256": c.digest(campaign_path),
        "source_commit": c.PHYSICAL_COMMIT,
        "source_tree": c.PHYSICAL_TREE,
        "protocol_sha256": runner.PROTOCOL_SHA256,
        "build_label": "A",
        "host_extension": extension,
    }
    proof_path = root / "reference-records/build-a-verification.json"
    save(proof_path, proof)
    prepared["build_a"] = {
        "prepared_sha256": c.digest(apath),
        "campaign_sha256": c.digest(campaign_path),
        "verification": {
            "path": "reference-records/build-a-verification.json",
            "sha256": c.digest(proof_path),
        },
    }
    save(root / "prepared.json", prepared)
    assert staged_runner.build_b_release_gate(root)["pass"]
    proof["host_extension"] = {**extension, "commit": "f" * 40}
    save(proof_path, proof)
    prepared["build_a"]["verification"]["sha256"] = c.digest(proof_path)
    save(root / "prepared.json", prepared)
    with pytest.raises(ValueError, match="reviewed host"):
        staged_runner.build_b_release_gate(root)


def test_old_campaign_host_receipt_is_not_terminal_continuation_proof(tmp_path):
    report = load_report()
    prepared, manifest, contract, proof = identity_fixture(tmp_path, report)
    original = report.digest(tmp_path / report.HOST_IDENTITIES)
    assert report.verify_retained_build(
        tmp_path, prepared, manifest, contract, original
    )["pass"]
    save(tmp_path / "campaign.json", {**manifest, "human_pause": {"sha256": "e" * 64}})
    with pytest.raises(ValueError, match="proof binding"):
        report.verify_retained_build(tmp_path, prepared, manifest, contract, original)


def test_human_interruption_library_maps_distinguish_original_driver_and_new_copy(
    runner, tmp_path
):
    c = runner.continuation
    helper = c.load(
        "_continuation_map_test",
        Path(runner.__file__).parent / "correction_host_identities.py",
    )
    driver = tmp_path / "bundle/trajectory_driver"
    driver.parent.mkdir()
    driver.write_bytes(b"frozen-driver")
    work = tmp_path / c.RETAINED
    work.mkdir(parents=True)
    library = tmp_path / "actual-library.so"
    library.write_bytes(b"actual-library")
    maps = work / "loaded-maps.txt"
    maps.write_text(
        "0000-1111 r-xp 0000 00:00 1 /original-host/A/bundle/trajectory_driver\n"
        + "1111-2222 r-xp 0000 00:00 2 "
        + str(library)
        + "\n"
    )
    save(
        tmp_path / "human-pause.json",
        {
            "original_executable": "/original-host/A/bundle/trajectory_driver",
            "executable_sha256": c.digest(driver),
        },
    )
    manifest = {
        "attempts": [],
        "interrupted_attempts": [
            {
                "directory": c.RETAINED,
                "record": {
                    "name": c.ACTIVE,
                    "files": {"loaded-maps.txt": {"sha256": c.digest(maps)}},
                },
            }
        ],
    }
    result = helper.interrupted_mapping_evidence(tmp_path, manifest, runner)
    assert result[0]["mapped_paths"] == [str(library)]
    assert result[0]["observed_live_hashes"] == {str(library): c.digest(library)}
    # A second interrupted current process with the same logical name must still
    # appear in actual-host evidence even though A cannot restart it again.
    manifest["attempts"] = [
        {"name": c.ACTIVE, "completed": False, "status": "INTERRUPTED"}
    ]
    assert len(helper.partial_attempts(manifest)) == 2


def test_changed_live_build_refuses_before_any_replacement_process(
    paused, runner, monkeypatch
):
    root, _, _, receipt = paused
    launches, _ = fake_processes(runner, monkeypatch)
    monkeypatch.setattr(runner, "build_identities", lambda root: {"changed": "build"})
    with pytest.raises(ValueError, match="build identity changed"):
        runner._execute(root, human_pause=receipt)
    assert launches == []
    assert (root / runner.continuation.RETAINED / "attempt.json").exists()


@pytest.mark.parametrize("tamper", [None, "bytes", "extra", "symlink"])
def test_archive_binds_partial_regular_and_symlink_closure(runner, tmp_path, tamper):
    c = runner.continuation
    work = tmp_path / "partial"
    work.mkdir()
    (work / "attempt.json").write_bytes(b'{"status":"RUNNING"}')
    (work / "input.bin").write_bytes(b"frozen input")
    (work / "network").symlink_to("../../bundle/network")
    archive = tmp_path / "toy.tar"
    prefix = c.ARCHIVE_PREFIX + "/attempts/" + c.ACTIVE + "/"
    with tarfile.open(archive, "w") as stream:
        for name in ("attempt.json", "input.bin"):
            raw = (work / name).read_bytes()
            member = tarfile.TarInfo(prefix + name)
            member.size = len(raw)
            stream.addfile(member, io.BytesIO(raw))
        member = tarfile.TarInfo(prefix + "network")
        member.type = tarfile.SYMTYPE
        member.linkname = "../../bundle/network"
        stream.addfile(member)
    assert c.archive_partial(archive, work)["files"] == c.inventory(work)
    if tamper is None:
        return
    if tamper == "bytes":
        (work / "input.bin").write_bytes(b"changed")
    elif tamper == "extra":
        (work / "extra.bin").write_bytes(b"undeclared")
    else:
        (work / "network").unlink()
        (work / "network").symlink_to("../../different/network")
    with pytest.raises(ValueError, match="approved archive"):
        c.archive_partial(archive, work)


def test_public_execute_requires_exact_explicit_human_receipt_before_recovery(
    runner, tmp_path
):
    c, prepared, _ = extension_fixture(runner, tmp_path)
    prepared["build_label"] = "A"
    save(tmp_path / "prepared.json", prepared)
    staged = c.load(
        "_public_human_boundary",
        tmp_path
        / "host-extension/experiments/trajectory_reference/correction_campaign.py",
    )
    with pytest.raises(ValueError, match="explicit unchanged"):
        staged.execute(tmp_path)
    save(tmp_path / "human-pause.json", {"authority": "not-an-approval"})
    with pytest.raises(ValueError, match="explicit unchanged"):
        staged.execute(tmp_path, human_pause_sha="0" * 64)
    with pytest.raises(ValueError, match="starting campaign binding missing"):
        staged.execute(
            tmp_path, human_pause_sha=c.digest(tmp_path / "human-pause.json")
        )
    assert not (tmp_path / "campaign.json").exists()


def alter_starting_plan(manifest, mutation):
    if mutation == "stage":
        # P2D-CONT-001: this would formerly put a dependent tight trajectory in
        # the L0-standard pair, allowing it after validation's ordinary failure.
        manifest["attempts"][4]["stage"] = "L0-standard"
    elif mutation == "order":
        manifest["attempts"][4], manifest["attempts"][5] = (
            manifest["attempts"][5],
            manifest["attempts"][4],
        )
    else:
        manifest["attempts"][2]["completed"] = False


@pytest.mark.parametrize("mutation", ["stage", "order", "completed"])
def test_changed_starting_campaign_refuses_before_move_or_launch(
    paused, runner, monkeypatch, mutation
):
    from test_correction_campaign import Gates

    root, _, manifest, receipt = paused
    alter_starting_plan(manifest, mutation)
    save(root / "campaign.json", manifest)
    c = runner.continuation
    before = c.inventory(root)
    launched, _ = fake_processes(
        runner, monkeypatch, gates=Gates(ordinary="validation-L0-standard")
    )
    with pytest.raises(ValueError, match="starting campaign differs"):
        runner._execute(root, human_pause=receipt)
    assert launched == []
    assert c.inventory(root) == before
    assert (root / "attempts" / c.ACTIVE).is_dir()
    assert not (root / c.RETAINED).exists()


@pytest.mark.parametrize("mutation", ["stage", "order", "completed"])
def test_changed_in_memory_manifest_refuses_even_with_original_campaign_bytes(
    paused, runner, mutation
):
    root, prepared, manifest, receipt = paused
    c = runner.continuation
    alter_starting_plan(manifest, mutation)
    before = c.inventory(root)
    with pytest.raises(ValueError, match="in-memory manifest differs"):
        c.recover_human(root, manifest, prepared, receipt, runner)
    assert c.inventory(root) == before
    assert (root / "attempts" / c.ACTIVE).is_dir()
    assert not (root / c.RETAINED).exists()


@pytest.mark.parametrize("mutation", ["stage", "order", "completed"])
def test_public_execute_checks_starting_bytes_before_other_recovery_work(
    runner, tmp_path, mutation
):
    c, prepared, _ = extension_fixture(runner, tmp_path)
    prepared["build_label"] = "A"
    save(tmp_path / "prepared.json", prepared)
    manifest = {
        "attempts": [
            {"name": str(i), "stage": "L0-tight", "completed": i < 3} for i in range(6)
        ]
    }
    save(tmp_path / "campaign.json", manifest)
    shutil.copy2(tmp_path / "campaign.json", tmp_path / "original.json")
    receipt = {"original_campaign_sha256": c.digest(tmp_path / "campaign.json")}
    save(tmp_path / "human-pause.json", receipt)
    alter_starting_plan(manifest, mutation)
    save(tmp_path / "campaign.json", manifest)
    staged = c.load(
        "_public_starting_plan_boundary",
        tmp_path
        / "host-extension/experiments/trajectory_reference/correction_campaign.py",
    )
    before = c.inventory(tmp_path)
    with pytest.raises(ValueError, match="starting campaign differs"):
        staged.execute(
            tmp_path, human_pause_sha=c.digest(tmp_path / "human-pause.json")
        )
    assert c.inventory(tmp_path) == before
    assert not (tmp_path / c.RETAINED).exists()
