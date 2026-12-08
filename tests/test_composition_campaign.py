import numpy as np
import pytest

from crucible import composition_ledger as ledger


def root_for(tmp_path):
    root = tmp_path / ".local" / "composition-reconstruction" / "public-fixture"
    root.mkdir(parents=True)
    return root


def complete(path, attempt):
    ledger.receipt(path / "manifest.json", {})
    ledger.receipt(
        path / "result.json",
        {
            "status": "PASSED",
            "attempt": attempt,
            "manifest": ledger.file_binding(path / "manifest.json"),
        },
    )


def replacement(number):
    return {
        "number": number,
        "source": "public-source",
        "cause": "synthetic interruption",
        "review_receipt": "synthetic review",
        "public_checks": "synthetic checks",
        "equivalence": "same source and environment",
    }


def test_ledger_records_exact_schedule_and_one_failed_fit(tmp_path):
    root = root_for(tmp_path)
    path, attempt, _ = ledger.reserve(root, "public-source", None)
    ledger.receipt(path / "fit-started.json", attempt)
    with pytest.raises(ValueError, match="interrupted role"):
        ledger.reserve(root, "public-source", None)
    with pytest.raises(ValueError, match="wrong failed attempt"):
        ledger.reserve(root, "public-source", replacement(2))
    path, attempt, _ = ledger.reserve(root, "public-source", replacement(1))
    assert ledger.read_receipt(root / "001" / "failure.json")["stage"] == "interrupted"
    for index, expected in enumerate(ledger.SLOTS):
        assert tuple(attempt["slot"]) == expected
        if expected[0] != "reload":
            ledger.receipt(path / "fit-started.json", attempt)
        complete(path, attempt)
        if index + 1 < len(ledger.SLOTS):
            path, attempt, _ = ledger.reserve(root, "public-source", None)
    completed, failure, replaced, count = ledger.reconcile(ledger.attempts(root))
    assert list(completed) == list(ledger.SLOTS)
    assert failure is None and replaced and count == 10
    with pytest.raises(ValueError, match="already complete"):
        ledger.reserve(root, "public-source", None)


def test_nofit_reload_replacement_consumes_allowance(tmp_path):
    root = root_for(tmp_path)
    path, attempt, _ = ledger.reserve(root, "public-source", None)
    ledger.receipt(path / "fit-started.json", attempt)
    complete(path, attempt)
    path, attempt, _ = ledger.reserve(root, "public-source", None)
    assert attempt["slot"][0] == "reload"
    path, attempt, _ = ledger.reserve(root, "public-source", replacement(2))
    assert attempt["slot"][0] == "reload"
    _, failure, replaced, count = ledger.reconcile(ledger.attempts(root))
    assert replaced and count == 1
    assert failure[3] is None
    with pytest.raises(ValueError, match="replacement already used"):
        ledger.reserve(root, "public-source", replacement(3))


def test_path_and_receipt_guards(tmp_path):
    root = root_for(tmp_path)
    assert ledger.campaign_path(root) == root
    with pytest.raises(ValueError, match="distinct"):
        ledger.campaign_path(root.parent.parent / "pca-primary")
    link = root.parent / "redirect"
    link.symlink_to(root, target_is_directory=True)
    with pytest.raises(ValueError, match="distinct"):
        ledger.campaign_path(link)
    with ledger.locked(root):
        with pytest.raises(BlockingIOError):
            with ledger.locked(root):
                pytest.fail("second supervisor obtained the lock")
    path, attempt, _ = ledger.reserve(root, "public-source", None)
    with pytest.raises(FileExistsError):
        ledger.receipt(path / "attempt.json", attempt)


def test_npz_second_read_checks_names_shapes_dtype_and_content(tmp_path):
    from crucible import composition_campaign as campaign

    path = tmp_path / "model.npz"
    values = {"w": np.array([[1.0, -0.0]], dtype=np.float64)}
    bindings = campaign.store_arrays(path, values)
    assert campaign.read_arrays(path, bindings)["w"].tobytes() == values["w"].tobytes()
    with pytest.raises(FileExistsError):
        campaign.store_arrays(path, values)
    np.savez(path, w=np.array([[1, 0]], dtype=np.int64))
    with pytest.raises(ValueError, match="array binding"):
        campaign.read_arrays(path, bindings)


