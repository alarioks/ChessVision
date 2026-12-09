import importlib.util
from pathlib import Path

import cv2

crop_path = Path(__file__).with_name("02_crop_pixels.py")
crop_spec = importlib.util.spec_from_file_location("crop_pixels", crop_path)
crop_module = importlib.util.module_from_spec(crop_spec)
crop_spec.loader.exec_module(crop_module)

crop_board = crop_module.crop_board

aruco_path = Path(__file__).with_name("chessboard_aruco_warp.png")
manual_path = Path(__file__).with_name("chessboard_manual_warp.png")
IMAGE_PATH = aruco_path if aruco_path.exists() else manual_path
if not IMAGE_PATH.exists():
    raise FileNotFoundError(f"Could not find image: {IMAGE_PATH}")

image = cv2.imread(str(IMAGE_PATH))
if image is None:
    raise RuntimeError(f"Could not decode image: {IMAGE_PATH}")

crops = crop_board(image, 50)
crops_folder = Path(__file__).parent / "crops"
crops_folder.mkdir(parents=True, exist_ok=True)
for i, crop in enumerate(crops):
    crop_dest_path = crops_folder / f"crop_{i:02d}.png"
    cv2.imwrite(str(crop_dest_path), crop)

print(f"Saved {len(crops)} crops from {IMAGE_PATH.name} to {crops_folder}")