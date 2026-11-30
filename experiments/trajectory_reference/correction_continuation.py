"""D-041 host-only staging, original-receipt lineage and interrupted lower bounds.

No native executable, fixture, compiler or physical source is invoked here.
The original preparation and staged host/native sources are never overwritten.
"""

import argparse
import hashlib
import importlib.util
import json
import shutil
import struct
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHYSICAL_COMMIT = "dd07cc1194ffe4771e900678f1de636152876bfd"
PHYSICAL_TREE = "38f0c4c96e12a68281d36cbb9eea5de11c61a259"
ORIGINAL_PREPARED = "38e94025679e191c205c5500fa6aa111e30a6c7b64c15fa21febbddd48b62912"
ORIGINAL_CAMPAIGN = "f934e0b67ed3bd2b7af4b284be30e00fc3dc8a968a8e7d744be97ace0d40abe5"
EXECUTABLE = "1ed8b5be53aa00711aa8a997590b3ee03b3c77a49ae223be588878a56b47ad65"
ARCHIVE = "845185dc506a1a8f72e3b003d7713d43b7fac6772c80acf0dc86181cc6c19645"
ADDENDUM = "175b75366ce81bc74f54440e150492a3c3843cba1925a888d568dff10acb21e0"
AUTHORITY = (
    "https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7282128878"
)
PAUSE = "https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7143327094"
ARCHIVE_PREFIX = (
    "crucible-phase2d-20261124-dd07cc1-correctionA001/correction-preparation-002"
)
ACTIVE = "validation-L0-standard"
RETAINED = "interrupted/validation-L0-standard-human-pause"
OVERRIDES = {
    "correction_campaign.py",
    "correction_report.py",
    "correction_host_identities.py",
}
HOST_NAMES = (
    "correction_campaign.py",
    "correction_report.py",
    "correction_host_identities.py",
    "correction_continuation.py",
    "correction_checks.py",
    "campaign.py",
    "diagnostic_campaign.py",
    "assembly_campaign.py",
    "assembly_arithmetic.py",
    "assembly_host_identities.py",
    "PAUSE_RESUMPTION.md",
)
EXTENSION_FILES = tuple("experiments/trajectory_reference/" + n for n in HOST_NAMES) + (
    "experiments/rhs_reference/arithmetic.py",
    "experiments/rhs_reference/reference.py",
    "src/crucible/__init__.py",
    "src/crucible/trajectory_metrics.py",
    "src/crucible/trajectory_reference.py",
)
COUNTERS = (
    "rhs",
    "coefficient",
    "eos",
    "screening",
    "weak",
    "jacobian",
    "lu",
    "linear_solve",
    "newton",
    "retry",
    "step_attempt",
    "projection",
    "probe",
    "accepted",
)


def require(condition, message):
    if not condition:
        raise ValueError("correction continuation: " + message)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, record):
    with Path(path).open("x") as stream:
        stream.write(json.dumps(record, indent=2, allow_nan=False) + "\n")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def terminal(work):
    path = work / "status.txt"
    return path.read_text().splitlines()[-1:] if path.exists() else []


def inventory(root):
    return {
        str(p.relative_to(root)): digest(p)
        for p in sorted(root.rglob("*"))
        if p.is_file() and not p.is_symlink()
    }


