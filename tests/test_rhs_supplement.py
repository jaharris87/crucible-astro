"""Public controls for the supplement harness, with no producer calls."""

import hashlib
import importlib
import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "experiments/rhs_reference")
)
supp = importlib.import_module("supplement")


@pytest.mark.parametrize(
    "failure", [None, "leading-launch", "leading-compare", "primary-launch"]
)
def test_primary_requires_complete_leading_gate(failure):
    events = []

    def launch(role):
        events.append(role + "-launch")
        if events[-1] == failure:
            raise RuntimeError(failure)

    def compare(role):
        events.append(role + "-compare")
        if events[-1] == failure:
            raise RuntimeError(failure)

    expected = [
        "leading-launch",
        "leading-compare",
        "primary-launch",
        "primary-compare",
    ]
    if failure:
        with pytest.raises(RuntimeError, match=failure):
            supp.gate(launch, compare)
        assert events == expected[: expected.index(failure) + 1]
    else:
        supp.gate(launch, compare)
        assert events == expected


@pytest.mark.parametrize("defect", ["sequence", "role", "missing"])
def test_exact_allocation_order(defect):
    labels = ["leading_control"] * 4 + ["new"] * 48593 + ["trailing_control"] * 4
    rows = [{"sequence": i, "role": v} for i, v in enumerate(labels, 1)]
    a, b = supp.roles(rows)
    assert (len(a), len(b)) == (4, 48597)
    if defect == "sequence":
        rows[4]["sequence"] = 6
    elif defect == "role":
        rows[4]["role"] = "trailing_control"
    else:
        rows.pop()
    with pytest.raises(ValueError, match="allocation"):
        supp.roles(rows)


def test_pack_resequences_and_binds_entire_control(tmp_path):
    import io

    def sha(value):
        return hashlib.sha256(value).hexdigest()

    le = struct.pack("<i", 1)
    orig_state = le + b"s" * 2616
    orig_out = le + b"f" * 21596
    fresh_state = le + b"y" * 2616
    leading = {
        "role": "leading_control",
        "d023_sequence": 1,
        "d023_input_record_sha256": sha(orig_state),
        "d023_output_without_sequence_sha256": sha(orig_out[4:]),
    }
    new = {
        "role": "new",
        "sequence": 5,
        "input_record_sha256": sha(struct.pack("<i", 5) + fresh_state[4:]),
    }
    expected = supp.write_stream(
        tmp_path / "states",
        [new, leading],
        {1: fresh_state},
        io.BytesIO(b"a" * 2576 + orig_state),
        io.BytesIO(b"a" * 2576 + orig_out),
        b"z" * 2560,
    )
    values = (tmp_path / "states").read_bytes()
    assert values[:16] == struct.pack("<4i", 0x43525543, 2, 2, 160)
    assert values[2576:] == fresh_state + struct.pack("<i", 2) + orig_state[4:]
    assert expected == {"2": sha(orig_out[4:])}
    with pytest.raises(ValueError, match="Changed retained control"):
        supp.write_stream(
            tmp_path / "corrupt",
            [leading],
            {},
            io.BytesIO(b"a" * 2576 + orig_state),
            io.BytesIO(b"a" * 2576 + orig_out[:-1] + b"o"),
            b"z" * 2560,
        )


def test_prepare_refuses_unignored_destination_before_reading_sources(tmp_path):
    destination = tmp_path / "public-bundle"
    missing = tmp_path / "missing-input"
    with pytest.raises(ValueError, match="Require a new private"):
        supp.prepare(destination, missing, missing, missing, missing, missing)
    assert not destination.exists()


def test_prepare_refuses_ignored_alias_that_resolves_outside(tmp_path):
    outside = tmp_path / "unignored"
    outside.mkdir()
    alias = tmp_path / ".local"
    alias.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="Require a new private"):
        supp.prepare(alias / "bundle", alias, alias, alias, alias, alias)
    assert not (outside / "bundle").exists()


def test_runtime_preflight_rejects_changed_library(tmp_path, monkeypatch):
    first = tmp_path / "libfirst.so"
    first.write_bytes(b"historical content")
    expected = {str(first): hashlib.sha256(b"historical content").hexdigest()}
    receipt = (json.dumps(expected, sort_keys=True, indent=2) + "\n").encode()
    (tmp_path / "runtime.json").write_bytes(receipt)
    monkeypatch.setattr(supp, "RUNTIME_SHA", hashlib.sha256(receipt).hexdigest())
    supp.verify_runtime(tmp_path)
    first.write_bytes(b"patched content")
    with pytest.raises(
        ValueError, match="Qualified runtime library bytes differ at 1 paths"
    ):
        supp.verify_runtime(tmp_path)


def test_runtime_preflight_rejects_historical_receipt(tmp_path, monkeypatch):
    (tmp_path / "runtime.json").write_bytes(b"historical receipt")
    monkeypatch.setattr(
        supp, "RUNTIME_SHA", hashlib.sha256(b"qualified receipt").hexdigest()
    )
    with pytest.raises(ValueError, match="Changed input hash for runtime.json"):
        supp.verify_runtime(tmp_path)
