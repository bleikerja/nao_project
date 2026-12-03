import importlib.util
import os
import sys
import threading
import types
import unittest
from unittest import mock


PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COORDINATOR_PATH = os.path.join(PROJECT_DIR, "src", "nao-video-record.py")
THREED_ENTRY_PATH = os.path.join(PROJECT_DIR, "src", "3D", "nao-video-record.py")
TWOD_ENTRY_PATH = os.path.join(PROJECT_DIR, "src", "2D", "nao-video-record.py")
TWOD_PLAYER_PATH = os.path.join(PROJECT_DIR, "src", "2D", "C_nao_make_moves.py")
THREED_PLAYER_PATH = os.path.join(PROJECT_DIR, "src", "3D", "3_nao_make_moves.py")


def load_coordinator():
    naoqi_stub = types.ModuleType("naoqi")
    naoqi_stub.ALProxy = mock.Mock()
    stubs = {
        "naoqi": naoqi_stub,
        "paramiko": types.ModuleType("paramiko"),
    }
    spec = importlib.util.spec_from_file_location("nao_video_record_test", COORDINATOR_PATH)
    coordinator = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, stubs):
        spec.loader.exec_module(coordinator)
    return coordinator


def load_entry(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    return entry


def load_2d_player():
    naoqi_stub = types.ModuleType("naoqi")
    naoqi_stub.ALProxy = mock.Mock()
    spec = importlib.util.spec_from_file_location("nao_2d_player_test", TWOD_PLAYER_PATH)
    player = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {"naoqi": naoqi_stub}):
        spec.loader.exec_module(player)
    return player


def load_3d_player():
    naoqi_stub = types.ModuleType("naoqi")
    naoqi_stub.ALProxy = mock.Mock()
    spec = importlib.util.spec_from_file_location("nao_3d_player_test", THREED_PLAYER_PATH)
    player = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {"naoqi": naoqi_stub}):
        spec.loader.exec_module(player)
    return player