def archive_partial(archive, work, *, completed=None):
    """Compare the fixed archived partial process without extracting any member."""
    prefix = ARCHIVE_PREFIX + "/attempts/" + ACTIVE + "/"
    files, links, completed_members = {}, {}, {}
    completed_paths = {
        ARCHIVE_PREFIX + "/attempts/" + name + "/attempt.json": name
        for name in (completed or {})
    }
    with tarfile.open(archive, "r:*") as stream:
        for member in stream:
            name = member.name.removeprefix("./")
            if name in completed_paths:
                require(
                    member.isfile() and completed_paths[name] not in completed_members,
                    "invalid archived completed receipt",
                )
                with stream.extractfile(member) as payload:
                    completed_members[completed_paths[name]] = hashlib.file_digest(
                        payload, "sha256"
                    ).hexdigest()
            if not name.startswith(prefix):
                continue
            relative = name[len(prefix) :].rstrip("/")
            if not relative:
                continue
            require(
                ".." not in Path(relative).parts and not Path(relative).is_absolute(),
                "unsafe archived partial path",
            )
            require(
                relative not in files and relative not in links,
                "duplicate archived partial member",
            )
            if member.isfile():
                with stream.extractfile(member) as payload:
                    files[relative] = hashlib.file_digest(payload, "sha256").hexdigest()
            elif member.issym():
                links[relative] = member.linkname
            else:
                require(member.isdir(), "unsupported archived partial member")
    require(
        completed_members == (completed or {}),
        "completed attempt metadata differs from approved archive",
    )
    require(
        "attempt.json" in files and "input.bin" in files,
        "archived partial process missing",
    )
    actual_links = {
        str(p.relative_to(work)): str(p.readlink())
        for p in work.rglob("*")
        if p.is_symlink()
    }
    require(
        inventory(work) == files and actual_links == links,
        "partial raw bytes/symlinks differ from approved archive",
    )
    return {
        "prefix": prefix,
        "files": files,
        "symlinks": links,
        "completed_attempt_receipts": completed_members,
    }


def checkpoint(work):
    """Last complete flushed counter row, separately labelled; never final JSON."""
    path = work / "counter-events.bin"
    if not path.exists():
        return {
            "native": None,
            "scope": "NO_FLUSHED_NATIVE_COUNTER_ROW",
            "unflushed_calls": None,
        }
    size = path.stat().st_size
    rows, trailing = divmod(size, 14 * 8)
    counts = None
    if rows:
        with path.open("rb") as stream:
            stream.seek((rows - 1) * 14 * 8)
            counts = dict(
                zip(COUNTERS, struct.unpack("<14q", stream.read(14 * 8)), strict=True)
            )
        require(all(v >= 0 for v in counts.values()), "negative interrupted checkpoint")
    return {
        "native": counts,
        "rows": rows,
        "trailing_bytes": trailing,
        "sha256": digest(path),
        "scope": "LAST_COMPLETE_FLUSHED_NATIVE_ROW_LOWER_BOUND",
        "guarded_fresh_requests_lower_bound": max(counts["rhs"], counts["probe"])
        if counts
        else None,
        "guarded_scope": "AT_LEAST_RETAINED_RHS_AND_PROBE_REQUEST_COUNTS_NOT_A_FINAL_TOTAL",
        "unflushed_calls": None,
    }


def validate_extension(root, prepared):
    """Exact enumerated override; every original immutable byte still validates."""
    receipt_path = root / "host-extension.json"
    receipt = read(receipt_path)
    extension = root / "host-extension"
    require(
        receipt.get("schema") == "crucible.correction.host-extension.v1"
        and receipt.get("authority") == AUTHORITY
        and receipt.get("addendum_sha256") == ADDENDUM
        and receipt.get("physical_commit") == PHYSICAL_COMMIT
        and receipt.get("physical_tree") == PHYSICAL_TREE,
        "host extension authority/source differs",
    )
    require(
        prepared["source_commit"] == PHYSICAL_COMMIT
        and prepared["source_tree"] == PHYSICAL_TREE,
        "physical source changed",
    )
    require(
        set(receipt["files"]) == set(EXTENSION_FILES),
        "host extension file closure differs",
    )
    require(
        not any(p.is_symlink() for p in extension.rglob("*")),
        "symlinked host extension source",
    )
    require(
        inventory(extension)
        == {**receipt["files"], "source-diff.patch": receipt["diff_sha256"]},
        "host extension bytes/closure changed",
    )
    require(
        all(
            isinstance(receipt.get(key), str)
            and len(receipt[key]) == 40
            and all(c in "0123456789abcdef" for c in receipt[key])
            for key in ("commit", "tree")
        ),
        "host extension committed identity missing",
    )
    require(
        HERE == (extension / "experiments/trajectory_reference").resolve(),
        "run the separately staged host extension",
    )
    public = extension / "experiments/trajectory_reference"
    for name in HOST_NAMES:
        if name in OVERRIDES or name in {
            "correction_continuation.py",
            "PAUSE_RESUMPTION.md",
        }:
            continue
        require(
            digest(public / name) == prepared["immutable_files"][name],
            "undeclared host dependency change: " + name,
        )
    for name in ("arithmetic.py", "reference.py"):
        require(
            digest(extension / "experiments/rhs_reference" / name)
            == prepared["immutable_files"]["rhs_reference/" + name],
            "original arithmetic dependency changed",
        )
    require(
        digest(public / "PAUSE_RESUMPTION.md") == ADDENDUM, "accepted addendum changed"
    )
    for name in ("trajectory_reference", "trajectory_metrics"):
        module = sys.modules.get("crucible." + name)
        if module is not None:
            require(
                digest(module.__file__)
                == receipt["files"]["src/crucible/" + name + ".py"],
                "imported package differs from reviewed host closure: " + name,
            )
    return {
        "path": "host-extension.json",
        "sha256": digest(receipt_path),
        "commit": receipt["commit"],
        "tree": receipt["tree"],
        "files": receipt["files"],
    }


