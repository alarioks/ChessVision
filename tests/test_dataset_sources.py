import json

import chess
import cv2
import numpy as np
import pytest

from tools import dataset_sources as ds
from tools.synthetic_import_example import create


@pytest.fixture
def package(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder=ds.INBOX/"pilot"
    create(folder)
    return folder


def test_rotation_capture_and_metadata(package):
    folder,meta,rows,rejected=ds.synthetic("pilot")
    assert not rejected and meta["generator"]["seed"]==0
    for row in rows:
        board=chess.Board(row["placement"])
        assert board.piece_at(chess.A1).symbol()=="R"
        assert board.piece_at(chess.H8).symbol()=="r"
        assert row["split"]=="fixture" and not row["projected_crop"]
        image=ds.read_image(folder/row["file"])
        H=cv2.getPerspectiveTransform(np.float32([row["corners"][s] for s in ("a8","h8","h1","a1")]),
                                      np.float32([[0,0],[479,0],[479,479],[0,479]]))
        upright=cv2.warpPerspective(image,H,(480,480))
        if row is rows[0]:
            original=upright
            assert board.piece_at(chess.E4).symbol()=="P"
        else:
            assert np.array_equal(original[:60],upright[:60])
            assert board.piece_at(chess.E4) is None and board.piece_at(chess.D5).symbol()=="P"


def test_filter_reasons_and_missing_pose(package):
    path=package/"source.json"
    data=json.loads(path.read_text())
    base=data["samples"][0]
    data["samples"][1].pop("corners")
    (package/"bad.png").write_bytes(b"broken")
    for key,extra in [("bad-image",{"file":"bad.png"}),("bad-position",{"fen":"8/8/8/8/8/8/8/8"}),
                      ("bad-class",{"pieces":{"e1":"wizard"}}),("bad-hash",{"sha256":"0"*64}),
                      ("uncertain",{"uncertain":True}),("duplicate",{})]:
        row=dict(base,id=key,**extra)
        if "pieces" in row:
            row.pop("fen")
        data["samples"].append(row)
    path.write_text(json.dumps(data))
    _,_,rows,rejected=ds.synthetic("pilot")
    assert len(rows)==2 and not rows[1]["flat_crop"] and rows[1]["camera"] is None
    assert [r["reason"] for r in rejected]==["Corrupt image","Invalid placement: expected two kings",
        "Unmapped piece class","Image checksum mismatch","Source marked sample uncertain","Duplicate image"]
    with pytest.raises(ValueError, match="changed"):
        ds.handle(dict(action="register",kind="synthetic",key="pilot",fingerprint="stale"))


def test_same_image_in_two_splits_refuses_import(package):
    path = package / "source.json"
    data = json.loads(path.read_text())
    data["samples"].append(dict(data["samples"][0], id="copy", split="test"))
    path.write_text(json.dumps(data))
    with pytest.raises(ds.ConflictingSource, match="conflicting split"):
        ds.synthetic("pilot")
