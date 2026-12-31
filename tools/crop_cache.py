"""Deterministic square crops with a bounded M1 cache."""
import hashlib
import json
import os
from pathlib import Path

import chess
import cv2
import numpy as np

ROOT = Path('.storage/research/crops')
LIMIT = 2 * 1024**3
REVISION = 'flat-board-v1'


def crop(image_path, image_sha256, corners, square, *, size=96):
    if square not in chess.SQUARE_NAMES or not 16 <= size <= 256:
        raise ValueError('Invalid square or crop size')
    if corners is None or set(corners) != {'a8','h8','h1','a1'}:
        raise ValueError('Board corners are required for flat crops')
    key = hashlib.sha256(json.dumps([image_sha256,corners,square,size,REVISION],
                                     sort_keys=True).encode()).hexdigest()
    target = ROOT / key[:2] / (key + '.png')
    if target.is_file():
        return target, hashlib.sha256(target.read_bytes()).hexdigest()
    image = cv2.imread(str(image_path))
    if image is None or hashlib.sha256(Path(image_path).read_bytes()).hexdigest() != image_sha256:
        raise ValueError('Image missing or changed')
    points = np.float32([corners[k] for k in ('a8','h8','h1','a1')])
    if points.shape != (4,2) or not np.isfinite(points).all():
        raise ValueError('Invalid geometry')
    matrix = cv2.getPerspectiveTransform(points,np.float32([[0,0],[8*size,0],[8*size,8*size],[0,8*size]]))
    board = cv2.warpPerspective(image,matrix,(8*size,8*size))
    index = chess.parse_square(square)
    x,y = index % 8 * size,(7-index//8)*size
    ok,data = cv2.imencode('.png',board[y:y+size,x:x+size])
    if not ok:
        raise ValueError('Crop encoding failed')
    if ROOT.exists() and sum(p.stat().st_size for p in ROOT.rglob('*.png')) + len(data) > LIMIT:
        raise ValueError('M1 crop cache is full')
    target.parent.mkdir(parents=True,exist_ok=True)
    temporary = target.with_suffix('.tmp-' + str(os.getpid()))
    temporary.write_bytes(data)
    temporary.replace(target)
    return target,hashlib.sha256(data).hexdigest()
