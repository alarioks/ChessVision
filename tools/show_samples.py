"""Write labeled and diagnostic grids for the first physical training frame."""

import argparse
from pathlib import Path

import cv2
import numpy as np

from chessvision.config import square_name
from chessvision.dataset import IMAGENET_MEAN, IMAGENET_STD, SquareDataset
from chessvision.squares import projected_boxes


def preview(dataset, index, *, diagnostic=False):
    image, _ = dataset[index]
    rgb = image.numpy().transpose(1, 2, 0)
    rgb = np.clip((rgb * IMAGENET_STD + IMAGENET_MEAN) * 255, 0, 255).astype(np.uint8)
    crop = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    row_index, square, _ = dataset.items[index]
    row = dataset.rows[row_index]
    if diagnostic:
        transforms, _ = dataset._transforms(row)
        session = dataset.sessions[row["session"]]
        lock = session.board_for_frame(int(row["frame"]))
        camera = __import__("json").loads((session.path / "intrinsics.json").read_text())
        boxes, centres = projected_boxes(lock["rvec"], lock["tvec"], camera["K"], camera["dist"])
        base = cv2.perspectiveTransform(boxes[square, :4][None].astype(np.float32),
                                        transforms[square])[0]
        center = cv2.perspectiveTransform(centres[square, 0][None, None].astype(np.float32),
                                          transforms[square])[0, 0]
        cv2.polylines(crop, [np.rint(base).astype(np.int32)], True, (0, 255, 255), 1)
        cv2.circle(crop, tuple(np.rint(center).astype(int)), 3, (0, 0, 255), -1)
    _, _, label = dataset.identity(index)
    tile = cv2.copyMakeBorder(crop, 23, 0, 0, 0, cv2.BORDER_CONSTANT, value=(245, 245, 245))
    cv2.putText(tile, square_name(square) + " " + label, (3, 16), cv2.FONT_HERSHEY_SIMPLEX,
                0.43, (20, 20, 20), 1, cv2.LINE_AA)
    return tile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", default="data/releases/physical-pilot-v1")
    parser.add_argument("--output", default="results/step-8-recognition")
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    for name, augment, diagnostic in (("samples", False, False),
                                      ("samples_augmented", True, False),
                                      ("samples_diagnostic", False, True)):
        dataset = SquareDataset(args.release, split="train", label_set="all13",
                                augment=augment, limit=64)
        tiles = [preview(dataset, i, diagnostic=diagnostic) for i in range(64)]
        grid = np.concatenate([np.concatenate(tiles[i:i+8], axis=1)
                               for i in range(0, 64, 8)], axis=0)
        path = output / (name + ".png")
        if not cv2.imwrite(str(path), grid):
            raise ValueError("Could not save sample grid")
        print(path, grid.shape)


if __name__ == "__main__":
    main()
