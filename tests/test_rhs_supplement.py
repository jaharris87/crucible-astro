"""Public controls for the supplement harness, with no producer calls."""

import hashlib
import importlib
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