def _public_campaign(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from crucible import composition_campaign as campaign

    root = root_for(tmp_path)
    access = tmp_path / "public-access.json"
    access.write_text("{}")
    ledger.receipt(
        root / "campaign.json",
        {
            "campaign_id": "public-fixture",
            "access": ledger.file_binding(access),
            "protocol_sha256": campaign.PROTOCOL_SHA,
        },
    )

    def role(start, count):
        y = np.zeros((count, 160), dtype=np.float64)
        y[:, 0] = np.linspace(0.1, 0.2, count)
        y[:, 1] = np.linspace(0.2, 0.1, count)
        y[:, 2] = 1e-18
        return {
            "Y": y,
            "species_Z_A": np.tile([1, 2], (160, 1)),
            "particle0": np.arange(start, start + count),
            "group": np.arange(start + 10, start + 10 + count),
            "record_id": np.arange(start + 20, start + 20 + count),
            "category": np.full(count, "public"),
            "T9": np.ones(count),
            "rho": np.ones(count),
        }

    data = {"train": role(1, 3), "validation": role(100, 2)}
    source_files = dict.fromkeys(
        (
            "composition_model.py",
            "composition_metrics.py",
            "benchmark.py",
            "pca_reconstruction.py",
            "uv.lock",
        ),
        "public-fixture",
    )
    monkeypatch.setattr(campaign, "preflight", lambda source: source_files)
    monkeypatch.setattr(campaign, "environment", lambda: {"host": "public"})
    monkeypatch.setattr(
        campaign, "load_data", lambda config: (data, {"binding": "public"}, {})
    )
    monkeypatch.setattr(campaign.model, "EPOCHS", 2)
    return campaign, root, SimpleNamespace(access=access)


def test_public_campaign_reload_never_fits_and_next_arm_restores_stats(
    tmp_path, monkeypatch
):
    campaign, root, args = _public_campaign(tmp_path, monkeypatch)
    primary, start, completed = ledger.reserve(root, "public-source", None)
    campaign.execute(primary, start, completed, args)
    reload, start, completed = ledger.reserve(root, "public-source", None)

    def refuse(*args, **kwargs):
        pytest.fail("reload invoked a fitting routine")

    with monkeypatch.context() as mock:
        mock.setattr(campaign.model, "fit", refuse)
        mock.setattr(campaign.model, "fit_statistics", refuse)
        campaign.execute(reload, start, completed, args)
    result = ledger.read_receipt(reload / "comparison.json")
    assert result["train"]["max_Y_difference"] == 0
    assert result["validation"]["max_latent_difference"] == 0
    assert not (reload / "fit-started.json").exists()
    assert campaign.read_trace(reload / "trace.jsonl") == []

    candidate, start, completed = ledger.reserve(root, "public-source", None)
    with monkeypatch.context() as mock:
        mock.setattr(campaign.model, "fit_statistics", refuse)
        campaign.execute(candidate, start, completed, args)
    assert ledger.read_receipt(candidate / "fit.json")["shared_statistics_restored"]
    baseline = ledger.read_receipt(primary / "fit.json")
    assert baseline["selected_epoch"] == 2
    assert (
        ledger.read_receipt(candidate / "fit.json")["initial_sha256"]
        == baseline["initial_sha256"]
    )

    (candidate / "train.npz").rename(candidate / "substituted.npz")
    (candidate / "train.npz").symlink_to(candidate / "substituted.npz")
    with pytest.raises(ValueError, match="artifact mismatch"):
        campaign.verified(candidate)


def test_load_only_checks_permitted_roles(monkeypatch, tmp_path):
    from crucible import composition_campaign as campaign

    requested = []

    def checked_loader(name, version, *, use, split, config):
        requested.append((name, version, use, split, config))
        return {"Y": None, "species_Z_A": None}

    monkeypatch.setattr(campaign.benchmark, "load_benchmark", checked_loader)
    monkeypatch.setattr(campaign.pca, "data_contract", lambda data: {"synthetic": True})
    monkeypatch.setattr(campaign.ae, "check_contract", lambda contract: None)
    monkeypatch.setattr(campaign.model, "validate_inputs", lambda y, za: None)
    access = tmp_path / "public"
    assert campaign.load_data(access)[1] == {"synthetic": True}
    assert requested == [
        ("ccsn-primary-native-rhs-pointwise", "0.1.0", "state_training", role, access)
        for role in ("train", "validation")
    ]


def test_stricter_trace_and_screen_signature():
    from crucible import composition_campaign as campaign

    with pytest.raises(ValueError, match="trace_bins"):
        campaign.compare_report(
            {"trace_bins": {"zero": {"rms": 1e-20}}},
            {"trace_bins": {"zero": {"rms": 1.01e-20}}},
        )
    first = {"classification": "FAVORABLE", "checks": [{"metric": 0.1, "passed": True}]}
    second = {
        "classification": "FAVORABLE",
        "checks": [{"metric": 0.2, "passed": False}],
    }
    assert campaign.screen_signature(first) != campaign.screen_signature(second)


def test_summary_rejects_private_paths_and_ids():
    from crucible import composition_summary as summary

    with pytest.raises(ValueError, match="unsafe aggregate field"):
        summary.sanitization_check({"nested": {"group_id": 1}})
    with pytest.raises(ValueError, match="unsafe local path"):
        summary.sanitization_check({"nested": "/Users/private/fixture"})
    summary.sanitization_check({"rms": 1e-12, "scope": "public fixture"})


def test_frozen_comparators_match_exact_public_populations():
    from crucible import composition_summary as summary

    ae = ledger.read_receipt(summary.REFERENCE_FILES["ae"][0])
    comparisons = summary.frozen_references(ae["input_contract"])
    assert comparisons["pca"]["matched_metrics"]["validation"]["pooled_RMS_Y"] < 1.1e-4
    assert comparisons["ae"]["matched_metrics"]["validation"]["tiny_RMS_Y"] < 2e-11
    with pytest.raises(ValueError, match="population differs"):
        summary.frozen_references({"roles": {}, "shared": {}})


def test_supervisor_fresh_worker_records_preflight_failure(tmp_path):
    from types import SimpleNamespace

    from crucible import composition_campaign as campaign

    root = tmp_path / ".local" / "composition-reconstruction" / "worker-fixture"
    access = tmp_path / "public-access.json"
    access.write_text("{}")
    args = SimpleNamespace(
        action="init",
        campaign=root,
        source="incorrect-source",
        access=access,
        replacement=None,
    )
    campaign.supervisor(args)
    with pytest.raises(SystemExit) as error:
        args.action = "next"
        campaign.supervisor(args)
    assert error.value.code == 1
    (start,) = ledger.attempts(root)
    assert start[2] is False
    assert start[3]["stage"] == "preflight"
    assert "expected full source SHA" in start[3]["message"]
    assert (root / "001" / "worker-started.json").is_file()
    assert ledger.read_receipt(root / "001" / "process.json")["exit_status"] == 1


@pytest.mark.parametrize("mode", ["primary", "reload"])
def test_contract_write_failure_counts_fit_preparation_only(
    tmp_path, monkeypatch, mode
):
    campaign, root, args = _public_campaign(tmp_path, monkeypatch)
    if mode == "reload":
        primary, start, completed = ledger.reserve(root, "public-source", None)
        campaign.execute(primary, start, completed, args)
    path, start, completed = ledger.reserve(root, "public-source", None)
    assert start["slot"][0] == mode
    persist = ledger.receipt

    def interrupted(destination, value):
        if destination.name == "contract.json":
            assert value["max_abs_reference_Y"]["train"] == pytest.approx(0.2)
            raise OSError("public fixture: contract persistence interrupted")
        persist(destination, value)

    monkeypatch.setattr(ledger, "receipt", interrupted)
    with pytest.raises(OSError, match="public fixture"):
        campaign.execute(path, start, completed, args)
    failure = ledger.read_receipt(path / "failure.json")
    assert failure["status"] == "FAILED"
    start_record = ledger.attempts(root)[-1]
    assert start_record[2] is (mode == "primary")
    assert ledger.reconcile(ledger.attempts(root))[3] == 1
