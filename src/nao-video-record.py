from __future__ import print_function

import json
import os
import subprocess
import sys
import tempfile
import time

import paramiko
from naoqi import ALProxy


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
GENERATED_DIR = os.path.join(PROJECT_DIR, "generated")
TWOD_DIR = os.path.join(SCRIPT_DIR, "2D")
THREED_DIR = os.path.join(SCRIPT_DIR, "3D")
REMOTE_RECORDING_DIR = "/home/nao/recordings"

ROBOT_IPS = ["192.168.200.62"]
RECORDING_ROBOT_POSITION = 1
PORT = 9559
SSH_PORT = int(os.environ.get("NAO_SSH_PORT", "22"))
ROBOT_USER = os.environ.get("NAO_USER", "nao")
ROBOT_PASS = os.environ.get("NAO_PASSWORD", "nao")
PYTHON3 = os.environ.get("NAO_PYTHON3")


def recording_robot_ip(robot_ips=None, position=None):
    if robot_ips is None:
        robot_ips = ROBOT_IPS
    if position is None:
        position = RECORDING_ROBOT_POSITION

    ips = [ip.strip() for ip in robot_ips]
    if not ips or any(not ip for ip in ips):
        raise RuntimeError("Die NAO-IP-Liste muss mindestens eine gueltige IP enthalten.")
    if len(set(ips)) != len(ips):
        raise RuntimeError("Die NAO-IP-Liste enthaelt doppelte Eintraege.")
    if not isinstance(position, int) or isinstance(position, bool):
        raise RuntimeError("RECORDING_ROBOT_POSITION muss eine ganze Zahl sein.")
    if position < 1 or position > len(ips):
        raise RuntimeError(
            "RECORDING_ROBOT_POSITION muss zwischen 1 und {0} liegen.".format(len(ips))
        )
    return ips[position - 1]


ROBOT_IP = recording_robot_ip()

CAMERA_INDEX = 0
CAMERA_RESOLUTION = 2
RGB_COLOR_SPACE = 11
CAMERA_FPS = 10
BACKUP_STEP_METERS = 0.12
MAX_BACKUP_STEPS = 5
SPEECH_TIMEOUT_SECONDS = 25
MIN_SPEECH_CONFIDENCE = 0.30

DURATIONS = {
    "ten seconds": 10,
    "twenty seconds": 20,
    "thirty seconds": 30,
    "sixty seconds": 60,
}


def python3_command():
    if PYTHON3:
        return [PYTHON3]
    if os.name == "nt":
        return ["py", "-3"]
    return ["python3"]


def ask_choice(tts, speech, memory, question, choices):
    speech.setVocabulary(choices, False)
    try:
        memory.insertData("WordRecognized", ["", 0.0])
    except Exception:
        pass

    speech.subscribe("nao-video-session")
    try:
        tts.say(question)
        deadline = time.time() + SPEECH_TIMEOUT_SECONDS
        while time.time() < deadline:
            try:
                result = memory.getData("WordRecognized")
                if result and len(result) >= 2:
                    word = str(result[0]).strip().lower()
                    confidence = float(result[1])
                    if word in choices and confidence >= MIN_SPEECH_CONFIDENCE:
                        return word
            except Exception:
                pass
            time.sleep(0.2)
        return None
    finally:
        speech.unsubscribe("nao-video-session")


def make_camera_snapshot(video_device, camera_handle):
    image = video_device.getImageRemote(camera_handle)
    if not image or len(image) < 7:
        raise RuntimeError("NAO did not return a camera image.")

    width, height, layers = int(image[0]), int(image[1]), int(image[2])
    pixels = getattr(image[6], "data", image[6])
    if layers != 3 or len(pixels) < width * height * layers:
        raise RuntimeError("NAO returned an unexpected camera image format.")

    if not os.path.isdir(GENERATED_DIR):
        os.makedirs(GENERATED_DIR)
    descriptor, image_path = tempfile.mkstemp(
        prefix="nao_frame_", suffix=".ppm", dir=GENERATED_DIR
    )
    try:
        with os.fdopen(descriptor, "wb") as image_file:
            image_file.write("P6\n{0} {1}\n255\n".format(width, height).encode("ascii"))
            image_file.write(pixels[:width * height * layers])
        return image_path
    except Exception:
        try:
            os.remove(image_path)
        except OSError:
            pass
        raise


def assess_camera_frame(video_device, camera_handle):
    image_path = make_camera_snapshot(video_device, camera_handle)
    command = python3_command() + [
        os.path.join(THREED_DIR, "check_framing.py"), image_path
    ]
    try:
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        output, error = process.communicate()
        if process.returncode != 0:
            raise RuntimeError(error.decode("utf-8", "replace"))
        return json.loads(output.decode("utf-8").strip())
    finally:
        try:
            os.remove(image_path)
        except OSError:
            pass


