"""Prepare and run the separately approved, finite D-019 training supplement."""

import argparse
import hashlib
import json
import math
import shutil
import struct
import subprocess
from pathlib import Path

import reference as ref
from arithmetic import assemble_check, mapping_terms

HERE = Path(__file__).resolve().parent
MANIFEST_SHA = "8efdf018fed3135518c5ca96526ba71f3efbd05daa835dd08b80ba23d59d77d2"
RUNTIME_SHA = "eca67607ef55731a3dd11bebef533f0baa196e17c9b11ccc3ffada8eb2390c10"
MAPS_SHA = "3957d6dddb1649da4c601f7468883f84d4f6a8af63533c8d0a63cc9de0107653"
STREAMS = {
    "leading": (4, "c9bcf93d54b87e54029cecf9ee9fb0d03de5d34f035b735ad60cd049d862655d"),
    "primary": (
        48597,
        "19016918847b0e1afbb61acaa79623c1e0d5450d069c6b4d43678e21a63b3c58",
    ),
}
SOFTWARE = (
    "arithmetic.py",
    "bindings.json",
    "build.sh",
    "primary.py",
    "reference.py",
    "rhs_evaluator.f90",
    "supplement.py",
    "supplement_job.sh",
)
HEADER_BYTES = 2576
STATE_BYTES = 2620
OUTPUT_BYTES = 21600
SOURCE_COUNT = 19159


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_hash(path, expected):
    ref.require(file_hash(path) == expected, f"Changed input hash for {path.name}")


def retained_record(stream, seq, size):
    ref.require(
        type(seq) is int and 1 <= seq <= SOURCE_COUNT, "Outside retained source stream"
    )
    stream.seek(HEADER_BYTES + (seq - 1) * size)
    record = stream.read(size)
    ref.require(
        len(record) == size and struct.unpack_from("<i", record)[0] == seq,
        "Wrong retained record",
    )
    return record


def roles(calls):
    ref.require(
        [r["sequence"] for r in calls] == list(range(1, 48602)),
        "Wrong allocation sequence",
    )
    ref.require(
        [r["role"] for r in calls]
        == ["leading_control"] * 4 + ["new"] * 48593 + ["trailing_control"] * 4,
        "Wrong allocation roles",
    )
    return calls[:4], calls[4:]


def write_stream(path, assigned, payloads, old_states, old_fresh, species):
    expected = {}
    with path.open("xb") as out:
        out.write(ref.HEADER.pack(ref.MAGIC, 2, len(assigned), ref.NY) + species)
        for local, row in enumerate(assigned, 1):
            if row["role"] == "new":
                state = payloads[row["sequence"] - 4]
                allocated = struct.pack("<i", row["sequence"]) + state[4:]
                ref.require(
                    ref.digest(allocated) == row["input_record_sha256"],
                    "Changed packed snapshot",
                )
            else:
                seq = row["d023_sequence"]
                state = retained_record(old_states, seq, STATE_BYTES)
                result = retained_record(old_fresh, seq, OUTPUT_BYTES)
                ref.require(
                    ref.digest(state) == row["d023_input_record_sha256"]
                    and ref.digest(result[4:])
                    == row["d023_output_without_sequence_sha256"],
                    "Changed retained control",
                )
                expected[str(local)] = ref.digest(result[4:])
            out.write(struct.pack("<i", local) + state[4:])
    return expected


