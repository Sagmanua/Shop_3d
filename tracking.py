"""MediaPipe integration and time-based landmark smoothing."""
import cv2
import mediapipe as mp
import numpy as np


class FaceTracker:
    def __init__(self):
        self.mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1, refine_landmarks=True,
            min_detection_confidence=0.6, min_tracking_confidence=0.6,
        )
        self.points = None
        self.last_time = None

    def update(self, frame, now):
        height, width = frame.shape[:2]
        result = self.mesh.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        if not result.multi_face_landmarks:
            self.points = self.last_time = None
            return None
        points = np.array([(p.x * width, p.y * height, p.z * width)
                           for p in result.multi_face_landmarks[0].landmark])
        if len(points) < 478 or not np.isfinite(points).all():
            self.points = self.last_time = None
            return None
        if self.points is not None and now - self.last_time < 0.25:
            weight = 1 - np.exp(-(now - self.last_time) / 0.045)
            points = self.points + weight * (points - self.points)
        self.points, self.last_time = points, now
        return points

    def close(self):
        self.mesh.close()
