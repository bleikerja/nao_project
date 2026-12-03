import csv
import json
import math
import os
import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
COORDINATE_FILE = os.path.join(PROJECT_DIR, "generated", "roboter_bewegungsdaten.csv")
ANGLE_LIMITS_FILE = os.path.join(os.path.dirname(SCRIPT_DIR), "nao_angle_limits.json")
OUTPUT_FILE = os.path.join(PROJECT_DIR, "generated", "nao_angles.csv")

coordinate_map = {
    "LShoulderRoll": ["L_Shoulder", "L_Elbow"],
    "LElbowRoll": ["L_Shoulder", "L_Elbow", "L_Wrist"],
    "LHipRoll": ["L_Hip", "L_Knee"],
    # "LKnee"
    "RShoulderRoll": ["R_Shoulder", "R_Elbow"],
    "RElbowRoll": ["R_Shoulder", "R_Elbow", "R_Wrist"],
    "RHipRoll": ["R_Hip", "R_Knee"],
    # "RKnee"
}

MIN_SHOULDER_ROLL = 0.15  # rad, Mindestabstand des Oberarms vom Körper
UPPER_ARM = 105.0         # mm, Länge Oberarm NAO
FOREARM = 114.0           # mm, Länge Unterarm + Hand NAO (ca.)
MIN_HAND_OFFSET = 0.0     # mm, Hand darf nicht weiter innen sein als die Schulter

angles = []

def calculate_angle2(a: tuple[int, int], b: tuple[int, int], negate = True) -> float:
    a = math.atan2(b[1] - a[1], b[0] - a[0])
    a = a - math.pi / 2
    return normalize_angle((-1 if negate else 1) * a)

def calculate_angle3(a: tuple[int, int], b: tuple[int, int], c: tuple[int, int], negate = True) -> float:
    vector_ba = np.array([a[0] - b[0], a[1] - b[1]])
    vector_bc = np.array([c[0] - b[0], c[1] - b[1]])

    cos = np.dot(vector_ba, vector_bc) / (np.linalg.norm(vector_ba) * np.linalg.norm(vector_bc))

    return normalize_angle((-1 if negate else 1) * (math.pi - math.acos(cos)))

def normalize_angle(a):
    return (a + math.pi) % (2 * math.pi) - math.pi

def max_safe_bend(roll_out):
    """Maximale Ellbogenbeugung, bei der die Hand nicht in den Körper fährt."""
    x = (MIN_HAND_OFFSET - UPPER_ARM * math.sin(roll_out)) / FOREARM
    return roll_out - math.asin(min(1.0, max(-1.0, x)))

def clamp_angles_to_limits(frame, limits):
    for j in frame:
        frame[j] = min(max(frame[j], limits[j][0]), limits[j][1])


def change_angles_for_nao(row, limits):
    if row["RElbowRoll"] < -0.1 and row["RShoulderRoll"] < -math.pi / 4:
        row["RElbowRoll"] *= -1
        row["RShoulderRoll"] = min(row["RShoulderRoll"], -1.3266)
    if row["RShoulderRoll"] < -1.3265:
        row["RShoulderPitch"] = -math.pi / 2
        row["RShoulderRoll"] = -math.pi / 2 - (row["RShoulderRoll"] + 1.3265)
    else:
        row["RShoulderPitch"] = math.pi / 2
        # Kollisionsschutz: Arm nicht zu nah am Körper, Hand nicht in den Körper
        row["RShoulderRoll"] = min(row["RShoulderRoll"], -MIN_SHOULDER_ROLL)
        row["RElbowRoll"] = min(row["RElbowRoll"], max_safe_bend(-row["RShoulderRoll"]))

    if row["LElbowRoll"] > 0.1 and row["LShoulderRoll"] > math.pi / 4:
        row["LElbowRoll"] *= -1
        row["LShoulderRoll"] = max(row["LShoulderRoll"], 1.3266)
    if row["LShoulderRoll"] > 1.3265:
        row["LShoulderPitch"] = -math.pi / 2
        row["LShoulderRoll"] = math.pi / 2 - (row["LShoulderRoll"] - 1.3265)
    else:
        row["LShoulderPitch"] = math.pi / 2
        # Kollisionsschutz: Arm nicht zu nah am Körper, Hand nicht in den Körper
        row["LShoulderRoll"] = max(row["LShoulderRoll"], MIN_SHOULDER_ROLL)
        row["LElbowRoll"] = max(row["LElbowRoll"], -max_safe_bend(row["LShoulderRoll"]))
    for j in row:
        row[j] = min(max(row[j], limits[j][0]), limits[j][1])

def coordinates_to_angle():
    angles[:] = []
    with open(COORDINATE_FILE, 'r', encoding='utf-8', newline='') as file:
        reader = csv.DictReader(file)
        with open(ANGLE_LIMITS_FILE, 'r') as limits_file:
            limits = json.load(limits_file)
        for row in reader:
            angles_row = {}
            for key in coordinate_map.keys():
                points = []
                for point in coordinate_map[key]:
                    points.append((int(row[f"{point}_X"]),int(row[f"{point}_Y"])))

                if len(points) == 2:
                    angle = calculate_angle2(*points)
                else:
                    angle = calculate_angle3(*points, negate=key.startswith("R"))

                angles_row[key] = angle
            change_angles_for_nao(angles_row, limits)
            angles.append(angles_row)
    if not angles:
        raise RuntimeError("Die Koordinaten-Datei enthält keine Frames.")
    with open(OUTPUT_FILE, mode='w', newline='') as new_file:
        writer = csv.DictWriter(new_file, fieldnames=angles[0].keys())
        writer.writeheader()
        writer.writerows(angles)
    print("converted coordinates to angles")


if __name__ == "__main__":
    coordinates_to_angle()