"""Public privacy checks for AE aggregate reporting."""

import copy

import pytest

from crucible import ae_summary


def test_sanitized_report_omits_private_history_and_group_identifiers():
    original = {
        "rows": 2,
        "by_history": {"7519": {"pooled": {"rms": 0.2}, "maximum": 0.5}},
        "by_group": {"9101": {"pooled": {"rms": 0.2}}},
        "worst_histories_rms": ["7519"],
        "worst_histories_max": ["7519"],
    }
    before = copy.deepcopy(original)
    clean = ae_summary.sanitize_report(original)
    assert original == before
    assert set(clean) == {
        "rows",
        "worst_history_RMS_values",
        "worst_history_maximum_values",
    }
    assert clean["worst_history_RMS_values"] == [0.2]
    assert clean["worst_history_maximum_values"] == [0.5]


def test_pca_comparison_rejects_changed_input_membership():
    contract = {
        "shared": {"species": [1, 2]},
        "roles": {"train": {"record_order_sha256": "a"}},
    }
    ae_summary.check_pca_inputs(contract, copy.deepcopy(contract))
    changed = copy.deepcopy(contract)
    changed["roles"]["train"]["record_order_sha256"] = "b"
    with pytest.raises(ValueError, match="PCA"):
        ae_summary.check_pca_inputs(contract, changed)


def test_pca_results_must_match_frozen_supplement_binding(tmp_path):
    from crucible import pca_reconstruction as pca

    results = tmp_path / "pca.json"
    results.write_text('{"rms": 1}')
    supplement = {"retained_public_results": pca.file_binding(results)}
    ae_summary.check_pca_results_binding(results, supplement)
    results.write_text('{"rms": 2}')
    with pytest.raises(ValueError, match="PCA"):
        ae_summary.check_pca_results_binding(results, supplement)
