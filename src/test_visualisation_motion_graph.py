import importlib.util
import os
import tempfile
import unittest

import matplotlib

matplotlib.use('Agg')


PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VISUALIZER_PATH = os.path.join(
    PROJECT_DIR, 'src', '3D', 'visualisation_motion_graph.py'
)
SPEC = importlib.util.spec_from_file_location('motion_graph', VISUALIZER_PATH)
VISUALIZER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VISUALIZER)


class MotionGraphTests(unittest.TestCase):
    def write_csv(self, directory, header, rows):
        csv_path = os.path.join(directory, 'motion.csv')
        with open(csv_path, 'w', newline='', encoding='utf-8') as csv_file:
            csv_file.write(header + '\n')
            for row in rows:
                csv_file.write(row + '\n')
        return csv_path

    def test_visualizes_joint_angle_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            csv_path = self.write_csv(
                directory,
                'time,RShoulderPitch,RShoulderRoll,RElbowYaw,RElbowRoll,'
                'RWristYaw,LShoulderPitch,LShoulderRoll,LElbowYaw,LElbowRoll,'
                'LWristYaw',
                [
                    '0.1,1.0,0.1,0.0,0.5,0.0,1.1,-0.1,0.0,-0.5,0.0',
                    '0.2,0.9,0.2,0.1,0.4,0.1,1.0,-0.2,0.1,-0.4,0.1',
                ],
            )
            output_png = os.path.join(directory, 'joint_angles.png')

            result = VISUALIZER.visualize(csv_path, output_png, show=False)

            self.assertEqual(result, output_png)
            self.assertTrue(os.path.isfile(output_png))
            self.assertGreater(os.path.getsize(output_png), 0)

    def test_keeps_support_for_cartesian_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            csv_path = self.write_csv(
                directory,
                'time,R_X,R_Y,R_Z,L_X,L_Y,L_Z',
                ['0.1,0.1,0.2,0.3,-0.1,0.2,0.3',
                 '0.2,0.2,0.3,0.4,-0.2,0.3,0.4'],
            )
            output_png = os.path.join(directory, 'cartesian.png')

            result = VISUALIZER.visualize(csv_path, output_png, show=False)

            self.assertEqual(result, output_png)
            self.assertTrue(os.path.isfile(output_png))
            self.assertGreater(os.path.getsize(output_png), 0)


if __name__ == '__main__':
    unittest.main()