"""Serve the browser try-on and process webcam frames on the same machine."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from threading import Lock
import time
from urllib.parse import parse_qs, urlsplit

import cv2
import numpy as np

from app import marker_scale, positive
from geometry import camera_matrix, estimate_pose, measurements
from products import DOWNLOADS, PRODUCTS, buy_page
from rendering import Asset
from wardrobe import ASSETS, STYLES

WEB = Path(__file__).resolve().parent / "web"
PAGE_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/ui.css": ("ui.css", "text/css; charset=utf-8"),
    "/ui.js": ("ui.js", "text/javascript; charset=utf-8"),
    "/dialogs.js": ("dialogs.js", "text/javascript; charset=utf-8"),
    "/diseno": ("diseno-ud04.html", "text/html; charset=utf-8"),
}
MAX_FRAME_BYTES = 512 * 1024
PRODUCT_IMAGE_PREFIX = "/product-images/"


class TryOn:
    def __init__(self, args):
        self.args = args
        self.styles = {
            category: [Asset(ASSETS / filename, anchor or (0.5, 0.78))
                       for _, filename, anchor in styles]
            for category, styles in STYLES.items()
        }
        self.tracker = None
        self.session = None
        self.lock = Lock()
        self.detector = None
        if args.marker_mm:
            dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
            self.detector = cv2.aruco.ArucoDetector(dictionary)

    def process(self, image, choices, session):
        with self.lock:
            if self.session != session or self.tracker is None:
                from tracking import FaceTracker
                if self.tracker is not None:
                    self.tracker.close()
                    self.tracker = None
                self.tracker = FaceTracker()
                self.session = session
            points = self.tracker.update(image, time.monotonic())

        if points is None:
            return {"tracking": False}

        height, width = image.shape[:2]
        camera = camera_matrix(width, height)
        values = measurements(points)
        pose = estimate_pose(points, camera)
        metrics = {"tracking": True, "pixels": {name: round(value, 1) for name, value in values.items()}}
        if pose is None:
            return metrics
        metrics["pose"] = {axis: round(getattr(pose, axis), 1)
                           for axis in ("yaw", "pitch", "roll")}
        if abs(pose.yaw) <= 10 and abs(pose.pitch) <= 10:
            if self.detector is not None:
                with self.lock:
                    scale = marker_scale(image, self.detector, self.args.marker_mm)
            else:
                scale = self.args.px_per_mm
            if scale:
                metrics["mm"] = {name: round(value / scale, 1) for name, value in values.items()}
        for category, selected in choices.items():
            if selected >= 0:
                self.styles[category][selected].draw(image, points, pose, camera, category, 1)
        return metrics


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, kind, data, metrics=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Permissions-Policy", "camera=(self)")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' blob:; object-src 'none'; frame-ancestors 'none'")
        if metrics is not None:
            self.send_header("X-Try-On-Metrics", json.dumps(metrics, separators=(",", ":")))
        self.end_headers()
        self.wfile.write(data)

    def local_request(self):
        _, port = self.server.server_address
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        if host in hosts and origin in (None, f"http://{host}"):
            return True
        self.send_error(403)
        return False

    def do_GET(self):
        if not self.local_request():
            return
        url = urlsplit(self.path)
        path = url.path
        product_image = path.removeprefix(PRODUCT_IMAGE_PREFIX).removesuffix(".jpg")
        if path == "/api/products":
            self.reply(200, "application/json", json.dumps(list(PRODUCTS.values())).encode())
        elif path.startswith("/models/") and path[8:] in DOWNLOADS.values():
            self.reply(200, "model/gltf-binary", (WEB / "models" / path[8:]).read_bytes())
        elif path.startswith("/b/") and path[3:] in PRODUCTS:
            complete = parse_qs(url.query).get("demo") == ["1"]
            page = buy_page(PRODUCTS[path[3:]], complete)
            self.reply(200, "text/html; charset=utf-8", page.encode())
        elif path.startswith(PRODUCT_IMAGE_PREFIX) and path.endswith(".jpg") and product_image in PRODUCTS:
            code = product_image
            self.reply(200, "image/jpeg", (WEB / "products" / f"{code}.jpg").read_bytes())
        elif path == "/api/styles":
            styles = {category: [label for label, _, _ in entries]
                      for category, entries in STYLES.items()}
            self.reply(200, "application/json", json.dumps(styles).encode())
        elif path in PAGE_FILES:
            filename, kind = PAGE_FILES[path]
            self.reply(200, kind, (WEB / filename).read_bytes())
        else:
            self.send_error(404)

    def do_POST(self):
        if not self.local_request():
            return
        request = urlsplit(self.path)
        if request.path != "/api/frame":
            self.send_error(404)
            return
        if self.headers.get_content_type() != "image/jpeg":
            self.send_error(415)
            return
        session = self.headers.get("X-Try-On-Session", "")
        try:
            params = parse_qs(request.query, max_num_fields=len(STYLES))
            choices = {category: int(params.get(category, ["-1"])[0]) for category in STYLES}
            length = int(self.headers.get("Content-Length", "0"))
            if (not re.fullmatch(r"[a-zA-Z0-9-]{16,64}", session)
                    or any(not -1 <= choice < len(STYLES[category])
                           for category, choice in choices.items())):
                raise ValueError
        except ValueError:
            self.send_error(400, "Invalid frame options")
            return
        if not 0 < length <= MAX_FRAME_BYTES:
            self.send_error(413, "Frame size is outside the supported range")
            return
        payload = self.rfile.read(length)
        if len(payload) != length:
            self.send_error(400, "Incomplete frame")
            return
        try:
            frame = cv2.imdecode(np.frombuffer(payload, dtype=np.uint8), cv2.IMREAD_COLOR)
            if frame is None or max(frame.shape[:2]) > 1280:
                self.send_error(400, "Expected a JPEG up to 1280 pixels on its longest side")
                return
            metrics = self.server.try_on.process(frame, choices, session)
            ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if not ok:
                raise RuntimeError("Could not encode preview")
        except (cv2.error, RuntimeError, ImportError, OSError) as error:
            self.log_error("Frame processing failed: %s", error)
            self.send_error(500, "Frame processing failed. Check the Python terminal.")
            return
        self.reply(200, "image/jpeg", jpeg.tobytes(), metrics)

    def log_request(self, code="-", size="-"):
        if self.command != "POST" or str(code) != "200":
            super().log_request(code, size)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    calibration = parser.add_mutually_exclusive_group()
    calibration.add_argument("--marker-mm", type=positive)
    calibration.add_argument("--px-per-mm", type=positive)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as error:
        parser.exit(1, f"Could not start the local server: {error}\n")
    with server:
        server.try_on = TryOn(args)
        print(f"Open http://127.0.0.1:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