def clamp(value, lower, upper):
    return max(lower, min(upper, value))


def adjust_head(motion, assessment):
    if assessment.get("center_x") is None or assessment.get("center_y") is None:
        return

    yaw, pitch = motion.getAngles(["HeadYaw", "HeadPitch"], True)
    yaw += clamp((0.5 - assessment["center_x"]) * 0.35, -0.08, 0.08)
    pitch += clamp((assessment["center_y"] - 0.5) * 0.35, -0.08, 0.08)
    motion.setAngles(
        ["HeadYaw", "HeadPitch"],
        [clamp(yaw, -0.45, 0.45), clamp(pitch, -0.45, 0.30)],
        0.10,
    )
    time.sleep(0.6)


def check_framing(motion, video_device, camera_handle):
    motion.setStiffnesses("Head", 0.8)
    motion.setAngles(["HeadYaw", "HeadPitch"], [0.0, -0.10], 0.10)
    time.sleep(0.8)

    assessment = None
    for unused_attempt in range(4):
        assessment = assess_camera_frame(video_device, camera_handle)
        if assessment.get("fit"):
            return assessment
        if assessment.get("detected"):
            adjust_head(motion, assessment)
        else:
            time.sleep(0.6)
    return assessment


def download_recording(remote_path, local_path):
    ssh = connect_ssh()
    sftp = None
    try:
        sftp = ssh.open_sftp()
        sftp.get(remote_path, local_path)
    finally:
        if sftp is not None:
            sftp.close()
        ssh.close()


def connect_ssh():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(
        ROBOT_IP,
        port=SSH_PORT,
        username=ROBOT_USER,
        password=ROBOT_PASS,
        timeout=10,
    )
    return ssh


def ensure_remote_recording_dir():
    ssh = connect_ssh()
    sftp = None
    try:
        sftp = ssh.open_sftp()
        try:
            sftp.stat(REMOTE_RECORDING_DIR)
        except IOError:
            sftp.mkdir(REMOTE_RECORDING_DIR)
    finally:
        if sftp is not None:
            sftp.close()
        ssh.close()


def record_video(video_recorder, duration):
    basename = "nao_session_" + time.strftime("%Y%m%d_%H%M%S")
    ensure_remote_recording_dir()
    video_recorder.setCameraID(CAMERA_INDEX)
    video_recorder.setResolution(CAMERA_RESOLUTION)
    video_recorder.setFrameRate(CAMERA_FPS)
    video_recorder.setVideoFormat("MJPG")
    video_recorder.startRecording(REMOTE_RECORDING_DIR, basename)
    try:
        time.sleep(duration)
    finally:
        recording_info = video_recorder.stopRecording()

    remote_path = recording_info[1]
    if not remote_path.lower().endswith(".avi"):
        remote_path += ".avi"

    output_dir = os.path.join(PROJECT_DIR, "example-data")
    if not os.path.isdir(output_dir):
        os.makedirs(output_dir)
    local_path = os.path.join(output_dir, basename + ".avi")
    download_recording(remote_path, local_path)
    return local_path


def run_processing(video_path, pipeline="3d"):
    environment = os.environ.copy()
    command = python3_command()
    if pipeline == "3d":
        environment["NAO_VIDEO_PATH"] = video_path
        detector = os.path.join(THREED_DIR, "1_detect_points.py")
        converter = os.path.join(THREED_DIR, "2_coordinates_to_nao_joints.py")
        subprocess.check_call(command + [detector], cwd=THREED_DIR, env=environment)
        subprocess.check_call(command + [converter], cwd=THREED_DIR, env=environment)
    elif pipeline == "2d":
        detector = os.path.join(TWOD_DIR, "A_detect_points.py")
        converter = os.path.join(TWOD_DIR, "B_coordinates_to_angle.py")
        subprocess.check_call(
            command + [detector, video_path], cwd=TWOD_DIR, env=environment
        )
        subprocess.check_call(command + [converter], cwd=TWOD_DIR, env=environment)
    else:
        raise ValueError("Unknown video processing pipeline: " + pipeline)


