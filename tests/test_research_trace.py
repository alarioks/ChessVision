import json

import pytest

from tools import research_trace as trace


def test_known_research_chain_regenerates_report_and_detects_missing_input(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(trace, "ROOT", tmp_path / "results/step-7-baselines/trace")
    monkeypatch.setattr(trace, "revision", lambda: "a" * 40)
    folder = tmp_path / "data/releases/pilot"
    folder.mkdir(parents=True)
    (tmp_path / "data/releases/pilot.dvc").write_text("md5: example.dir\n")
    (folder / "manifest.csv").write_text("id\na\nb\n")
    (folder / "split.json").write_text('{"val":["a","b"]}\n')
    (folder / "release.json").write_text(json.dumps({"sources": [{"id": "source-v1"}]}))
    exp = trace.experiment(dict(hypothesis="A simple baseline is useful", baseline="empty guess",
                                changed_variable="difference score", budget="one small pass",
                                selection_metric="balanced accuracy"))
    run = trace.register_run(exp["id"], "pilot", ["python", "-m", "tools.eval_baselines"],
                             launcher="standalone", seed=7, config={"threshold": 12})
    evaluation = trace.register_evaluation(run["id"], [[2, 1], [0, 3]], ["a", "b"],
                                           label_names=["empty", "occupied"])
    assert evaluation["fields"]["sample_count"] == 2
    assert evaluation["fields"]["balanced_accuracy"] == pytest.approx(5 / 6)
    first = trace.report([evaluation["id"]], "Retain this as a baseline.")
    second = trace.run({"action": "rerun-report", "id": first["record"]["id"]})
    assert first["record"]["id"] != second["record"]["id"]
    assert second["record"]["parent"] == first["record"]["id"]
    assert "[[2, 1], [0, 3]]" in (tmp_path / first["output"]).read_text()
    assert "[[2, 1], [0, 3]]" in (tmp_path / second["output"]).read_text()
    second_run = trace.register_run(exp["id"], "pilot", ["python", "-m", "tools.eval_baselines"],
                                    launcher="standalone", seed=8, config={"threshold": 16})
    second_eval = trace.register_evaluation(second_run["id"], [[3, 0], [1, 2]], ["a", "b"],
                                            label_names=["empty", "occupied"])
    comparison = trace.report([evaluation["id"], second_eval["id"]], "Compare two runs.")
    assert evaluation["id"] in (tmp_path / comparison["output"]).read_text()
    assert second_eval["id"] in (tmp_path / comparison["output"]).read_text()
    catalog = trace.catalog()["records"]
    original = next(x for x in catalog if x["id"] == evaluation["id"])
    assert set(original["backlinks"]) == {first["record"]["id"], second["record"]["id"], comparison["record"]["id"]}
    (tmp_path / "data/releases/pilot.dvc").write_text("changed\n")
    assert "Dataset release hashes pilot" in trace.reproduce(run["id"])["missing"]
    source_path = trace.path_for(evaluation["id"])
    source_path.write_text(source_path.read_text() + " ")
    assert "Changed evaluation " + evaluation["id"] in trace.reproduce(first["record"]["id"])["missing"]
    with pytest.raises(ValueError, match="missing or changed"):
        trace.run({"action": "rerun-report", "id": first["record"]["id"]})


def test_frozen_weight_evaluation_is_not_a_training_rerun(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(trace, "ROOT", tmp_path / "trace")
    monkeypatch.setattr(trace, "revision", lambda: "a" * 40)
    folder = tmp_path / "data/releases/pilot"
    folder.mkdir(parents=True)
    (tmp_path / "data/releases/pilot.dvc").write_text("pointer\n")
    (folder / "manifest.csv").write_text("id\na\n")
    (folder / "split.json").write_text('{"val":["a"]}')
    (folder / "release.json").write_text("{}")
    exp = trace.experiment(dict(hypothesis="A", baseline="B", changed_variable="C",
                                budget="D", selection_metric="E"))
    run = trace.register_run(exp["id"], "pilot", ["python", "-m", "tools.train"],
                             launcher="standalone", seed=1, config={})
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs/model.pt").write_bytes(b"frozen")
    evaluation = trace.register_evaluation(run["id"], [[1, 0], [0, 1]], ["a"],
                                           label_names=["empty", "occupied"], checkpoint="runs/model.pt")
    assert trace.reproduce(run["id"])["mode"] == "retrain"
    plan = trace.reproduce(evaluation["id"])
    assert plan["mode"] == "reevaluate_frozen_weights"
    assert "Step 8 frozen-weight evaluator" in plan["missing"]
    with pytest.raises(ValueError):
        trace.run({"action": "rerun-evaluation", "id": evaluation["id"]})
    assert "Step 8 trainer" in trace.reproduce(run["id"])["missing"]
    model = trace.register_model(run["id"], "runs/model.pt", evaluation_ids=[evaluation["id"]],
                                 class_order=["empty", "occupied"])
    (tmp_path / "runs/bundle.zip").write_bytes(b"bundle")
    deployed = trace.register_deployment(model["id"], bundle="runs/bundle.zip",
                                          device="Pi 5", verification_id="test-parity-1")
    sweep = trace.register_sweep(exp["id"], [run["id"]], search_space={"crop": [96, 128]},
                                  budget="one trial")
    model_entry = next(r for r in trace.catalog()["records"] if r["id"] == model["id"])
    assert deployed["id"] in model_entry["backlinks"]
    assert sweep["kind"] == "sweep" and deployed["kind"] == "deployment"


def test_catalog_names_missing_recording_link(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(trace, "ROOT", tmp_path / "trace")
    monkeypatch.setattr(trace, "revision", lambda: "a" * 40)
    key = "game-20261229-010101-aaaaaaaa"
    record = trace.experiment(dict(hypothesis="A", baseline="B", changed_variable="C",
                                   budget="D", selection_metric="E", recording_ids=[key]))
    assert trace.catalog()["records"][0]["missing_links"] == [key]


def test_invalid_record_and_command_rejected(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(trace, "ROOT", tmp_path / "trace")
    monkeypatch.setattr(trace, "revision", lambda: "a" * 40)
    with pytest.raises(ValueError):
        trace.read("../../other")
    with pytest.raises(ValueError):
        trace.experiment({"hypothesis": "only one field"})
    with pytest.raises(ValueError):
        trace.create("other", {})
