"""Create a two-image import fixture on M1. Images illustrate the import contract."""
import json
from pathlib import Path

import chess
import cv2
import numpy as np

from tools.dataset_sources import INBOX, sha


def create(folder):
    folder.mkdir(parents=True, exist_ok=False)
    board=chess.Board()
    for uci in ("e2e4","d7d5"):
        board.push_uci(uci)
    samples=[]
    for i,rotated in enumerate((False,True)):
        image=np.zeros((480,480,3),np.uint8)
        for sq in chess.SQUARES:
            x,y=(sq%8)*60,(7-sq//8)*60
            image[y:y+60,x:x+60]=[135,155,165] if (sq//8+sq%8)%2 else [90,105,115]
            piece=board.piece_at(sq)
            if piece:
                cv2.putText(image,piece.symbol(),(x+13,y+44),0,1.25,(250,250,250) if piece.color else (16,16,16),3)
        points=[[0,0],[479,0],[479,479],[0,479]]
        if rotated:
            image=cv2.rotate(image,cv2.ROTATE_180)
            points=points[2:]+points[:2]
        name=f"position-{i}.png"
        if not cv2.imwrite(str(folder/name),image):
            raise OSError("Could not save diagram")
        samples.append(dict(id=f"position-{i}",file=name,sha256=sha(folder/name),fen=board.fen(),
                            corners=dict(zip(("a8","h8","h1","a1"),points)),split="fixture"))
        if not rotated:
            board.push_uci("e4d5")
    revision=sha(Path(__file__))
    data=dict(name="Import checks · diagrams",version="1",license="Project-generated verification fixture",
              origin="ChessVision synthetic_import_example",generator=dict(revision=revision,seed=0,
              scene="480 px orthographic lettered board, 0 and 180 degrees"),samples=samples)
    (folder/"source.json").write_text(json.dumps(data,indent=2)+"\n")


if __name__=="__main__":
    create(INBOX/"orientation-capture-v1")