def run_playback(tts, pipeline="3d"):
    if pipeline == "3d":
        player_dir = THREED_DIR
        player = os.path.join(THREED_DIR, "3_nao_make_moves.py")
    elif pipeline == "2d":
        player_dir = TWOD_DIR
        player = os.path.join(TWOD_DIR, "C_nao_make_moves.py")
    else:
        raise ValueError("Unknown video processing pipeline: " + pipeline)
    robot_ips = [ip.strip() for ip in ROBOT_IPS]
    if not robot_ips or any(not ip for ip in robot_ips):
        raise RuntimeError("Die NAO-IP-Liste muss mindestens eine gueltige IP enthalten.")
    process = subprocess.Popen(
        [sys.executable, player, "--robot-ips", ",".join(robot_ips)],
        stdin=subprocess.PIPE,
        cwd=player_dir,
    )
    if pipeline == "3d":
        unused_output, unused_error = process.communicate("ja\n")
    else:
        unused_output, unused_error = process.communicate()
    if process.returncode != 0:
        raise RuntimeError("NAO movement playback failed.")
    tts.say("The movement is finished.")


def run_session(pipeline="3d"):
    tts = None
    speech = None
    camera_handle = None
    video_device = None
    motion = None
    try:
        tts = ALProxy("ALTextToSpeech", ROBOT_IP, PORT)
        speech = ALProxy("ALSpeechRecognition", ROBOT_IP, PORT)
        memory = ALProxy("ALMemory", ROBOT_IP, PORT)
        motion = ALProxy("ALMotion", ROBOT_IP, PORT)

        tts.setLanguage("English")
        speech.setLanguage("English")
        # answer = ask_choice(
        #     tts, speech, memory, "Would you like me to start a video?", ["yes", "no"]
        # )
        # if answer != "yes":
        #     tts.say("Okay. I will not start a video.")
        #     return 0

        video_device = ALProxy("ALVideoDevice", ROBOT_IP, PORT)
        camera_handle = video_device.subscribeCamera(
            "nao_video_session", CAMERA_INDEX, CAMERA_RESOLUTION,
            RGB_COLOR_SPACE, CAMERA_FPS
        )
        tts.say("Please stand facing me and raise your arms once while I check the frame.")
        assessment = check_framing(motion, video_device, camera_handle)

        if not assessment.get("fit"):
            if not assessment.get("detected"):
                tts.say("I cannot see you. Please move into the camera view and start again.")
                return 1

            answer = ask_choice(
                tts, speech, memory,
                "I cannot see your whole body with enough space above you. Should I move back to frame your whole body?",
                ["yes", "no"],
            )
            if answer != "yes":
                tts.say("I will not record because the full movement is not in view.")
                return 0

            clear_path = ask_choice(
                tts, speech, memory,
                "Is the area behind me clear for up to sixty centimeters of slow backward movement?",
                ["yes", "no"],
            )
            if clear_path != "yes":
                tts.say("I will stay here. Please move farther away and start again.")
                return 0

            for unused_step in range(MAX_BACKUP_STEPS):
                motion.moveTo(-BACKUP_STEP_METERS, 0.0, 0.0)
                time.sleep(0.5)
                assessment = check_framing(motion, video_device, camera_handle)
                if assessment.get("fit"):
                    break
            if not assessment.get("fit"):
                tts.say("I could not fit your whole body safely. Please reposition and start again.")
                return 1

        video_device.unsubscribe(camera_handle)
        camera_handle = None
        tts.say("Your whole body fits in the frame. I am ready to record.")
        # duration_words = list(DURATIONS.keys())
        # duration_answer = ask_choice(
        #     tts, speech, memory,
        #     "How long should I record? Say ten seconds, twenty seconds, thirty seconds, or sixty seconds.",
        #     duration_words,
        # )
        # if duration_answer not in DURATIONS:
        #     tts.say("I did not hear a supported recording time. I will cancel.")
        #     return 0

        duration = 10 #DURATIONS[duration_answer]
        tts.say("Recording for {0} seconds. Please begin your movement now.".format(duration))
        video_recorder = ALProxy("ALVideoRecorder", ROBOT_IP, PORT)
        video_path = record_video(video_recorder, duration)
        tts.say("The video is on the computer. I am analyzing the movement now.")
        run_processing(video_path, pipeline)

        answer = ask_choice(
            tts, speech, memory,
            "The analysis is ready. Would you like me to copy the movement?",
            ["yes", "no"],
        )
        answer = "yes"
        if answer == "yes":
            run_playback(tts, pipeline)
        else:
            tts.say("The movement is ready, but I will not play it now.")
        return 0
    except Exception as error:
        print("Video session failed: {0}".format(error))
        if tts is not None:
            try:
                tts.say("The video session failed. Please check the computer and robot connection.")
            except Exception:
                pass
        return 1
    finally:
        if video_device is not None and camera_handle is not None:
            try:
                video_device.unsubscribe(camera_handle)
            except Exception:
                pass


if __name__ == "__main__":
    sys.exit(run_session("2d"))
