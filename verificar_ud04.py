"""Comprobaciones reproducibles de contraste y rutas, sin cámara."""
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import re
from threading import Thread
from urllib.request import urlopen

from server import Handler


def luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return sum(c * weight for c, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def check_contrast():
    css = Path(__file__).with_name("web").joinpath("ui.css").read_text()
    tokens = dict(re.findall(r"--([\w-]+):\s*(#[\da-fA-F]{6})\b", css))
    cases = [
        ("Texto secundario", tokens["muted"], tokens["panel"], 4.5),
        ("Texto deshabilitado", tokens["muted"], tokens["control-disabled"], 4.5),
        ("Botón primario", "#182112", tokens["accent"], 4.5),
        ("Error", tokens["error-text"], tokens["panel"], 4.5),
        ("Borde del campo", tokens["control-border"], tokens["control-bg"], 3),
        ("Borde junto al panel", tokens["control-border"], tokens["panel"], 3),
        ("Foco junto al panel", tokens["accent"], tokens["panel"], 3),
        ("Foco interior del botón primario", tokens["accent"], "#11111a", 3),
    ]
    for name, fg, bg, minimum in cases:
        dark, light = sorted((luminance(fg), luminance(bg)))
        ratio = (light + .05) / (dark + .05)
        assert ratio >= minimum, (name, ratio, minimum)
        print(f"{name}: {ratio:.2f}:1")


def check_routes():
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"

        def get(path):
            with urlopen(base + path, timeout=5) as response:
                return response.read()

        try:
            assert b'lang="es"' in get("/")
            assert b"Wireframe" in get("/diseno")
            catalog = json.loads(get("/api/products"))
            assert len(catalog) == 14
            for item in catalog:
                assert get(item["image"]).startswith(b"\xff\xd8")
                assert item["name"].encode() in get(item["buy"])
            assert b"Confirmar compra simulada" in get("/b/h6")
            assert b"Compra simulada completada." in get("/b/h6?demo=1")
            assert get("/models/black-baseball-cap.glb").startswith(b"glTF")
        finally:
            server.shutdown()
            thread.join()
    print("Catálogo, 14 fichas, 14 imágenes, prototipos, confirmación y descarga: correctos.")


if __name__ == "__main__":
    check_contrast()
    check_routes()
