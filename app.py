"""Run the virtual try-on desktop application."""
import argparse
from pathlib import Path
import sys
import time

import cv2
import numpy as np

from geometry import camera_matrix, estimate_pose, measurements
from wardrobe import Wardrobe
WINDOW = "AR Virtual Try-On"


def positive(value):
    number = float(value)
    if not np.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("expected a finite positive number")
    return number


def anchor(value):
    try:
        x, y = map(float, value.split(","))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected X,Y fractions") from exc
    if not (0 <= x <= 1 and 0 <= y <= 1):
        raise argparse.ArgumentTypeError("anchor fractions must be between 0 and 1")
    return x, y


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    for category, default_anchor in [("glasses", (0.5, 0.49)), ("hat", (0.5, 0.78))]:
        parser.add_argument(f"--{category}", type=Path,
                            help="transparent PNG or untextured OBJ")
        parser.add_argument(f"--{category}-anchor", type=anchor, default=default_anchor,
                            help="PNG attachment point as X,Y fractions")
        parser.add_argument(f"--{category}-scale", type=positive, default=1)
    parser.add_argument("--jewelry-scale", type=positive, default=1)
    calibration = parser.add_mutually_exclusive_group()
    calibration.add_argument("--marker-mm", type=positive,
                             help="outer black width of ArUco DICT_4X4_50 marker ID 0")
    calibration.add_argument("--px-per-mm", type=positive,
                             help="known image scale at a fixed face distance")
    parser.add_argument("--no-mirror", action="store_true")
    args = parser.parse_args()
    if min(args.width, args.height) <= 0 or args.camera < 0:
        parser.error("width and height must be positive and camera index must be nonnegative")
    return args


def marker_scale(frame, detector, marker_mm):
    corners, ids, _ = detector.detectMarkers(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    if ids is None:
        return None
    matches = np.flatnonzero(ids.ravel() == 0)
    if len(matches) != 1:
        return None
    corners = corners[matches[0]].reshape(4, 2)
    edges = np.roll(corners, -1, axis=0) - corners
    sides = np.linalg.norm(edges, axis=1)
    if sides.min() < 25 or sides.max() / sides.min() > 1.12:
        return None
    unit_edges = edges / sides[:, None]
    if np.max(abs(np.sum(unit_edges * np.roll(unit_edges, -1, axis=0), axis=1))) > 0.15:
        return None
    return float(sides.mean() / marker_mm)


CONTROLS = (
    ("g", "Glasses", "glasses"),
    ("h", "Headwear", "hat"),
    ("j", "Jewelry", "jewelry"),
    ("0", "Clear", None),
)
BUTTON_LEFT = 10
BUTTON_TOP = 10
BUTTON_WIDTH = 248
BUTTON_HEIGHT = 26
BUTTON_STEP = 30


def accessory_key_at(x, y):
    row, offset = divmod(y - BUTTON_TOP, BUTTON_STEP)
    if (BUTTON_LEFT <= x < BUTTON_LEFT + BUTTON_WIDTH and
            0 <= row < len(CONTROLS) and offset < BUTTON_HEIGHT):
        return CONTROLS[row][0]
    return None


def handle_mouse(event, x, y, flags, wardrobe):
    if event == cv2.EVENT_LBUTTONUP:
        key = accessory_key_at(x, y)
        if key is not None:
            wardrobe.select(key)


def draw_hud(frame, values, pose, scale, marker_enabled, wardrobe):
    for i, (key, label, category) in enumerate(CONTROLS):
        top = BUTTON_TOP + BUTTON_STEP * i
        cv2.rectangle(frame, (BUTTON_LEFT, top),
                      (BUTTON_LEFT + BUTTON_WIDTH - 1, top + BUTTON_HEIGHT - 1),
                      (41, 33, 29), cv2.FILLED)
        text = f"[{key.upper()}] {label}"
        if category is not None:
            text += f"   {wardrobe.label(category)}"
        cv2.putText(frame, text, (BUTTON_LEFT + 8, top + 18), cv2.FONT_HERSHEY_SIMPLEX,
                    0.48, (248, 244, 237), 1, cv2.LINE_AA)
    lines = []
    if values is None:
        lines.append("Face not detected")
    else:
        if pose is not None:
            lines.append(f"Yaw {pose.yaw:+.1f}   Pitch {pose.pitch:+.1f}   Roll {pose.roll:+.1f} deg")
        else:
            lines.append("Pose unavailable")
        for name, value in values.items():
            metric = f"  ~{value / scale:.1f} mm" if scale else ""
            lines.append(f"{name}  {value:.1f} px{metric}")
        if not scale:
            lines.append("Face camera with marker at face depth" if marker_enabled
                         else "Millimeters require calibration")
    for i, line in enumerate(lines):
        origin = (12, BUTTON_TOP + len(CONTROLS) * BUTTON_STEP + 16 + 21 * i)
        cv2.putText(frame, line, origin, cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(frame, line, origin, cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 1, cv2.LINE_AA)


def run(args):
    from tracking import FaceTracker

    wardrobe = Wardrobe(args)
    detector = None
    if args.marker_mm:
        dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        detector = cv2.aruco.ArucoDetector(dictionary)
    capture = cv2.VideoCapture(args.camera)
    tracker = None
    window_open = False
    try:
        if not capture.isOpened():
            raise RuntimeError(f"Could not open camera {args.camera}. Check the index and camera permissions.")
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
        tracker = FaceTracker()
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
        window_open = True
        cv2.setMouseCallback(WINDOW, handle_mouse, wardrobe)
        while True:
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError("The camera stopped returning frames.")
            height, width = frame.shape[:2]
            camera = camera_matrix(width, height)
            points = tracker.update(frame, time.monotonic())
            values = pose = metric_scale = None
            if points is not None:
                values = measurements(points)
                pose = estimate_pose(points, camera)
                if pose is not None:
                    if abs(pose.yaw) <= 10 and abs(pose.pitch) <= 10:
                        metric_scale = (marker_scale(frame, detector, args.marker_mm)
                                        if detector is not None else args.px_per_mm)
                    for category, asset in wardrobe.active():
                        asset.draw(frame, points, pose, camera, category,
                                   getattr(args, f"{category}_scale"))
            if not args.no_mirror:
                frame = cv2.flip(frame, 1)
            draw_hud(frame, values, pose, metric_scale, detector is not None, wardrobe)
            cv2.imshow(WINDOW, frame)
            key = cv2.waitKey(1) & 0xff
            if key in (27, ord("q"), ord("Q")) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                break
            wardrobe.select(chr(key).lower())
    finally:
        capture.release()
        if tracker is not None:
            tracker.close()
        if window_open:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    try:
        run(parse_args())
    except (ImportError, OSError, RuntimeError, ValueError, cv2.error) as error:
        print(f"Try-on error: {error}", file=sys.stderr)
        sys.exit(1)
