from __future__ import print_function

import os
import runpy
import sys


def main():
    coordinator = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "nao-video-record.py")
    )
    namespace = runpy.run_path(coordinator, run_name="nao_video_record_coordinator")
    return namespace["run_session"]("3d")


if __name__ == "__main__":
    sys.exit(main())