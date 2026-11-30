"""Perspective PNG compositing and a small untextured OBJ renderer."""
from pathlib import Path

import cv2
import numpy as np

from geometry import PAIRS, plane_fit

# MediaPipe face oval, in perimeter order. Face Mesh ends before the ears.
FACE_OVAL = [
    10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288,
    397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136,
    172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109,
]


class Asset:
    def __init__(self, path, anchor=(0.5, 0.5)):
        path = Path(path)
        self.overlay = None
        self.bgra = None
        if path.suffix.lower() == ".png":
            image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
            if image is None or image.ndim != 3 or image.shape[2] != 4 or image.dtype != np.uint8:
                raise ValueError(f"Expected an 8-bit RGBA PNG: {path}")
            if min(image.shape[:2]) < 2:
                raise ValueError("PNG must be at least 2 by 2 pixels")
            image = image.astype(np.float32) / 255
            image[:, :, :3] *= image[:, :, 3:4]
            self.overlay = image
            height, width = image.shape[:2]
            corners = np.array([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]])
            xy = (corners - np.array(anchor) * [width - 1, height - 1]) / (width - 1)
            self.vertices = np.column_stack([xy, np.zeros(4)])
        elif (path.parent == Path(__file__).resolve().parent / "assets"
              and path.name in {"sunglasses.npz", "cat-eye.npz", "sport.npz",
                                "black-baseball-cap.npz", "ribbed-beanie.npz", "navy-deck-cap.npz"}):
            # Bundled meshes use plain arrays to avoid runtime 3D dependencies.
            with np.load(path, allow_pickle=False) as mesh:
                self.vertices = mesh["vertices"]
                self.faces = mesh["faces"]
                self.bgra = mesh["bgra"]
                self.temple_sides = mesh.get("temple_sides")
        elif path.suffix.lower() == ".obj":
            self.vertices, self.faces = load_obj(path)
        else:
            raise ValueError(f"Use a PNG or OBJ asset: {path}")

    def draw(self, frame, points, pose, camera, category, scale):
        if category == "jewelry":
            self.draw_earrings(frame, points, pose, camera, scale)
            return
        if category == "glasses":
            pair = PAIRS["PD"]
            iris_center = points[list(pair), :2].mean(axis=0)
            anchor = 0.65 * iris_center + 0.35 * points[168, :2]
            width_ratio = 2.15
        else:
            pair = PAIRS["Face width"]
            anchor = points[10, :2]
            width_ratio = 1.24
        fit = plane_fit(points, pair, anchor, pose, camera)
        if fit is None:
            return
        center, span = fit
        self.draw_at(frame, points, pose, camera, category, center, width_ratio * span * scale)

    def draw_earrings(self, frame, points, pose, camera, scale):
        # Use the side of the face near the earlobe as an attachment proxy.
        pair = PAIRS["Face width"]
        left, right = points[list(pair), :2]
        axis = right - left
        side_depth = pose.rotation[2, 0]
        for side, upper, lower in [(-1, 234, 132), (1, 454, 361)]:
            opacity = 1 - np.clip((side * side_depth - 0.17) / 0.33, 0, 1)
            if opacity <= 0:
                continue
            anchor = 0.45 * points[upper, :2] + 0.55 * points[lower, :2] + side * axis * 0.06
            fit = plane_fit(points, pair, anchor, pose, camera)
            if fit is not None:
                center, span = fit
                self.draw_at(frame, points, pose, camera, "jewelry", center, 0.13 * span * scale,
                             opacity)

    def draw_at(self, frame, points, pose, camera, category, center, width, opacity=1):
        scene = self.vertices * width @ pose.rotation.T + center
        if scene[:, 2].min() <= 1:
            return
        homogeneous = scene @ camera.T
        xy = homogeneous[:, :2] / homogeneous[:, 2:3]
        if not np.isfinite(xy).all() or abs(xy).max() > 1_000_000:
            return
        if self.overlay is not None:
            composite(frame, self.overlay, xy, opacity)
        elif self.bgra is not None:
            draw_material_mesh(frame, scene, xy, self.faces, self.bgra,
                               self.temple_sides, points[FACE_OVAL, :2],
                               pose.rotation[2, 0])
        else:
            draw_mesh(frame, scene, xy, self.faces, category)


def composite(frame, image, quad, opacity=1):
    """Warp only the visible region, interpolating premultiplied alpha."""
    height, width = frame.shape[:2]
    x0, y0 = np.maximum(np.floor(quad.min(axis=0)), 0).astype(int)
    x1, y1 = np.minimum(np.ceil(quad.max(axis=0)) + 1, (width, height)).astype(int)
    if x1 <= x0 or y1 <= y0:
        return
    h, w = image.shape[:2]
    source = np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])
    transform = cv2.getPerspectiveTransform(source, np.float32(quad - [x0, y0]))
    warped = cv2.warpPerspective(image, transform, (x1 - x0, y1 - y0))
    warped *= opacity
    roi = frame[y0:y1, x0:x1]
    roi[:] = np.rint(np.clip(roi * (1 - warped[:, :, 3:4]) + 255 * warped[:, :, :3], 0, 255))


