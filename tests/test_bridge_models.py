import io

import pytest

from tools.lab.bridge import receive, respond


def test_list_and_transfer_model_from_allowed_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "models" / "exports"
    folder.mkdir(parents=True)
    (folder / "candidate.onnx").write_bytes(b"model bytes")
    sink = io.BytesIO()
    respond({"op": "model-list"}, io.BytesIO(), sink)
    sink.seek(0)
    assert receive(sink)["files"][0]["path"] == "models/exports/candidate.onnx"
    sink = io.BytesIO()
    respond({"op": "model-file", "path": "models/exports/candidate.onnx"}, io.BytesIO(), sink)
    sink.seek(0)
    header, data = receive(sink, binary=True)
    assert data == b"model bytes"
    assert header["path"] == "models/exports/candidate.onnx"


def test_reject_model_outside_allowed_folders(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "secret.onnx").write_bytes(b"private")
    for path in ("../secret.onnx", "secret.onnx", "/tmp/secret.onnx"):
        with pytest.raises(ValueError):
            respond({"op": "model-file", "path": path}, io.BytesIO(), io.BytesIO())
