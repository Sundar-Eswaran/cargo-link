"""
train_damage.py — Container damage detection (YOLOv8 Nano)

REQUIRES REAL IMAGES. This script will not produce a meaningful model until you have:
  1. Downloaded a real dataset into 01_REAL_PUBLIC_DATA/container_damage/
     (Roboflow "Container Damage Detection", YOLOv8 format — see its README.txt)
  2. Optionally added your own photos to 02_REAL_CUSTOM_IMAGES/ and merged them in.

Install: pip install ultralytics

Usage:
  python train_damage.py
"""
from pathlib import Path

DATA_YAML = Path(__file__).resolve().parents[1] / "01_REAL_PUBLIC_DATA" / "container_damage" / "data.yaml"

def main():
    if not DATA_YAML.exists():
        raise FileNotFoundError(
            f"{DATA_YAML} not found. Download the real Roboflow dataset first — "
            "see 01_REAL_PUBLIC_DATA/container_damage/README.txt"
        )
    from ultralytics import YOLO

    model = YOLO("yolov8n.pt")  # lightweight, mobile-friendly base weights
    model.train(
        data=str(DATA_YAML),
        epochs=50,
        imgsz=640,
        batch=16,
        project="runs/damage_detection",
        name="yolov8n_container_damage",
    )
    # Export for Edge AI deployment (mobile inference)
    model.export(format="tflite")   # or format="onnx"

if __name__ == "__main__":
    main()
