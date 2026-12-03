# -*- coding: utf-8 -*-
import argparse
import csv
import os
import sys
import threading

from naoqi import ALProxy  # Benötigt die NAOqi SDK (Python 2.7 Umgebung)

# Playback-NAOs: dieselben Winkel werden parallel an alle Adressen gesendet.
PLAYBACK_ROBOT_IPS = ["192.168.200.62", "192.168.200.59", "192.168.200.66"]
PORT = 9559
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
ANGLE_FILE = os.path.join(PROJECT_DIR, "generated", "nao_angles.csv")

# --- Timing ---
FRAME_DURATION = 0.1    # Sekunden pro Frame
START_DELAY = 1.0       # Zeit, um von StandInit in den ersten Frame zu fahren
PLAYBACK_SPEED = 0.5    # 0.5 = halb so schnell wie die Originalbewegung
MAX_SPEED = 3.0         # rad/s, maximale Geschwindigkeit pro Gelenk

JOINT_NAMES = ["ShoulderPitch", "ShoulderRoll", "ElbowRoll"]
JOINTS = (["L" + j for j in JOINT_NAMES] + ["R" + j for j in JOINT_NAMES])


def parse_robot_ips(arguments):
    parser = argparse.ArgumentParser()
    parser.add_argument("--robot-ips", help="Kommagetrennte Playback-NAO-IPs")
    options = parser.parse_args(arguments)
    if options.robot_ips is None:
        robot_ips = list(PLAYBACK_ROBOT_IPS)
    else:
        robot_ips = [ip.strip() for ip in options.robot_ips.split(",")]
    if not robot_ips or any(not ip for ip in robot_ips):
        raise RuntimeError("Mindestens eine gueltige Playback-NAO-IP ist erforderlich.")
    if len(set(robot_ips)) != len(robot_ips):
        raise RuntimeError("Die Playback-NAO-IP-Liste enthaelt doppelte Eintraege.")
    return robot_ips


def read_frames(path):
    with open(path, 'r') as f:
        return [dict((k, float(v)) for k, v in row.items()) for row in csv.DictReader(f)]

def rate_limit(frames, start, times):
    """Begrenzt die Winkeländerung pro Frame."""
    previous, previous_time = start, 0.0
    for frame, t in zip(frames, times):
        max_step = MAX_SPEED * (t - previous_time)
        for j in frame:
            delta = frame[j] - previous[j]
            frame[j] = previous[j] + min(max(delta, -max_step), max_step)
        previous, previous_time = frame, t


def make_moves(robot_ips=None):
    if robot_ips is None:
        robot_ips = PLAYBACK_ROBOT_IPS
    if not robot_ips:
        raise RuntimeError("Mindestens eine Playback-NAO-IP muss eingetragen sein.")
    if len(set(robot_ips)) != len(robot_ips):
        raise RuntimeError("Die Playback-NAO-IP-Liste enthält doppelte Einträge.")

    source_frames = []
    for row in read_frames(ANGLE_FILE):
        source_frames.append(dict((joint, row[joint]) for joint in JOINTS))
    if not source_frames:
        raise RuntimeError("Die Winkeldatei enthält keine Bewegungs-Frames.")

    frame_times = [START_DELAY + i * FRAME_DURATION for i in range(len(source_frames))]
    times = [frame_time / PLAYBACK_SPEED for frame_time in frame_times]
    robots = []
    preparation_failures = []
    try:
        def prepare_robot(robot_ip):
            try:
                motion_proxy = ALProxy("ALMotion", robot_ip, PORT)
                bg_movement = ALProxy("ALBackgroundMovement", robot_ip, PORT)
                posture = ALProxy("ALRobotPosture", robot_ip, PORT)
                robot = {
                    "ip": robot_ip,
                    "motion": motion_proxy,
                    "background": bg_movement,
                }
                robots.append(robot)

                bg_movement.setEnabled(False)
                if not posture.goToPosture("StandInit", 1.0):
                    raise RuntimeError(
                        "StandInit konnte auf {0} nicht erreicht werden.".format(robot_ip)
                    )
                motion_proxy.setCollisionProtectionEnabled("Arms", True)
                motion_proxy.stiffnessInterpolation(
                    JOINTS + ["LElbowYaw", "RElbowYaw"], 1.0, 0.5
                )

                # ElbowYaw einmal auf 0: Ellbogen beugt dann in der Frontalebene
                motion_proxy.angleInterpolation(
                    ["LElbowYaw", "RElbowYaw"], [0.0, 0.0], 1.0, True
                )
                start_angles = dict(zip(JOINTS, motion_proxy.getAngles(JOINTS, True)))
                frames = [dict(frame) for frame in source_frames]
                rate_limit(frames, start_angles, frame_times)
                robot["angle_lists"] = [
                    [frame[joint] for frame in frames] for joint in JOINTS
                ]
            except Exception as error:
                preparation_failures.append((robot_ip, str(error)))

        preparation_threads = [
            threading.Thread(target=prepare_robot, args=(robot_ip,))
            for robot_ip in robot_ips
        ]
        for thread in preparation_threads:
            thread.start()
        for thread in preparation_threads:
            thread.join()

        if preparation_failures:
            raise RuntimeError(
                "Vorbereitung der NAOs fehlgeschlagen: {0}".format(preparation_failures)
            )

        start_gate = threading.Event()
        failures = []

        def play_on_robot(robot):
            start_gate.wait()
            try:
                robot["motion"].angleInterpolation(
                    JOINTS, robot["angle_lists"], [times] * len(JOINTS), True
                )
            except Exception as error:
                failures.append((robot["ip"], str(error)))

        threads = [
            threading.Thread(target=play_on_robot, args=(robot,))
            for robot in robots
        ]
        for thread in threads:
            thread.start()
        start_gate.set()
        for thread in threads:
            thread.join()

        if failures:
            raise RuntimeError("Playback fehlgeschlagen: {0}".format(failures))
        print("Bewegung auf allen NAOs beendet.")
    finally:
        for robot in robots:
            try:
                robot["background"].setEnabled(True)
            except Exception as error:
                print(
                    "Hintergrundbewegung auf {0} konnte nicht aktiviert werden: {1}".format(
                        robot["ip"], error
                    )
                )

if __name__ == "__main__":
    make_moves(parse_robot_ips(sys.argv[1:]))
