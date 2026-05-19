import cv2
import numpy as np
import pybullet as p
import time
import threading
import torch
from ultralytics import YOLO

# Camera settings
CAM_WIDTH = 960
CAM_HEIGHT = 540
CAM_FOV = 60
CAM_NEAR = 0.1
CAM_FAR = 100

CAPTURE_INTERVAL = 4.0

LABEL_COLORS = {
    "red":   (50,  50, 255),
    "green": (50, 200,  50),
    "blue":  (255, 100, 50),
}
TICK_COLOR = (50, 220, 50)
BOX_COLOR  = (200, 200, 200)
FONT       = cv2.FONT_HERSHEY_SIMPLEX


def get_view_matrix():
    return p.computeViewMatrixFromYawPitchRoll(
        cameraTargetPosition=[1.0, 0.25, 0.2],
        distance=4.5,
        yaw=135,
        pitch=-35,
        roll=0,
        upAxisIndex=2
    )


def get_proj_matrix():
    return p.computeProjectionMatrixFOV(
        fov=CAM_FOV,
        aspect=CAM_WIDTH / CAM_HEIGHT,
        nearVal=CAM_NEAR,
        farVal=CAM_FAR
    )


class VisionModule:

    def __init__(self):
        # 🔥 GPU SAFE INIT
        device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"[Vision] Using device: {device}")
        self.model = YOLO("yolov8n.pt").to(device)

        self.last_time       = 0
        self.window_open     = False
        self.last_frame      = None
        self.picked_ids      = {}
        self._thread_running = False
        self._lock           = threading.Lock()

    def open_window(self):
        cv2.namedWindow("VLA Vision", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("VLA Vision", CAM_WIDTH, CAM_HEIGHT)
        self.window_open = True
        print("Vision window opened ✓")

    def close_window(self):
        if self.window_open:
            cv2.destroyAllWindows()
            self.window_open = False

    def _capture(self):
        view_matrix = get_view_matrix()
        proj_matrix = get_proj_matrix()

        _, _, rgb, _, _ = p.getCameraImage(
            width=CAM_WIDTH,
            height=CAM_HEIGHT,
            viewMatrix=view_matrix,
            projectionMatrix=proj_matrix,
            renderer=p.ER_TINY_RENDERER
        )

        frame = np.array(rgb, dtype=np.uint8).reshape(CAM_HEIGHT, CAM_WIDTH, 4)
        frame = cv2.cvtColor(frame, cv2.COLOR_RGBA2BGR)
        return frame

    def _project(self, world_pos):
        view = np.array(get_view_matrix()).reshape(4, 4).T
        proj = np.array(get_proj_matrix()).reshape(4, 4).T

        pos4 = np.array([world_pos[0], world_pos[1], world_pos[2], 1.0])
        clip = proj @ view @ pos4

        if abs(clip[3]) < 1e-6:
            return None

        ndc = clip[:3] / clip[3]

        if not (-1 <= ndc[0] <= 1 and -1 <= ndc[1] <= 1):
            return None

        px = int((ndc[0] + 1) * 0.5 * CAM_WIDTH)
        py = int((1 - (ndc[1] + 1) * 0.5) * CAM_HEIGHT)
        return (px, py)

    def _draw(self, frame, objects, planner):
        # 🔥 GPU inference happens here automatically
        results = self.model(frame, verbose=False)[0]

        for box in results.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            conf = float(box.conf[0])
            if conf < 0.25:
                continue
            cv2.rectangle(frame, (x1, y1), (x2, y2), BOX_COLOR, 1)

        for obj in objects:
            if obj.get("done"):
                continue

            pos, _ = p.getBasePositionAndOrientation(obj["id"])
            screen = self._project(pos)

            if screen is None:
                continue

            px, py = screen
            color  = obj["color"]
            shape  = obj["shape"]
            col    = LABEL_COLORS.get(color, (255, 255, 255))

            label  = f"{color} {shape}"
            cv2.putText(frame, label, (px - 30, py - 12),
                        FONT, 0.52, col, 2, cv2.LINE_AA)
            cv2.circle(frame, (px, py), 4, col, -1)

            if self.picked_ids.get(obj["id"], False):
                cv2.putText(frame, "✓", (px + 8, py - 12),
                            FONT, 0.9, TICK_COLOR, 2, cv2.LINE_AA)

        cv2.putText(frame, "VLA Vision Monitor", (10, 28),
                    FONT, 0.65, (220, 220, 220), 2, cv2.LINE_AA)

        return frame

    def mark_picked(self, obj_id):
        self.picked_ids[obj_id] = True

    def mark_released(self, obj_id):
        self.picked_ids.pop(obj_id, None)

    def update(self, objects, planner):
        if not self.window_open:
            return

        if self.last_frame is not None:
            cv2.imshow("VLA Vision", self.last_frame)
            cv2.waitKey(1)

        now = time.time()
        if now - self.last_time < CAPTURE_INTERVAL:
            return

        if self._thread_running:
            return

        self.last_time = now
        objects_snapshot = [dict(o) for o in objects]

        def _run():
            self._thread_running = True
            try:
                frame = self._capture()
                frame = self._draw(frame, objects_snapshot, planner)
                with self._lock:
                    self.last_frame = frame
            except Exception as e:
                print(f"[Vision] Error: {e}")
            finally:
                self._thread_running = False

        threading.Thread(target=_run, daemon=True).start()