def stage_extension(source, root):
    """Stage only committed host files; source revision is separate from producer."""
    source, root = Path(source).resolve(), Path(root).resolve()

    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=source, check=True, capture_output=True
        ).stdout

    require(
        not git("status", "--porcelain", "--untracked-files=no"),
        "commit host changes before staging",
    )
    revision = git("rev-parse", "HEAD", "HEAD^{tree}").decode().splitlines()
    extension = root / "host-extension"
    extension.mkdir(exist_ok=False)
    for name in EXTENSION_FILES:
        target = extension / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(git("show", "HEAD:" + name))
    diff = git("diff", "--binary", PHYSICAL_COMMIT, "HEAD", "--", *EXTENSION_FILES)
    (extension / "source-diff.patch").write_bytes(diff)
    receipt = {
        "schema": "crucible.correction.host-extension.v1",
        "authority": AUTHORITY,
        "addendum_sha256": ADDENDUM,
        "physical_commit": PHYSICAL_COMMIT,
        "physical_tree": PHYSICAL_TREE,
        "commit": revision[0],
        "tree": revision[1],
        "files": {name: digest(extension / name) for name in EXTENSION_FILES},
        "diff_sha256": hashlib.sha256(diff).hexdigest(),
    }
    write(root / "host-extension.json", receipt)
    for path in extension.rglob("*"):
        if path.is_file():
            path.chmod(0o444)
    return receipt


def check_start(root, prepared, campaign, contract):
    """Non-negotiable approved checkpoint guard, reused during offline verification."""
    contract.validate_prepared(root, prepared)
    require(
        digest(root / "prepared.json") == ORIGINAL_PREPARED
        and digest(root / "campaign.json") == ORIGINAL_CAMPAIGN,
        "not the approved paused checkpoint",
    )
    require(
        prepared["build_label"] == "A"
        and len(prepared["immutable_files"]) == 148
        and prepared["source_commit"] == PHYSICAL_COMMIT
        and prepared["source_tree"] == PHYSICAL_TREE,
        "paused physical preparation differs",
    )
    require(
        campaign["build"]["executables"]["trajectory_driver"] == EXECUTABLE
        and digest(root / "bundle/trajectory_driver") == EXECUTABLE,
        "paused executable differs",
    )
    require(
        not campaign.get("interrupted_attempts")
        and not campaign.get("complete")
        and campaign.get("stop_kind") is None,
        "paused campaign state differs",
    )
    expected_completed = [
        "development-control",
        "validation-control",
        "development-L0-standard",
    ]
    require(
        [a["name"] for a in campaign["attempts"] if a.get("completed")]
        == expected_completed,
        "completed paused membership differs",
    )
    for item in campaign["attempts"]:
        if item["name"] in expected_completed:
            require(
                item.get("qualification_pass") is True,
                "completed paused process did not pass",
            )
            contract.verify_attempt_files(root, item)
        elif item["name"] == ACTIVE:
            require(
                item["status"] == "STARTING" and item.get("completed") is False,
                "human-paused active record differs",
            )
        else:
            require(
                item["status"] == "UNATTEMPTED", "unexpected paused attempted process"
            )
    active = root / "attempts" / ACTIVE
    old = read(active / "attempt.json")
    require(
        not old.get("completed")
        and old.get("status") == "RUNNING"
        and not any(s.startswith(("SUCCESS", "FAILURE")) for s in terminal(active)),
        "completed/numerical failure cannot restart",
    )


