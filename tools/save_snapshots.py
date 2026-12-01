#!/usr/bin/env python3
"""Save one snapshot from every hero camera in a single run.

Usage:
  python3 save_snapshots.py [--output-dir DIR] [--camera CAM ...] [--timeout SECONDS]

Defaults:
  cameras    = B0 F0 L0 L1 L2 R0 R1 R2   (all 8 hero cameras)
  output-dir = snapshots/<YYYYmmdd-HHMMSS>/

For each camera it writes:
  <CAM>.png               decoded image   (from /carla/hero/<CAM>/image)
  <CAM>_camera_info.json  width/height/k/d/p/r (from /carla/hero/<CAM>/camera_info)

All cameras are subscribed at once, so every saved frame comes from roughly
the same moment. Works with bgra8/rgba8/bgr8/rgb8/mono8 (CARLA native ROS 2
uses bgra8). No cv_bridge / OpenCV needed, only rclpy + numpy + Pillow.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image
from PIL import Image as PImage

# Reuse the exact conversion from save_image.py regardless of CWD.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from save_image import to_rgb  # noqa: E402

CAMERAS = ["CAM_B0", "CAM_F0", "CAM_L0", "CAM_L1", "CAM_L2", "CAM_R0", "CAM_R1", "CAM_R2"]
IMAGE_TOPIC = "/carla/hero/{cam}/image"
INFO_TOPIC = "/carla/hero/{cam}/camera_info"


class Snapshotter(Node):
    def __init__(self, cams, want_info):
        super().__init__("save_snapshots")
        self.images = {}
        self.infos = {}
        self.want_info = want_info
        for cam in cams:
            self.create_subscription(
                Image, IMAGE_TOPIC.format(cam=cam), self._image_cb(cam), qos_profile_sensor_data
            )
            if want_info:
                self.create_subscription(
                    CameraInfo,
                    INFO_TOPIC.format(cam=cam),
                    self._info_cb(cam),
                    qos_profile_sensor_data,
                )

    def _image_cb(self, cam):
        return lambda msg: self.images.setdefault(cam, msg)

    def _info_cb(self, cam):
        return lambda msg: self.infos.setdefault(cam, msg)

    def done(self, cams):
        have = set(self.images)
        if self.want_info:
            have &= set(self.infos)
        return have >= set(cams)


def info_dict(msg):
    return {
        "frame_id": msg.header.frame_id,
        "width": msg.width,
        "height": msg.height,
        "distortion_model": msg.distortion_model,
        "d": list(msg.d),
        "k": list(msg.k),
        "r": list(msg.r),
        "p": list(msg.p),
    }


def main(argv):
    p = argparse.ArgumentParser(description="Snapshot every hero camera.")
    p.add_argument(
        "--output-dir",
        default=None,
        help="Directory for the snapshots (default: snapshots/<timestamp>)",
    )
    p.add_argument(
        "--camera",
        action="append",
        choices=[c.replace("CAM_", "") for c in CAMERAS] + CAMERAS,
        help="Only this camera (repeatable), e.g. --camera B0 --camera F0",
    )
    p.add_argument("--timeout", type=float, default=30.0, help="Seconds to wait for frames")
    p.add_argument(
        "--no-camera-info",
        action="store_true",
        help="Save images only, skip the camera_info JSON files",
    )
    a = p.parse_args(argv)

    cams = [c if c.startswith("CAM_") else f"CAM_{c}" for c in a.camera] if a.camera else CAMERAS
    want_info = not a.no_camera_info
    out_dir = Path(a.output_dir) if a.output_dir else Path("snapshots") / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)

    rclpy.init()
    node = Snapshotter(cams, want_info)
    t0 = time.time()
    while not node.done(cams) and rclpy.ok() and (time.time() - t0) < a.timeout:
        rclpy.spin_once(node, timeout_sec=0.5)

    missing = [c for c in cams if c not in node.images or (want_info and c not in node.infos)]
    rc = 0
    for cam in cams:
        msg = node.images.get(cam)
        if msg is None:
            print(f"{cam}: no image within {a.timeout}s", file=sys.stderr)
            rc = 1
            continue
        img_path = out_dir / f"{cam}.png"
        PImage.fromarray(to_rgb(msg)).save(img_path)
        detail = f"{msg.width}x{msg.height}, {msg.encoding}, frame={msg.header.frame_id}"
        if want_info:
            info = node.infos.get(cam)
            if info is None:
                print(f"{cam}: no camera_info within {a.timeout}s", file=sys.stderr)
                rc = 1
            else:
                (out_dir / f"{cam}_camera_info.json").write_text(
                    json.dumps(info_dict(info), indent=2) + "\n"
                )
                detail += f", info={info.width}x{info.height} {info.distortion_model}"
        print(f"{cam}: saved {img_path}  ({detail})")

    if missing:
        print(f"missing: {', '.join(missing)}", file=sys.stderr)

    node.destroy_node()
    rclpy.shutdown()
    print(f"output: {out_dir.resolve()}")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
