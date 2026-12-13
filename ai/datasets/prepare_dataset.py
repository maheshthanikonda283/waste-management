"""Prepare TACO / TrashNet / custom COCO-annotated waste datasets into YOLO format.

Splits into train/val/test sets (70/20/10) with deterministic seeding.
Usage:
    python ai/datasets/prepare_dataset.py --coco-json path/to/annotations.json --images-dir path/to/images --output-dir ai/datasets/processed
"""
import argparse
import json
import random
import shutil
from pathlib import Path

TARGET_CLASSES = [
    "plastic",
    "paper",
    "cardboard",
    "metal",
    "glass",
    "organic",
    "e-waste",
    "general",
    "hazardous",
]

KEYWORD_MAP = {
    "plastic": 0, "pet": 0, "bottle": 0, "wrapper": 0, "poly": 0, "straw": 0,
    "paper": 1, "newspaper": 1, "magazine": 1, "receipt": 1,
    "cardboard": 2, "carton": 2, "box": 2, "corrugated": 2,
    "metal": 3, "can": 3, "alu": 3, "tin": 3, "foil": 3,
    "glass": 4, "jar": 4,
    "organic": 5, "food": 5, "fruit": 5, "peel": 5, "vegetable": 5, "leaf": 5,
    "e-waste": 6, "battery": 6, "phone": 6, "cable": 6, "pcb": 6, "charger": 6,
    "hazardous": 8, "chemical": 8, "syringe": 8, "medical": 8, "paint": 8, "aerosol": 8,
}


def map_category(name: str) -> int:
    lowered = name.lower()
    for kw, idx in KEYWORD_MAP.items():
        if kw in lowered:
            return idx
    return 7  # general


def convert_coco_to_yolo(coco_json: Path, images_dir: Path, out_dir: Path, seed: int = 42) -> None:
    with coco_json.open("r", encoding="utf-8") as f:
        data = json.load(f)

    cat_map = {c["id"]: map_category(c["name"]) for c in data.get("categories", [])}
    imgs = {img["id"]: img for img in data.get("images", [])}
    anns_by_img: dict[int, list[dict]] = {}
    for ann in data.get("annotations", []):
        anns_by_img.setdefault(ann["image_id"], []).append(ann)

    img_ids = list(imgs.keys())
    random.Random(seed).shuffle(img_ids)
    n = len(img_ids)
    splits = {
        "train": img_ids[: int(n * 0.7)],
        "val": img_ids[int(n * 0.7) : int(n * 0.9)],
        "test": img_ids[int(n * 0.9) :],
    }

    for split_name, ids in splits.items():
        (out_dir / "images" / split_name).mkdir(parents=True, exist_ok=True)
        (out_dir / "labels" / split_name).mkdir(parents=True, exist_ok=True)
        copied = 0
        for img_id in ids:
            info = imgs[img_id]
            src = images_dir / info["file_name"]
            if not src.exists():
                continue
            dst_img = out_dir / "images" / split_name / src.name
            shutil.copy2(src, dst_img)
            w, h = info["width"], info["height"]
            lines = []
            for ann in anns_by_img.get(img_id, []):
                x, y, bw, bh = ann["bbox"]
                cx = (x + bw / 2.0) / w
                cy = (y + bh / 2.0) / h
                nw = bw / w
                nh = bh / h
                cls_id = cat_map.get(ann["category_id"], 7)
                lines.append(f"{cls_id} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}")
            (out_dir / "labels" / split_name / f"{src.stem}.txt").write_text("\n".join(lines), encoding="utf-8")
            copied += 1
        print(f"[{split_name}] prepared {copied} images")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Convert COCO waste annotations (e.g. TACO) to YOLO format")
    parser.add_argument("--coco-json", type=Path, required=True)
    parser.add_argument("--images-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("ai/datasets/processed"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    convert_coco_to_yolo(args.coco_json, args.images_dir, args.output_dir, args.seed)