def original_driver(root, campaign):
    """Recover the actual original host path from hash-checked completed maps."""
    paths = set()
    for record in campaign["attempts"]:
        if record.get("completed"):
            maps = root / "attempts" / record["name"] / "loaded-maps.txt"
            require(maps.is_file(), "completed original runtime maps unavailable")
            for line in maps.read_text().splitlines():
                fields = line.split(maxsplit=5)
                if (
                    len(fields) == 6
                    and fields[5].startswith("/")
                    and Path(fields[5]).name == "trajectory_driver"
                ):
                    paths.add(fields[5])
    require(len(paths) == 1, "original executable host path is ambiguous")
    return paths.pop()


def stage_human(
    source, original, destination, host_proof, host_sha, *, archive, quiescent=False
):
    """New copy only; the caller separately establishes producer/controller quiescence."""
    original, destination = Path(original).resolve(), Path(destination).resolve()
    require(
        quiescent
        and not destination.exists()
        and not destination.is_relative_to(original),
        "new quiescent campaign copy required",
    )
    prepared, campaign = (
        read(original / "prepared.json"),
        read(original / "campaign.json"),
    )
    contract = load(
        "_continuation_original_contract", original / "correction_campaign.py"
    )
    check_start(original, prepared, campaign, contract)
    require(digest(archive) == ARCHIVE, "not the approved paused raw archive")
    completed_receipts = {
        a["name"]: digest(original / "attempts" / a["name"] / "attempt.json")
        for a in campaign["attempts"]
        if a.get("completed")
    }
    partial_binding = archive_partial(
        archive, original / "attempts" / ACTIVE, completed=completed_receipts
    )
    require(digest(host_proof) == host_sha, "pre-resumption host proof changed")
    # Verify portable actual-host evidence without pretending vendor paths exist
    # on the analysis host. Execution rechecks the live paths before a new call.
    report = load("_continuation_saved_report", HERE / "correction_report.py")
    report.verify_retained_build(
        original,
        prepared,
        campaign,
        contract,
        host_sha,
        proof_path=host_proof,
        helper_root=original,
    )
    # Keep originals unchanged, including relative runtime symlinks and stale receipts.
    shutil.copytree(original, destination, symlinks=True)
    originals = destination / "continuation-original"
    originals.mkdir()
    for name in ("prepared.json", "campaign.json", "campaign.pending"):
        if (original / name).exists():
            shutil.copy2(original / name, originals / name)
    shutil.copy2(host_proof, originals / "host-proof.json")
    shutil.copy2(archive, originals / "paused-archive.tar.gz")
    extension = stage_extension(source, destination)
    executable_path = original_driver(original, campaign)
    receipt = {
        "schema": "crucible.correction.human-pause.v1",
        "authority": AUTHORITY,
        "pause_receipt": PAUSE,
        "addendum_sha256": ADDENDUM,
        "archive_sha256": ARCHIVE,
        "archive_partial": partial_binding,
        "original_prepared_sha256": ORIGINAL_PREPARED,
        "original_campaign_sha256": ORIGINAL_CAMPAIGN,
        "original_root": str(Path(executable_path).parent.parent),
        "original_executable": executable_path,
        "executable_sha256": EXECUTABLE,
        "physical_commit": PHYSICAL_COMMIT,
        "physical_tree": PHYSICAL_TREE,
        "active": ACTIVE,
        "retained": RETAINED,
        "quiescence_basis": "LEAD_VERIFIED_PRODUCERS_AND_CONTROLLER_TERMINAL",
        "original_files": inventory(originals),
        "partial_files": inventory(destination / "attempts" / ACTIVE),
        "completed_attempt_receipts": completed_receipts,
        "extension_sha256": digest(destination / "host-extension.json"),
        "extension_commit": extension["commit"],
        "A_restart_allowance_remaining": 0,
    }
    write(destination / "human-pause.json", receipt)
    return receipt