def prepare(destination, manifest, raw, original, evidence, qualified_runtime):
    """Rebuild the two immutable input streams without loading held-out records."""
    destination = destination.resolve()
    ref.require(
        ".local" in destination.parts and not destination.exists(),
        "Require a new private .local supplement destination",
    )
    check_hash(manifest, MANIFEST_SHA)
    calls = ref.load(manifest)
    leading, primary = roles(calls["calls"])
    runtime = qualified_runtime.read_bytes()
    ref.require(ref.digest(runtime) == RUNTIME_SHA, "Wrong qualified runtime receipt")
    maps = original / "expected-maps.bin"
    check_hash(maps, MAPS_SHA)
    closure = ref.load(HERE / "bindings.json")["files"]
    for name, expected in closure.items():
        check_hash(original / name, expected)
    chosen = [r for r in primary if r["role"] == "new"]
    payloads, selection, species, _, _ = ref.extract_states(
        chosen,
        calls["fixed_raw_files"],
        raw.resolve(),
        signed_zero=True,
    )
    ref.require(
        all(
            selection[i]["raw_payload_sha256"] == row["raw_payload_sha256"]
            for i, row in enumerate(chosen, 1)
        ),
        "Changed selected payload",
    )
    destination.mkdir(mode=0o700)
    for name in closure:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original / name, target)
    for name in SOFTWARE:
        shutil.copyfile(HERE / name, destination / name)
    shutil.copyfile(maps, destination / "expected-maps.bin")
    shutil.copyfile(manifest, destination / "call-manifest.json")
    (destination / "runtime.json").write_bytes(runtime)
    with (
        (original / "states.bin").open("rb") as old_states,
        (evidence / "fresh.bin").open("rb") as old_fresh,
    ):
        header = ref.HEADER.pack(ref.MAGIC, 2, SOURCE_COUNT, ref.NY) + species
        ref.require(
            old_states.read(HEADER_BYTES) == header == old_fresh.read(HEADER_BYTES),
            "Wrong original reference stream/species",
        )
        for role, assigned in (("leading", leading), ("primary", primary)):
            sub = destination / role
            sub.mkdir()
            expected = write_stream(
                sub / "states.bin", assigned, payloads, old_states, old_fresh, species
            )
            ref.write(sub / "controls.json", expected)
            (sub / "network").symlink_to("../network")
            (sub / "helm_table.dat").symlink_to("../helm_table.dat")
    bound = [
        *SOFTWARE,
        *closure,
        "expected-maps.bin",
        "call-manifest.json",
        "runtime.json",
    ]
    bound += [
        f"{role}/{name}" for role in STREAMS for name in ("states.bin", "controls.json")
    ]
    ref.write(
        destination / "supplement-manifest.json",
        {"files": {name: file_hash(destination / name) for name in bound}},
    )
    verify(destination)


def verify(root):
    m = ref.load(root / "supplement-manifest.json")
    check_hash(root / "call-manifest.json", MANIFEST_SHA)
    check_hash(root / "runtime.json", RUNTIME_SHA)
    check_hash(root / "expected-maps.bin", MAPS_SHA)
    closure = ref.load(root / "bindings.json")["files"]
    expected_names = {
        *SOFTWARE,
        *closure,
        "call-manifest.json",
        "runtime.json",
        "expected-maps.bin",
    }
    expected_names.update(
        f"{role}/{name}" for role in STREAMS for name in ("states.bin", "controls.json")
    )
    ref.require(set(m["files"]) == expected_names, "Wrong supplement bundle inventory")
    for name, recorded in m["files"].items():
        check_hash(root / name, closure.get(name, recorded))
    bound_calls = dict(
        zip(STREAMS, roles(ref.load(root / "call-manifest.json")["calls"]), strict=True)
    )
    for role, (count, expected) in STREAMS.items():
        sub = root / role
        check_hash(sub / "states.bin", expected)
        for link in ("network", "helm_table.dat"):
            p = sub / link
            ref.require(
                p.is_symlink() and p.readlink() == Path("..") / link,
                "Wrong stage reference linkage",
            )
        with (sub / "states.bin").open("rb") as stream:
            ref.require(
                stream.read(16) == ref.HEADER.pack(ref.MAGIC, 2, count, ref.NY),
                "Wrong stream header",
            )
        ref.require(
            (sub / "states.bin").stat().st_size == HEADER_BYTES + count * STATE_BYTES,
            "Wrong stream length",
        )
        controls = {
            str(i): r["d023_output_without_sequence_sha256"]
            for i, r in enumerate(bound_calls[role], 1)
            if r["role"] != "new"
        }
        ref.require(
            ref.load(sub / "controls.json") == controls, "Wrong control identities"
        )


def library_hashes(maps):
    libraries = {}
    for line in maps.read_text().splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and fields[5].startswith("/") and ".so" in fields[5]:
            path = Path(fields[5])
            if str(path) not in libraries:
                libraries[str(path)] = file_hash(path)
    return libraries


def verify_runtime(root):
    path = root / "runtime.json"
    check_hash(path, RUNTIME_SHA)
    expected = ref.load(path)
    changed = [
        name
        for name, recorded in expected.items()
        if not Path(name).is_file() or file_hash(Path(name)) != recorded
    ]
    ref.require(
        not changed, f"Qualified runtime library bytes differ at {len(changed)} paths"
    )


