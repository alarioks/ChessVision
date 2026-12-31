import json

import numpy as np
import pytest

onnx = pytest.importorskip("onnx")
pytest.importorskip("onnxruntime")
from onnx import TensorProto, helper

from chessvision.live_models import LiveModels


def model_bytes():
    input_info = helper.make_tensor_value_info("image", TensorProto.FLOAT, [None, 128, 96, 3])
    output_info = helper.make_tensor_value_info("occupancy", TensorProto.FLOAT, [None, 1])
    nodes = [
        helper.make_node("ReduceMean", ["image"], ["mean"], axes=[1, 2, 3], keepdims=0),
        helper.make_node("Unsqueeze", ["mean"], ["column"], axes=[1]),
        helper.make_node("Sigmoid", ["column"], ["occupancy"]),
    ]
    graph = helper.make_graph(nodes, "occupancy-test", [input_info], [output_info])
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 11)])
    model.ir_version = 8
    return model.SerializeToString()


def config(**changes):
    result = dict(role="occupancy", name="test", width=96, height=128, layout="NHWC",
                  normalization="zero_one", crop="box3d", output="probabilities")
    result.update(changes)
    return result


def test_install_predict_restart_and_activate(tmp_path):
    models = LiveModels(tmp_path)
    assert models.status()["occupancy"] is None
    entry = models.install(config(), model_bytes())
    scores = models.predict("occupancy", [np.zeros((128, 96, 3), dtype=np.uint8)] * 3)
    assert scores.shape == (3, 2)
    np.testing.assert_allclose(scores, .5)
    assert len(models.versions()) == 1
    restored = LiveModels(tmp_path)
    assert restored.status()["occupancy"]["sha256"] == entry["sha256"]
    assert restored.activate("occupancy", entry["sha256"])["name"] == "test"
    (tmp_path / "versions" / entry["file"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="missing or has changed"):
        restored.activate("occupancy", entry["sha256"])


def test_reject_bad_contract_and_bytes(tmp_path):
    models = LiveModels(tmp_path)
    with pytest.raises(ValueError):
        models.install(config(width=0), model_bytes())
    with pytest.raises(Exception):
        models.install(config(), b"invalid onnx")
    assert models.status()["occupancy"] is None