def verify_human(root, prepared, campaign=None):
    """Validate immutable pause lineage without trusting derived classifications."""
    receipt = read(root / "human-pause.json")
    require(
        receipt.get("schema") == "crucible.correction.human-pause.v1"
        and receipt.get("authority") == AUTHORITY
        and receipt.get("pause_receipt") == PAUSE
        and receipt.get("addendum_sha256") == ADDENDUM
        and receipt.get("archive_sha256") == ARCHIVE
        and receipt.get("archive_partial") is not None
        and digest(root / "continuation-original/paused-archive.tar.gz") == ARCHIVE
        and receipt.get("original_prepared_sha256") == ORIGINAL_PREPARED
        and receipt.get("original_campaign_sha256") == ORIGINAL_CAMPAIGN
        and receipt.get("physical_commit") == PHYSICAL_COMMIT
        and receipt.get("physical_tree") == PHYSICAL_TREE
        and receipt.get("executable_sha256") == EXECUTABLE
        and receipt.get("active") == ACTIVE
        and receipt.get("retained") == RETAINED
        and receipt.get("A_restart_allowance_remaining") == 0
        and receipt.get("quiescence_basis")
        == "LEAD_VERIFIED_PRODUCERS_AND_CONTROLLER_TERMINAL",
        "human-pause authority/checkpoint binding differs",
    )
    return verify_pause_lineage(root, prepared, receipt, campaign)


def verify_pause_lineage(root, prepared, receipt, campaign=None):
    """Byte/record checks shared with public synthetic lineage fixtures."""
    require(
        receipt["extension_sha256"] == digest(root / "host-extension.json"),
        "human-pause host extension changed",
    )
    require(
        inventory(root / "continuation-original") == receipt["original_files"],
        "original pause receipts changed",
    )
    original = read(root / "continuation-original/campaign.json")
    require(prepared["build_label"] == "A", "human-pause lineage is A-only")
    require(
        Path(receipt["original_root"]).is_absolute()
        and receipt["original_executable"]
        == str(Path(receipt["original_root"]) / "bundle/trajectory_driver"),
        "original executable path binding differs",
    )
    require(
        digest(root / "prepared.json") == receipt["original_prepared_sha256"]
        and digest(root / "continuation-original/prepared.json")
        == receipt["original_prepared_sha256"]
        and digest(root / "continuation-original/campaign.json")
        == receipt["original_campaign_sha256"],
        "original paused preparation/campaign changed",
    )
    require(
        original["build"]["executables"]["trajectory_driver"]
        == receipt["executable_sha256"]
        == digest(root / "bundle/trajectory_driver"),
        "original paused build differs",
    )
    require(
        receipt["original_executable"] == original_driver(root, original),
        "original runtime executable path changed",
    )
    require(
        set(receipt["completed_attempt_receipts"])
        == {a["name"] for a in original["attempts"] if a.get("completed")},
        "original completed receipt membership differs",
    )
    for name, identity in receipt["completed_attempt_receipts"].items():
        require(
            digest(root / "attempts" / name / "attempt.json") == identity,
            "completed original attempt receipt changed",
        )
    retained = root / (RETAINED if (root / RETAINED).exists() else "attempts/" + ACTIVE)
    if receipt.get("archive_partial") is not None:
        require(
            archive_partial(
                root / "continuation-original/paused-archive.tar.gz",
                retained,
                completed=receipt["completed_attempt_receipts"],
            )
            == receipt["archive_partial"],
            "archived partial lineage differs",
        )
    require(
        inventory(retained) == receipt["partial_files"],
        "human-paused raw bytes changed",
    )
    require(
        not read(retained / "attempt.json").get("completed")
        and not any(s.startswith(("SUCCESS", "FAILURE")) for s in terminal(retained)),
        "completed/numerical failure cannot restart",
    )
    if campaign is not None:
        require(
            campaign.get("human_pause")
            == {"path": "human-pause.json", "sha256": digest(root / "human-pause.json")}
            and campaign.get("build") == original["build"],
            "resumed campaign lineage/build differs",
        )
    return receipt