def compare(root, role):
    stage = root / role
    count = STREAMS[role][0]
    expected = (root / "expected-maps.bin").read_bytes()
    ref.require(
        library_hashes(stage / "loaded-maps.txt") == ref.load(root / "runtime.json"),
        "Runtime library closure changed",
    )
    ref.require(
        (stage / "used-maps.bin").read_bytes()
        == expected
        == (stage / "used-maps-after.bin").read_bytes(),
        "Runtime maps changed",
    )
    ref.require(
        (stage / "fresh.bin").stat().st_size == HEADER_BYTES + count * OUTPUT_BYTES,
        "Wrong fresh output extent",
    )
    controls = ref.load(stage / "controls.json")
    ref.require(len(controls) == 4, "Exactly four controls required per stream")
    seen = []
    with (
        (stage / "states.bin").open("rb") as inp,
        (stage / "fresh.bin").open("rb") as fresh,
        (stage / "components.jsonl").open("x") as report,
    ):
        header = inp.read(HEADER_BYTES)
        ref.require(header == fresh.read(HEADER_BYTES), "Changed output header")
        z, a = ref.species_ids(header[16:])
        terms = mapping_terms(ref.parse_maps(expected), a)
        for seq in range(1, count + 1):
            state, output = inp.read(STATE_BYTES), fresh.read(OUTPUT_BYTES)
            ref.require(
                struct.unpack_from("<i", state)[0] == seq, "Wrong stream sequence"
            )
            label = str(seq)
            if label in controls:
                ref.require(
                    ref.digest(output[4:]) == controls[label], "Exact control mismatch"
                )
                seen.append(label)
            result, coeff, _ = ref.decode_record(state, output, z, a, sum(ref.COUNTS))
            ye = result["composition_EOS_Ye"]
            rho = ref.PREFIX.unpack_from(state)[7]
            ref.require(
                ye > 0 and 1 <= math.log10(rho * ye) < 11,
                "Native density domain mismatch",
            )
            result["conditional_assembly"] = assemble_check(
                result["Y"], coeff, result["fresh_dY"], terms, a
            )
            report.write(
                json.dumps(
                    {
                        "sequence": seq,
                        "allocation_sequence": seq + (4 if role == "primary" else 0),
                        **result,
                    },
                    allow_nan=False,
                )
                + "\n"
            )
        ref.require(
            set(seen) == set(controls) and not inp.read(1) and not fresh.read(1),
            "Missing control or trailing data",
        )
    with (stage / "comparison.json").open("x") as report:
        json.dump(
            {
                "role": role,
                "count": count,
                "controls": seen,
                "scientific_eligibility": False,
                "fresh_sha256": file_hash(stage / "fresh.bin"),
                "components_sha256": file_hash(stage / "components.jsonl"),
            },
            report,
            indent=2,
        )
        report.write("\n")


def gate(launch, compare_stage):
    launch("leading")
    compare_stage("leading")
    launch("primary")
    compare_stage("primary")


def run(root, approved_receipt):
    verify(root)
    ref.require(
        approved_receipt == file_hash(root / "supplement-manifest.json"),
        "Approved bundle digest required",
    )
    executable = root / "rhs_evaluator"
    expected = (root / "executable.sha256").read_text().split()[0]
    check_hash(executable, expected)
    with (root / "attempt-start.json").open("x") as stream:
        json.dump(
            {
                "supplement_manifest_sha256": approved_receipt,
                "executable_sha256": expected,
            },
            stream,
        )

    def launch(role):
        check_hash(executable, expected)
        subprocess.run(
            ["srun", "-n", "1", "-c", "1", str(executable), f"supplement-{role}"],
            cwd=root / role,
            check=True,
        )
        check_hash(executable, expected)

    gate(launch, lambda role: compare(root, role))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    prep = actions.add_parser("prepare")
    for name in (
        "destination",
        "manifest",
        "raw",
        "original",
        "evidence",
        "qualified_runtime",
    ):
        prep.add_argument(name, type=Path)
    actions.add_parser("verify").add_argument("root", type=Path)
    actions.add_parser("verify-runtime").add_argument("root", type=Path)
    execute = actions.add_parser("run")
    execute.add_argument("root", type=Path)
    execute.add_argument("approved_receipt")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(
            args.destination,
            args.manifest,
            args.raw,
            args.original,
            args.evidence,
            args.qualified_runtime,
        )
    elif args.action == "verify":
        verify(args.root)
    elif args.action == "verify-runtime":
        verify_runtime(args.root)
    else:
        run(args.root.resolve(), args.approved_receipt)


if __name__ == "__main__":
    main()