class ProcessingPipelineTests(unittest.TestCase):
    def setUp(self):
        self.coordinator = load_coordinator()
        self.python3 = mock.patch.object(
            self.coordinator, "python3_command", return_value=["python3"]
        )
        self.python3.start()
        self.addCleanup(self.python3.stop)
        self.check_call = mock.patch.object(self.coordinator.subprocess, "check_call")
        self.check_call_mock = self.check_call.start()
        self.addCleanup(self.check_call.stop)

    def test_runs_3d_detector_and_converter_with_recording_path(self):
        video_path = os.path.join(PROJECT_DIR, "example-data", "session.avi")

        self.coordinator.run_processing(video_path, "3d")

        calls = self.check_call_mock.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][0][0][-1], os.path.join(
            PROJECT_DIR, "src", "3D", "1_detect_points.py"
        ))
        self.assertEqual(calls[1][0][0][-1], os.path.join(
            PROJECT_DIR, "src", "3D", "2_coordinates_to_nao_joints.py"
        ))
        self.assertEqual(calls[0][1]["env"]["NAO_VIDEO_PATH"], video_path)
        self.assertEqual(calls[0][1]["cwd"], os.path.join(PROJECT_DIR, "src", "3D"))

    def test_runs_2d_detector_with_recording_path_then_converter(self):
        video_path = os.path.join(PROJECT_DIR, "example-data", "session.avi")

        self.coordinator.run_processing(video_path, "2d")

        calls = self.check_call_mock.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][0][0][-2:], [
            os.path.join(PROJECT_DIR, "src", "2D", "A_detect_points.py"),
            video_path,
        ])
        self.assertEqual(calls[1][0][0][-1], os.path.join(
            PROJECT_DIR, "src", "2D", "B_coordinates_to_angle.py"
        ))
        self.assertTrue(all(call[1]["cwd"] == os.path.join(PROJECT_DIR, "src", "2D")
                            for call in calls))

    def test_rejects_unknown_pipeline(self):
        with self.assertRaises(ValueError):
            self.coordinator.run_processing("unused.avi", "other")
        self.check_call_mock.assert_not_called()

    def test_recording_robot_is_selected_by_one_based_list_position(self):
        self.assertEqual(
            self.coordinator.recording_robot_ip(["nao-a", "nao-b"], 2),
            "nao-b",
        )
        with self.assertRaises(RuntimeError):
            self.coordinator.recording_robot_ip(["nao-a", "nao-b"], 3)

    def test_playback_launch_receives_coordinator_robot_list(self):
        self.coordinator.ROBOT_IPS = ["nao-a", "nao-b"]
        process = mock.Mock(returncode=0)
        process.communicate.return_value = (None, None)
        with mock.patch.object(self.coordinator.subprocess, "Popen", return_value=process) as popen:
            self.coordinator.run_playback(mock.Mock(), "3d")

        command = popen.call_args[0][0]
        self.assertEqual(command[-2:], ["--robot-ips", "nao-a,nao-b"])

    def test_2d_playback_launch_receives_coordinator_robot_list(self):
        self.coordinator.ROBOT_IPS = ["nao-a", "nao-b"]
        process = mock.Mock(returncode=0)
        process.communicate.return_value = (None, None)
        with mock.patch.object(self.coordinator.subprocess, "Popen", return_value=process) as popen:
            self.coordinator.run_playback(mock.Mock(), "2d")

        command = popen.call_args[0][0]
        self.assertEqual(command[-2:], ["--robot-ips", "nao-a,nao-b"])

    def test_playback_ip_list_is_optional_for_standalone_player(self):
        player = load_2d_player()
        self.assertTrue(player.PLAYBACK_ROBOT_IPS)
        player.PLAYBACK_ROBOT_IPS = ["local-a", "local-b"]

        self.assertEqual(player.parse_robot_ips([]), ["local-a", "local-b"])
        self.assertEqual(
            player.parse_robot_ips(["--robot-ips", "coordinator-a, coordinator-b"]),
            ["coordinator-a", "coordinator-b"],
        )

    def test_3d_player_uses_local_ips_without_override(self):
        player = load_3d_player()
        player.PLAYBACK_ROBOT_IPS = ["local-a"]

        self.assertEqual(player.parse_robot_ips([]), ["local-a"])
        self.assertEqual(
            player.parse_robot_ips(["--robot-ips", "coordinator-a,coordinator-b"]),
            ["coordinator-a", "coordinator-b"],
        )

    def test_3d_entry_selects_3d_pipeline(self):
        entry = load_entry(THREED_ENTRY_PATH, "nao_video_record_3d_entry")
        run_session = mock.Mock(return_value=0)
        with mock.patch.object(entry.runpy, "run_path", return_value={
            "run_session": run_session,
        }) as run_path:
            self.assertEqual(entry.main(), 0)

        self.assertEqual(run_path.call_args[1]["run_name"], "nao_video_record_coordinator")
        run_session.assert_called_once_with("3d")

    def test_2d_entry_selects_2d_pipeline(self):
        entry = load_entry(TWOD_ENTRY_PATH, "nao_video_record_2d_entry")
        run_session = mock.Mock(return_value=0)
        with mock.patch.object(entry.runpy, "run_path", return_value={
            "run_session": run_session,
        }) as run_path:
            self.assertEqual(entry.main(), 0)

        self.assertEqual(run_path.call_args[1]["run_name"], "nao_video_record_coordinator")
        run_session.assert_called_once_with("2d")


