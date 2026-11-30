"""Face measurements, camera intrinsics and head pose."""
from dataclasses import dataclass

import cv2
import numpy as np

# Generic head in OpenCV camera axes: +X right, +Y down, +Z away.
POSE_IDS = [1, 152, 33, 263, 61, 291, 168, 10]
HEAD = np.array([
    [0, 0, 0], [0, 66, 15], [-43, -33, 26], [43, -33, 26],
    [-28, 29, 24], [28, 29, 24], [0, -29, 13], [0, -73, 25],
], dtype=np.float64)
PAIRS = {
    "PD": (468, 473),
    "Bridge": (193, 417),
    "Face width": (234, 454),
    "Face height": (10, 152),
    "Jaw width": (172, 397),
}


def measurements(points):
    return {
        name: float(np.linalg.norm(points[a, :2] - points[b, :2]))
        for name, (a, b) in PAIRS.items()
    }


def camera_matrix(width, height):
    focal = float(max(width, height))
    return np.array([[focal, 0, (width - 1) / 2],
                     [0, focal, (height - 1) / 2], [0, 0, 1]])


@dataclass
class Pose:
    rotation: np.ndarray
    translation: np.ndarray
    pitch: float
    yaw: float
    roll: float


def estimate_pose(points, camera):
    image = np.ascontiguousarray(points[POSE_IDS, :2], dtype=np.float64)
    if not np.isfinite(image).all() or np.ptp(image[:, 0]) < 5:
        return None
    ok, rvec, tvec = cv2.solvePnP(HEAD, image, camera, None, flags=cv2.SOLVEPNP_EPNP)
    if not ok:
        return None
    rvec, tvec = cv2.solvePnPRefineLM(HEAD, image, camera, None, rvec, tvec)
    rotation = cv2.Rodrigues(rvec)[0]
    translation = tvec.ravel()
    if not np.isfinite(translation).all() or (HEAD @ rotation.T + translation)[:, 2].min() <= 0:
        return None
    projected = cv2.projectPoints(HEAD, rvec, tvec, camera, None)[0].reshape(-1, 2)
    if np.sqrt(np.mean(np.sum((image - projected) ** 2, axis=1))) > 0.18 * np.ptp(image[:, 0]):
        return None
    pitch, yaw, roll = cv2.RQDecomp3x3(rotation)[0]
    return Pose(rotation, translation, pitch, yaw, roll)


def plane_fit(points, pair, anchor, pose, camera):
    """Place the anchor on its image ray. Estimate face span in the rotated plane."""
    pixels = np.vstack([anchor, points[list(pair), :2]])
    rays = np.column_stack([pixels, np.ones(3)]) @ np.linalg.inv(camera).T
    center = rays[0] * pose.translation[2]
    normal = pose.rotation[:, 2]
    denominators = rays[1:] @ normal
    if abs(pose.yaw) > 65 or abs(pose.pitch) > 55 or np.min(abs(denominators)) < 0.25:
        return None
    intersections = rays[1:] * ((center @ normal) / denominators[:, None])
    span = np.linalg.norm(intersections[1] - intersections[0])
    return center, span
