import pytest

from codeclash.experiments.market_social.artifacts import atomic_json
from codeclash.experiments.market_social.experiment import develop, freeze, load


def test_freeze_captures_sources_and_rejects_manifest_changes(tmp_path):
    config = {"blocks": 1, "rounds": 1, "development_days": 1, "test_days": 1}
    manifest = freeze(tmp_path, config, engineering=True, local_test=True)
    loaded, store = load(tmp_path)
    assert loaded == manifest
    assert len(manifest["references"]) == 3
    assert store.path(manifest["starter"]).is_dir()
    with pytest.raises(FileExistsError):
        freeze(tmp_path, config, engineering=True, local_test=True)
    manifest["config"]["rounds"] = 2
    atomic_json(tmp_path / "manifest.json", manifest)
    with pytest.raises(ValueError, match="manifest changed"):
        load(tmp_path)


def test_formal_requires_model_and_cannot_run_generated_code_on_host(tmp_path):
    with pytest.raises(ValueError, match="explicit model"):
        freeze(tmp_path, {})
    with pytest.raises(ValueError, match="Local execution"):
        freeze(tmp_path, {"model": {"name": "fixture", "provider": "openrouter"}}, local_test=True)


def test_smoke_development_and_resume_preserve_artifacts(tmp_path):
    freeze(
        tmp_path,
        {"blocks": 1, "rounds": 1, "development_days": 1, "test_days": 1, "scenario": {"steps": 10}},
        engineering=True,
        local_test=True,
    )
    first = develop(tmp_path)
    assert len(first["runs"]) == 2
    assert develop(tmp_path) == first


def test_pilot_and_formal_use_disjoint_days_even_with_different_sizes(tmp_path, monkeypatch):
    monkeypatch.setattr("codeclash.experiments.market_social.experiment.image_id", lambda tag: tag)
    monkeypatch.setattr("codeclash.experiments.market_social.experiment.verify_runner_image", lambda image: None)
    base = {"model": {"provider": "openrouter", "name": "fixture"}, "master_seed": 11}
    pilot = freeze(tmp_path / "pilot", {**base, "blocks": 1, "rounds": 1, "test_days": 2}, pilot=True)
    formal = freeze(tmp_path / "formal", base)
    pilot_days = pilot["evaluation_seeds"] + [
        d for b in pilot["development_schedule"].values() for days in b.values() for d in days
    ]
    formal_days = formal["evaluation_seeds"] + [
        d for b in formal["development_schedule"].values() for days in b.values() for d in days
    ]
    assert pilot["phase"] == "pilot" and formal["phase"] == "formal"
    assert set(pilot_days).isdisjoint(formal_days)
    assert set(pilot["evaluation_seeds"]).isdisjoint(pilot["development_schedule"]["0"]["1"])
