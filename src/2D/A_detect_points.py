# -*- coding: utf-8 -*-
import os
import sys

import cv2
import pandas as pd
from ultralytics import YOLO
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
MODEL_PATH = os.path.join(SCRIPT_DIR, "..", "yolov8n-pose.pt")
OUTPUT_FILE = os.path.join(PROJECT_DIR, "generated", "roboter_bewegungsdaten.csv")


def detect_points(video_path):
    # 1. Kompaktes YOLO-Pose Modell laden (Nano-Version)
    # Das 'n' Modell ist extrem leichtgewichtig und ideal für die CPU-Nutzung optimiert.
    print("Lade YOLOv8-Pose Modell...")
    model = YOLO(MODEL_PATH)

    # 2. Ihr aufgenommenes Video laden
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise IOError("Das Video konnte nicht geöffnet werden: " + video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    print(fps)

    # Namensliste der 17 Keypoints (Standard COCO-Format von YOLO)
    KEYPOINT_NAMES = [
        "Nose", "L_Eye", "R_Eye", "L_Ear", "R_Ear",
        "L_Shoulder", "R_Shoulder", "L_Elbow", "R_Elbow",
        "L_Wrist", "R_Wrist", "L_Hip", "R_Hip",
        "L_Knee", "R_Knee", "L_Ankle", "R_Ankle"
    ]

    all_frames_data = []
    frame_count = 0

    print(f"Starte Videoanalyse auf der CPU für: {video_path}")
    start_time = time.time()

    try:
        while cap.isOpened():
            success, frame = cap.read()
            if not success:
                break

            frame_count += 1

            # 3. KI-Erkennung explizit auf der CPU ausführen
            # device='cpu' erzwingt die Ausführung ohne Grafikkarte.
            results = model(frame, device='cpu', verbose=False)

            for result in results:
                # Prüfen, ob eine Person im Frame gefunden wurde
                if result.keypoints is not None and len(result.keypoints.xy) > 0:
                    # Holt die 2D-Pixelkoordinaten [X, Y] der Gelenke der ersten erkannten Person
                    joints = result.keypoints.xy[0].cpu().numpy()

                    # Zeilen-Dictionary für diesen Frame erstellen
                    frame_row = {"Frame": frame_count}

                    # Koordinaten für jedes Gelenk in die Zeile eintragen
                    for idx, name in enumerate(KEYPOINT_NAMES):
                        if idx < len(joints):
                            frame_row[f"{name}_X"] = int(joints[idx][0])
                            frame_row[f"{name}_Y"] = int(joints[idx][1])
                        else:
                            # Falls ein Gelenk nicht im Bild ist, wird es mit 0 markiert
                            frame_row[f"{name}_X"] = 0
                            frame_row[f"{name}_Y"] = 0

                    all_frames_data.append(frame_row)
    finally:
        cap.release()

    # 4. Daten in eine übersichtliche CSV-Struktur bringen und speichern
    if not all_frames_data:
        raise RuntimeError("Im Video wurden keine Person-Bewegungsdaten erkannt.")

    df = pd.DataFrame(all_frames_data)
    output_dir = os.path.dirname(OUTPUT_FILE)
    if not os.path.isdir(output_dir):
        os.makedirs(output_dir)
    df.to_csv(OUTPUT_FILE, index=False)

    elapsed_time = time.time() - start_time
    print("\nErfolgreich beendet!")
    print(f"{frame_count} Frames in {elapsed_time:.2f} Sekunden auf der CPU verarbeitet.")
    print(f"Datei gespeichert unter: {OUTPUT_FILE}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        input_video = os.path.abspath(sys.argv[1])
    else:
        input_video = os.path.join(
            PROJECT_DIR, "example-data", "downloaded_video_2_hell.avi"
        )
    detect_points(input_video)