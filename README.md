# AR Virtual Try-On

Para la entrega de Desarrollo de Interfaces, consulta [ENTREGA_UD04.md](ENTREGA_UD04.md) y abre `/diseno` con el servidor activo.

A desktop webcam application for glasses and hats. MediaPipe Face Mesh tracks one face with 478 landmarks, including refined iris landmarks. OpenCV estimates yaw, pitch and roll and renders transparent PNGs or low-poly OBJ meshes. The app processes video locally and does not save frames.

## Run the local web page

From this folder, with the dependencies installed in `.venv`, start the Python server:

```sh
.venv/bin/python server.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) in your browser. Browse the product images and click **Probar** under an item. Click **Activar cámara** and allow webcam access to see the item in the preview. Click **Comprar** for the local product page, which includes a description, a sample price, and a short link such as `/b/g1`. **Simular compra** only shows a demo confirmation. Use **Sin accesorio** to remove a category, **Quitar accesorios** to remove every accessory, or **Detener cámara** to release the webcam. Press **Ctrl+C** in the terminal to stop the server.

Keep the terminal open while using the page. Close the desktop app first if it is using the webcam. The page and video processing run on this machine and the app does not save frames. Use `--port 8766` if the default port is busy. Refer to the calibration section below for `--marker-mm` and `--px-per-mm`, which are also accepted by `server.py`.

On Windows, run `.venv\Scripts\python.exe server.py`.

The **Black REAL Cap**, **Ribbed Beanie**, and **Navy Deck Cap** use real 3D geometry during try-on. Their catalog photos are the supplied references. The meshes approximate the visible shapes and fabric details from those photos. Each item page also offers a standalone GLB download.

## Install and run the desktop app

Use Python 3.11 or 3.12 on a desktop with a webcam and display. The bundled Face Mesh model comes with the pinned MediaPipe wheel. Use a fresh environment since both OpenCV wheel variants install the same `cv2` module. The requirements use the desktop contrib wheel for ArUco support.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

In Windows PowerShell use `py -3.12 -m venv .venv` and `.\.venv\Scripts\Activate.ps1` for the first two commands. If your webcam is on another device index, try `python app.py --camera 1`. If rendering is slow, try `python app.py --width 640 --height 480`. The camera may negotiate a different resolution. The app uses the actual frame dimensions for projection.

Click **Glasses**, **Headwear**, or **Jewelry** in the upper-left of the webcam preview to cycle that category. You can also press **G**, **H**, or **J** while the preview has focus. Each category cycles independently and turns off after its last item. The preview shows the current selections, and you can wear all three categories together.

- **Glasses:** original 3D sunglasses, rose cat-eye 3D, blue sport 3D, and classic PNG frames.
- **Headwear:** blue cap, gem tiara, emerald forehead circlet, teal feather fan, rose side plume, 3D Black REAL Cap, 3D Ribbed Beanie, and 3D Navy Deck Cap.
- **Jewelry:** gold hoops and rose drop earrings. Use `--jewelry-scale` to adjust their size.

Click **Clear** or press **0** to remove all accessories. Press **Q** / **Esc** to quit. Shortcuts **1**, **2**, and **3** show glasses only, headwear only, or both. **4** toggles jewelry. Pass `--no-mirror` for the original camera view. Pose always uses the unmirrored camera coordinate system.

## Measurements and calibration

- **PD** uses the distance between estimated iris centers (468 and 473) as a proxy for binocular pupil distance. Look directly at the camera with both eyes visible.
- **Bridge** uses the upper nasal landmarks (193 and 417) as a proxy for nose bridge width.
- **Face width**, **face height** and **jaw width** measure the face oval using landmarks 234–454, 10–152, and 172–397, respectively.

Pixel readouts are straight-line distances in the image. Camera distance and head angle affect these distances. MediaPipe supplies relative depth, and metric scale requires an external reference. The app displays approximate millimeters only within 10° of frontal yaw and pitch, when a scale is available.

For live calibration, print [assets/calibration-marker.png](assets/calibration-marker.png), leave the white border visible, and measure the outside width of the black square with a ruler. Replace `50` below with that width in millimeters.

```sh
python app.py --marker-mm 50
```

Hold the marker beside your face, facing the camera and at pupil depth. Keep it fully visible and avoid wide-angle framing. The app uses its apparent width in each frame and suppresses the millimeter readout if it cannot find a suitably front-facing marker. Differences in face and marker depth, lens distortion, landmark error and gaze all affect the result. Webcam PD is an estimate for virtual try-on. Use a professionally measured PD when ordering prescription lenses.

For a fixed setup, measure a ruler in pixels at face depth with the same camera and resolution and use `--px-per-mm`. For example, use `--px-per-mm 4.2` when 50 mm spans 210 px. Maintain the same distance and framing throughout the session.

Pose is estimated with a generic 3D head template and approximate camera intrinsics. The axes are +X right, +Y down and +Z away from the camera. Pitch, yaw and roll are rotations about X, Y and Z respectively, reported in degrees. Occlusion, large turns and facial differences reduce tracking reliability.

## Custom assets
The default glasses use the supplied `sunglasses (4).glb`, converted into a bundled mesh with tinted lenses and shaded hardware. The rose cat-eye and blue sport meshes adapt the supplied model with different shapes and tints. Custom glasses and headwear supplied on the command line are inserted before the built-in options. The preview keeps the front frame and lenses visible, masks the temple arms against the tracked face outline, and fades the far arm as the head turns. The ear position and hair occlusion are approximated by the face outline and head pose.

**PNG.** Use an 8-bit RGBA image with transparent surroundings, cropped close to the product. A frontal view works best. The anchor maps a point in the PNG to the tracked face location. For glasses, start at the bridge between the lenses. For hats, start at the middle of the forehead contact line. Anchor coordinates are fractions of the image width and height measured from the upper left.

```sh
python app.py --glasses frames.png --glasses-anchor 0.50,0.48 --glasses-scale 1.05
python app.py --hat cap.png --hat-anchor 0.50,0.76 --hat-scale 0.95
```

**OBJ.** Export a small, triangulated mesh from a modeling tool such as Blender. Orient its axes so +X points right, +Y points down, and +Z points away from a frontal camera. Place the mesh origin at the bridge for glasses or at the center of the forehead contact line for hats, and apply transforms before export. The app normalizes the mesh by its X width, so file units are arbitrary. Keep triangle counts low for the CPU renderer.

```sh
python app.py --glasses frames.obj --hat cap.obj --hat-scale 1.1
```

OBJ support includes vertex positions and polygon faces with positive or negative position indices. Triangulate concave faces before export. The renderer applies a solid shaded color and sorts triangles by depth. Materials, textures, and face or hair occlusion are outside the custom OBJ renderer’s scope. Intersecting triangles may render out of order. PNGs rotate as flat surfaces. Use an OBJ when you want depth as the head turns. Both renderers suppress overlays at extreme head angles.

## Modules

- `app.py` handles the webcam, controls, ArUco calibration and readouts.
- `wardrobe.py` loads the accessory catalog and handles selection.
- `tracking.py` wraps MediaPipe Face Mesh and smooths landmark motion.
- `geometry.py` calculates distances, estimates pose and fits accessory scale in the rotated plane.
- `rendering.py` projects accessories and blends PNGs or draws shaded OBJ triangles.

Run `python app.py --help` for the full set of flags.

[MediaPipe Face Mesh source](https://github.com/google-ai-edge/mediapipe/blob/v0.10.21/mediapipe/python/solutions/face_mesh.py) · [Pinned MediaPipe wheel availability](https://pypi.org/project/mediapipe/0.10.21/) · [OpenCV wheel installation notes](https://pypi.org/project/opencv-contrib-python/)
