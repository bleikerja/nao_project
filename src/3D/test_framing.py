import unittest

from framing import REQUIRED_LANDMARKS, assess_landmarks


class Landmark(object):
    def __init__(self, x=0.5, y=0.5, visibility=1.0):
        self.x = x
        self.y = y
        self.visibility = visibility


def sample_landmarks():
    landmarks = [Landmark() for _ in range(33)]
    positions = {
        0: (0.50, 0.20), 7: (0.46, 0.22), 8: (0.54, 0.22),
        11: (0.40, 0.32), 12: (0.60, 0.32),
        13: (0.34, 0.45), 14: (0.66, 0.45),
        15: (0.28, 0.55), 16: (0.72, 0.55),
        23: (0.44, 0.56), 24: (0.56, 0.56),
        25: (0.44, 0.75), 26: (0.56, 0.75),
        27: (0.42, 0.90), 28: (0.58, 0.90),
    }
    for index, (x, y) in positions.items():
        landmarks[index] = Landmark(x, y)
    return landmarks


class FramingTests(unittest.TestCase):
    def test_complete_pose_with_headroom_fits(self):
        result = assess_landmarks(sample_landmarks())
        self.assertTrue(result["detected"])
        self.assertTrue(result["full_body"])
        self.assertTrue(result["fit"])

    def test_clipped_ankle_is_not_a_full_body(self):
        landmarks = sample_landmarks()
        landmarks[27] = Landmark(0.42, 1.02)
        result = assess_landmarks(landmarks)
        self.assertFalse(result["full_body"])
        self.assertFalse(result["fit"])

    def test_pose_needs_space_above_it(self):
        landmarks = sample_landmarks()
        landmarks[15] = Landmark(0.28, 0.06)
        result = assess_landmarks(landmarks)
        self.assertTrue(result["full_body"])
        self.assertFalse(result["fit"])

    def test_low_visibility_landmark_is_rejected(self):
        landmarks = sample_landmarks()
        landmarks[28] = Landmark(0.58, 0.90, 0.2)
        result = assess_landmarks(landmarks)
        self.assertFalse(result["full_body"])

    def test_empty_pose_is_not_detected(self):
        result = assess_landmarks([])
        self.assertFalse(result["detected"])
        self.assertFalse(result["fit"])


if __name__ == "__main__":
    unittest.main()