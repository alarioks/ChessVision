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
    catalog = trace.catalog()["records"]
    original = next(x for x in catalog if x["id"] == evaluation["id"])
    assert set(original["backlinks"]) == {first["record"]["id"], second["record"]["id"]}
    (tmp_path / "data/releases/pilot.dvc").write_text("changed\n")
    assert "Dataset release hashes pilot" in trace.reproduce(run["id"])["missing"]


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
