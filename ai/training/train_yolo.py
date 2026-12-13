"""Train and export a YOLOv8 waste detection model using Ultralytics.

Usage:
    python ai/training/train_yolo.py --data ai/datasets/waste.yaml --model yolov8n.pt --epochs 50
"""
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=str, default="ai/datasets/waste.yaml")
    parser.add_argument("--model", type=str, default="yolov8n.pt")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--export-onnx", action="store_true")
    parser.add_argument("--output-dir", type=str, default="ai/models")
    args = parser.parse_args()

    from ultralytics import YOLO

    model = YOLO(args.model)
    results = model.train(
        data=args.data,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        project=args.output_dir,
        name="ecosort_yolo",
        augment=True,
        hsv_h=0.015,
        hsv_s=0.6,
        hsv_v=0.4,
        fliplr=0.5,
    )
    print("Training complete:", results.save_dir)

    if args.export_onnx:
        best_pt = Path(results.save_dir) / "weights" / "best.pt"
        exported = YOLO(str(best_pt)).export(format="onnx", imgsz=args.imgsz, simplify=True)
        print("ONNX exported to:", exported)


if __name__ == "__main__":
    main()