def load_obj(path):
    """Read positions and convex faces, supporting signed OBJ position indices."""
    vertices, faces = [], []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        fields = line.partition("#")[0].split()
        if fields[:1] == ["v"]:
            if len(fields) < 4:
                raise ValueError(f"Incomplete vertex in {path}")
            vertices.append([float(value) for value in fields[1:4]])
        elif fields[:1] == ["f"]:
            polygon = []
            for field in fields[1:]:
                index = int(field.split("/")[0])
                if index == 0 or not -len(vertices) <= index <= len(vertices):
                    raise ValueError(f"Invalid face index in {path}")
                polygon.append(index - 1 if index > 0 else len(vertices) + index)
            if len(polygon) < 3:
                raise ValueError(f"Face needs three vertices in {path}")
            faces.extend((polygon[0], a, b) for a, b in zip(polygon[1:], polygon[2:]))
    if not vertices or not faces:
        raise ValueError(f"OBJ has no renderable faces: {path}")
    xyz = np.asarray(vertices)
    if not np.isfinite(xyz).all() or np.ptp(xyz[:, 0]) <= 0:
        raise ValueError(f"OBJ requires finite vertices and nonzero X width: {path}")
    return xyz / np.ptp(xyz[:, 0]), np.asarray(faces)


def draw_mesh(frame, scene, xy, faces, category):
    triangles = scene[faces]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    light = np.array([0.2, 0.5, 0.84])
    shade = np.abs(normals @ light) / np.maximum(lengths, 1e-9)
    base = np.array([96, 135, 181] if category == "glasses" else [193, 120, 56])
    colors = (base * (0.45 + 0.55 * shade[:, None])).astype(int)
    projected = np.rint(xy).astype(np.int32)
    for index in np.argsort(-triangles[:, :, 2].mean(axis=1)):
        if lengths[index] > 1e-9:
            cv2.fillConvexPoly(frame, projected[faces[index]], colors[index].tolist(), cv2.LINE_AA)



def draw_material_mesh(frame, scene, xy, faces, bgra, temple_sides=None,
                       face_oval=None, side_depth=0):
    """Draw a shaded mesh, masking the temple arms of glasses against the face."""
    height, width = frame.shape[:2]
    low = np.maximum(np.floor(xy.min(axis=0)), 0).astype(int)
    high = np.minimum(np.ceil(xy.max(axis=0)) + 1, [width, height]).astype(int)
    if np.any(high <= low):
        return

    triangles = scene[faces]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    centers = triangles.mean(axis=1)
    visible = np.flatnonzero(np.sum(normals * centers, axis=1) < 0)
    ordered = visible[np.argsort(-centers[visible, 2])]

    light = np.array([-0.25, -0.35, -0.9])
    shade = np.clip(normals @ light / np.maximum(lengths, 1e-12), 0, 1)
    colors = bgra.copy()
    colors[:, :3] = np.rint(colors[:, :3] * (0.65 + 0.35 * shade[:, None]))
    # A positive value puts the +X temple farther from the camera.
    far_side = np.sign(side_depth)
    fade = np.clip((abs(side_depth) - 0.17) / 0.33, 0, 1)
    if temple_sides is not None:
        far_arm = (temple_sides != 0) & (temple_sides == far_side)
        colors[far_arm, 3] = np.rint(colors[far_arm, 3] * (1 - fade))
    polygons = np.rint((xy - low) * 16).astype(np.int32)[faces]
    shape = (high[1] - low[1], high[0] - low[0])
    front = np.zeros((*shape, 4), dtype=np.uint8)
    arms = np.zeros_like(front) if temple_sides is not None else None
    for index, color in zip(ordered, colors[ordered].tolist()):
        if color[3]:
            layer = arms if arms is not None and temple_sides[index] else front
            cv2.fillConvexPoly(layer, polygons[index], color, lineType=cv2.LINE_8, shift=4)

    x0, y0 = low
    x1, y1 = high
    roi = frame[y0:y1, x0:x1]
    behind_front = roi
    if arms is not None:
        # Fill the face silhouette using subpixel coordinates for a stable edge.
        occlusion = np.zeros(shape, dtype=np.uint8)
        contour = np.rint((face_oval - low) * 16).astype(np.int32)
        cv2.fillPoly(occlusion, [contour], 255, lineType=cv2.LINE_AA, shift=4)
        arm_alpha = arms[:, :, 3:4] * ((255 - occlusion[:, :, None]) / 65025.0)
        behind_front = roi * (1 - arm_alpha) + arms[:, :, :3] * arm_alpha
    front_alpha = front[:, :, 3:4] / 255.0
    roi[:] = np.rint(behind_front * (1 - front_alpha) + front[:, :, :3] * front_alpha)
