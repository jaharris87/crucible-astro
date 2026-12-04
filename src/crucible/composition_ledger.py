"""Local, serialized and append-only receipts for the D-046 campaign."""

import fcntl
import json
import os
from contextlib import contextmanager
from pathlib import Path

from crucible.pca_reconstruction import file_binding, need

ARMS = ("A", "B", "C", "D")
SLOTS = tuple(
    (mode, arm, seed)
    for seed in (1, 2)
    for arm in ARMS
    for mode in ("primary", "reload")
) + (("refit", "D", 1),)
MAX_FITS = 10


def receipt(path, value):
    """Write a new receipt and flush it before accountable work begins."""
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def read_receipt(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing or unsafe receipt: {path.name}")
    return json.loads(path.read_text(encoding="utf-8"))


def campaign_path(root):
    path = Path(os.path.abspath(root))
    if (
        path.resolve() != path
        or path.parent.name != "composition-reconstruction"
        or path.parent.parent.name != ".local"
    ):
        raise ValueError(
            "expected a distinct .local/composition-reconstruction campaign"
        )
    return path


@contextmanager
def locked(root):
    descriptor = os.open(root / ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield descriptor
    finally:
        os.close(descriptor)


def attempts(root):
    known = {".lock", "campaign.json"}
    records = []
    for directory in sorted(root.iterdir()):
        if directory.name in known:
            continue
        if (
            directory.is_symlink()
            or not directory.is_dir()
            or directory.name != f"{len(records) + 1:03d}"
        ):
            raise ValueError("unexpected or out-of-order campaign entry")
        start = read_receipt(directory / "attempt.json")
        need(start["number"] == len(records) + 1, "wrong attempt identity")
        fit_path = directory / "fit-started.json"
        fit_started = fit_path.exists() or fit_path.is_symlink()
        if fit_started:
            marker = read_receipt(fit_path)
            need(marker == start and start["slot"][0] != "reload", "wrong fit marker")
        terminal_paths = [
            directory / f"{kind}.json"
            for kind in ("result", "failure")
            if (directory / f"{kind}.json").exists()
            or (directory / f"{kind}.json").is_symlink()
        ]
        need(len(terminal_paths) <= 1, "conflicting terminal receipts")
        terminal = read_receipt(terminal_paths[0]) if terminal_paths else None
        if terminal is not None:
            status = "PASSED" if terminal_paths[0].stem == "result" else "FAILED"
            need(terminal["status"] == status, "wrong terminal status")
            need(terminal["attempt"] == start, "wrong terminal attempt identity")
            if status == "PASSED":
                need(fit_started == (start["slot"][0] != "reload"), "wrong fit count")
                manifest = directory / "manifest.json"
                need(
                    manifest.is_file() and not manifest.is_symlink(), "unsafe manifest"
                )
                need(
                    terminal["manifest"] == file_binding(manifest),
                    "changed result manifest",
                )
        records.append((directory, start, fit_started, terminal))
    return records


def reconcile(records):
    """Return successful slots and the sole unresolved role, if present."""
    completed = {}
    failure = None
    replaced = False
    fit_count = 0
    for directory, start, fit_started, terminal in records:
        fit_count += int(fit_started)
        need(len(completed) < len(SLOTS), "attempt after completed campaign")
        slot = SLOTS[len(completed)]
        need(tuple(start["slot"]) == slot, "attempt outside fixed schedule")
        if failure is None:
            need(start["replacement"] is None, "replacement without a failed role")
        else:
            need(not replaced and start["replacement"] is not None, "duplicate attempt")
            need(
                start["replacement"]["number"] == failure[1]["number"],
                "replacement must match failed role",
            )
            replaced = True
        if terminal is not None and terminal["status"] == "PASSED":
            completed[slot] = directory
            failure = None
        else:
            failure = (directory, start, fit_started, terminal)
    need(fit_count <= MAX_FITS, "campaign fit-start cap exceeded")
    return completed, failure, replaced, fit_count


def reserve(root, source, replacement):
    records = attempts(root)
    completed, failure, replaced, fit_count = reconcile(records)
    if len(completed) == len(SLOTS):
        raise ValueError("campaign roles already complete")
    slot = SLOTS[len(completed)]
    if failure is None:
        need(replacement is None, "replacement requires a failed role")
    else:
        need(not replaced, "replacement already used")
        need(replacement is not None, "failed or interrupted role requires disposition")
        need(replacement["number"] == failure[1]["number"], "wrong failed attempt")
        need(replacement["source"] == source, "wrong replacement source")
        need(
            all(
                isinstance(replacement.get(field), str) and replacement[field].strip()
                for field in ("cause", "public_checks", "review_receipt", "equivalence")
            ),
            "replacement must bind cause, public checks, review and equivalence",
        )
        if failure[3] is None:
            receipt(
                failure[0] / "failure.json",
                {
                    "status": "FAILED",
                    "attempt": failure[1],
                    "stage": "interrupted",
                    "message": "Process interrupted before a terminal receipt.",
                },
            )
    if slot[0] != "reload":
        need(fit_count < MAX_FITS, "no fit starts remaining")
    start = {
        "number": len(records) + 1,
        "slot": list(slot),
        "source": source,
        "replacement": replacement,
    }
    path = root / f"{start['number']:03d}"
    path.mkdir(mode=0o700)
    receipt(path / "attempt.json", start)
    return path, start, completed
