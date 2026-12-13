"""Real-time webcam / USB / Raspberry Pi camera inference client for EcoSort AI 2.0.

Streams frames to the local YOLO model (or posts snapshots to the FastAPI backend).
Press 'q' to quit, 's' to send current frame to /api/detection/image?auto_sort=true.
"""
import argparse
import cv2
import requests


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--api", type=str, default="http://127.0.0.1:8000")
    args = parser.parse_args()

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open camera index {args.camera}")

    print("EcoSort live camera active. Press 's' to classify via backend API, 'q' to quit.")
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        cv2.putText(frame, "EcoSort AI 2.0 | [s] Detect  [q] Quit", (16, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (16, 185, 129), 2)
        cv2.imshow("EcoSort Live Camera", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("s"):
            _, buf = cv2.imencode(".jpg", frame)
            resp = requests.post(
                f"{args.api}/api/detection/image?source=webcam&auto_sort=true",
                files={"file": ("frame.jpg", buf.tobytes(), "image/jpeg")},
                timeout=15,
            )
            print(resp.json())

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