class TwoDimensionalPlaybackTests(unittest.TestCase):
    def setUp(self):
        self.player = load_2d_player()
        self.ips = ["nao-a", "nao-b"]
        self.player.PLAYBACK_ROBOT_IPS = self.ips
        self.proxies = {}

        def make_proxy(service, robot_ip, port):
            proxy = mock.Mock()
            if service == "ALMotion":
                proxy.getAngles.return_value = [0.0] * len(self.player.JOINTS)
            if service == "ALRobotPosture":
                proxy.goToPosture.return_value = True
            self.proxies[(service, robot_ip)] = proxy
            return proxy

        self.player.ALProxy = make_proxy
        self.player.read_frames = mock.Mock(return_value=[
            dict((joint, 0.1) for joint in self.player.JOINTS),
            dict((joint, 0.2) for joint in self.player.JOINTS),
        ])

    def test_sends_same_trajectory_to_each_robot(self):
        self.player.make_moves()

        trajectories = []
        for robot_ip in self.ips:
            motion = self.proxies[("ALMotion", robot_ip)]
            playback_calls = [
                call for call in motion.angleInterpolation.call_args_list
                if call[0][0] == self.player.JOINTS
            ]
            self.assertEqual(len(playback_calls), 1)
            trajectories.append(playback_calls[0][0][1])
            self.proxies[("ALBackgroundMovement", robot_ip)].setEnabled.assert_called_with(True)

        self.assertEqual(trajectories[0], trajectories[1])

    def test_plays_same_rate_limited_trajectory_at_half_speed(self):
        self.player.read_frames.return_value = [
            dict((joint, angle) for joint in self.player.JOINTS)
            for angle in (1.0, 2.0, 3.0)
        ]

        self.player.make_moves()

        for robot_ip in self.ips:
            motion = self.proxies[("ALMotion", robot_ip)]
            playback_call = [
                call for call in motion.angleInterpolation.call_args_list
                if call[0][0] == self.player.JOINTS
            ][0]
            self.assertEqual(playback_call[0][2], [[2.0, 2.2, 2.4]] * len(self.player.JOINTS))
            for actual, expected in zip(playback_call[0][1][0], [1.0, 1.3, 1.6]):
                self.assertAlmostEqual(actual, expected)

    def test_rejects_empty_robot_list(self):
        self.player.PLAYBACK_ROBOT_IPS = []
        with self.assertRaises(RuntimeError):
            self.player.make_moves()

    def test_prepares_all_robots_concurrently_before_playback(self):
        barrier = threading.Barrier(len(self.ips))
        prepared = set()
        make_proxy = self.player.ALProxy

        def make_concurrent_proxy(service, robot_ip, port):
            proxy = make_proxy(service, robot_ip, port)
            if service == "ALRobotPosture":
                def go_to_posture(name, speed):
                    barrier.wait(timeout=2)
                    return True
                proxy.goToPosture.side_effect = go_to_posture
            if service == "ALMotion":
                def get_angles(joints, use_sensors):
                    prepared.add(robot_ip)
                    return [0.0] * len(joints)
                def angle_interpolation(joints, angle_lists, times, absolute):
                    if joints == self.player.JOINTS:
                        self.assertEqual(prepared, set(self.ips))
                proxy.getAngles.side_effect = get_angles
                proxy.angleInterpolation.side_effect = angle_interpolation
            return proxy

        self.player.ALProxy = make_concurrent_proxy

        self.player.make_moves()


class ThreeDimensionalPlaybackTests(unittest.TestCase):
    def test_prepares_all_robots_concurrently_before_playback(self):
        player = load_3d_player()
        ips = ["nao-a", "nao-b"]
        barrier = threading.Barrier(len(ips))
        prepared = set()
        proxies = {}

        def make_proxy(service, robot_ip, port):
            proxy = mock.Mock()
            if service == "ALRobotPosture":
                def go_to_posture(name, speed):
                    if speed == 0.5:
                        barrier.wait(timeout=2)
                    return True
                proxy.goToPosture.side_effect = go_to_posture
            if service == "ALMotion":
                def wb_enable(enabled):
                    if enabled is False:
                        prepared.add(robot_ip)
                def angle_interpolation(joints, angles, times, absolute):
                    self.assertEqual(prepared, set(ips))
                proxy.wbEnable.side_effect = wb_enable
                proxy.angleInterpolation.side_effect = angle_interpolation
            proxies[(service, robot_ip)] = proxy
            return proxy

        player.ALProxy = make_proxy
        player.read_csv = mock.Mock(return_value=(
            ["time"] + player.JOINT_ORDER,
            [{"time": "0.1"}],
        ))
        player.prepare_times = mock.Mock(return_value=[0.1])
        player.detect_mode = mock.Mock(return_value=("joints", player.JOINT_ORDER))
        player.load_joint_trajectory = mock.Mock(return_value=(
            ["HeadYaw"], [[0.0]], [[0.1]],
        ))
        player.ask_user = mock.Mock(return_value="ja")

        with mock.patch.object(player.os.path, "isfile", return_value=True):
            with mock.patch.object(player.time, "sleep"):
                player.main(ips)


if __name__ == "__main__":
    unittest.main()