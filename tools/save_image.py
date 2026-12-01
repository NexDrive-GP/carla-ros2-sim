#!/usr/bin/env python3
"""Save one frame from a sensor_msgs/Image ROS 2 topic to a PNG/JPEG file.

Usage:
  python3 save_image.py [TOPIC] [OUTPUT] [--timeout SECONDS]

Defaults:
  TOPIC  = /carla/hero/CAM_B0/image
  OUTPUT = cam_b0.png

Works with bgra8/rgba8/bgr8/rgb8/mono8 (CARLA native ROS 2 uses bgra8).
No cv_bridge / OpenCV needed, only rclpy + numpy + Pillow.
"""
import argparse
import sys

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from PIL import Image as PImage


class Saver(Node):
    def __init__(self, topic):
        super().__init__("save_one_image")
        self.msg = None
        self.create_subscription(Image, topic, self.cb, qos_profile_sensor_data)

    def cb(self, msg):
        self.msg = msg


def to_rgb(msg):
    w, h, step = msg.width, msg.height, msg.step
    enc = (msg.encoding or "").lower()
    ch = {"bgra8": 4, "rgba8": 4, "bgr8": 3, "rgb8": 3, "mono8": 1}.get(enc)
    if ch is None:
        raise SystemExit(f"unsupported encoding: {msg.encoding!r}")
    buf = np.frombuffer(bytes(msg.data), dtype=np.uint8)
    if step and step != w * ch:
        buf = buf.reshape(h, step)[:, : w * ch]
    arr = buf.reshape(h, w, ch)
    if enc == "bgra8":
        arr = arr[:, :, [2, 1, 0]]
    elif enc == "rgba8":
        arr = arr[:, :, [0, 1, 2]]
    elif enc == "bgr8":
        arr = arr[:, :, ::-1]
    elif enc == "mono8":
        arr = arr[:, :, 0]
    return arr


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("topic", nargs="?", default="/carla/hero/CAM_B0/image")
    p.add_argument("output", nargs="?", default="cam_b0.png")
    p.add_argument("--timeout", type=float, default=30.0)
    a = p.parse_args(argv)

    rclpy.init()
    node = Saver(a.topic)
    import time
    t0 = time.time()
    while node.msg is None and rclpy.ok() and (time.time() - t0) < a.timeout:
        rclpy.spin_once(node, timeout_sec=0.5)
    if node.msg is None:
        node.destroy_node(); rclpy.shutdown()
        print(f"No message on {a.topic} within {a.timeout}s", file=sys.stderr)
        return 1

    m = node.msg
    arr = to_rgb(m)
    PImage.fromarray(arr).save(a.output)
    node.destroy_node(); rclpy.shutdown()
    print(f"saved {a.output}  ({m.width}x{m.height}, encoding={m.encoding}, frame_id={m.header.frame_id})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