def verify_starting_campaign(root, receipt, manifest=None):
    """Bind the execution plan before any recovery mutation or producer launch."""
    expected = receipt.get("original_campaign_sha256")
    require(
        isinstance(expected, str) and len(expected) == 64,
        "starting campaign binding missing",
    )
    current = root / "campaign.json"
    original = root / "continuation-original/campaign.json"
    require(
        current.is_file() and digest(current) == expected,
        "starting campaign differs from bound original",
    )
    require(
        original.is_file() and digest(original) == expected,
        "original starting campaign changed",
    )
    if manifest is not None:
        require(
            manifest == read(original),
            "starting in-memory manifest differs from bound original",
        )


def recover_human(root, manifest, prepared, receipt, contract):
    """Classify a preserved raw attempt in derived metadata; never rewrite it."""
    require(
        not manifest.get("interrupted_attempts") and not manifest.get("human_pause"),
        "A human-pause restart allowance exhausted",
    )
    verify_starting_campaign(root, receipt, manifest)
    active = next(a for a in manifest["attempts"] if a["name"] == ACTIVE)
    require(
        active["status"] == "STARTING" and not active.get("completed"),
        "human-pause process is not stale active",
    )
    work = root / "attempts" / ACTIVE
    require(
        not any(s.startswith(("SUCCESS", "FAILURE")) for s in terminal(work)),
        "completed/numerical failure cannot restart",
    )
    for item in manifest["attempts"]:
        if item.get("completed"):
            contract.verify_attempt_files(root, item)
    raw = read(work / "attempt.json")
    require(not raw.get("completed"), "completed process cannot restart")
    interrupted = {
        **active,
        **raw,
        "status": "INTERRUPTED",
        "completed": False,
        "files": contract.common.snapshot(work),
        "counter_accounting_complete": False,
        "counter_checkpoint": checkpoint(work),
        "interruption_scope": {
            "available": "HASHED_LAST_FLUSHED_ARTIFACTS_AND_COUNTER_CHECKPOINTS",
            "unavailable": "IN_FLIGHT_DIAGNOSTICS_AND_UNFLUSHED_CALL_INTERVAL",
            "unflushed_calls": None,
        },
    }
    target = root / RETAINED
    target.parent.mkdir(exist_ok=True)
    work.rename(target)
    manifest["interrupted_attempts"] = [
        {
            "record": interrupted,
            "directory": RETAINED,
            "interruption_kind": "HUMAN_PAUSE",
            "authority": AUTHORITY,
            "restart_from": "IDENTICAL_ORIGINAL_INPUT_T0_NEW_PROCESS",
        }
    ]
    index = manifest["attempts"].index(active)
    manifest["attempts"][index] = {
        **prepared["attempts"][index],
        "status": "UNATTEMPTED",
        "completed": False,
        "restart_of": RETAINED,
    }
    manifest["human_pause"] = {
        "path": "human-pause.json",
        "sha256": digest(root / "human-pause.json"),
    }
    manifest.pop("exception", None)
    manifest.pop("stop_kind", None)
    contract.account(manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("stage-A")
    a.add_argument("source", type=Path)
    a.add_argument("original", type=Path)
    a.add_argument("destination", type=Path)
    a.add_argument("--host-proof", type=Path, required=True)
    a.add_argument("--archive", type=Path, required=True)
    a.add_argument("--host-proof-sha", required=True)
    a.add_argument("--quiescent", action="store_true", required=True)
    b = sub.add_parser("stage-B")
    b.add_argument("source", type=Path)
    b.add_argument("root", type=Path)
    b.add_argument("--build-a", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "stage-A":
        stage_human(
            args.source,
            args.original,
            args.destination,
            args.host_proof,
            args.host_proof_sha,
            archive=args.archive,
            quiescent=args.quiescent,
        )
    else:
        require(not (args.root / "campaign.json").exists(), "B campaign already exists")
        stage_extension(args.source, args.root)
        require(
            digest(args.root / "host-extension.json")
            == digest(args.build_a / "host-extension.json"),
            "B host extension differs from A",
        )
        contract = load(
            "_continuation_b_contract", args.root / "correction_campaign.py"
        )
        contract.validate_prepared(args.root, read(args.root / "prepared.json"))
        contract.build_b_release_gate(args.root)


if __name__ == "__main__":
    main()
